'''Reproducible ETL, E1 training, and E3 comparison for the assignment.'''

import hashlib
import json
import math
import os
import platform
import random
import sys
import time
import warnings
from pathlib import Path

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from sklearn.neural_network import MLPClassifier

from modelo_mlp import MLP, gradient_check


FEATURES = ['Varianza', 'Asimetria', 'Curtosis', 'Entropia']
TARGET = 'Clase'
SOURCE_FILENAME = 'data_banknote_authentication.txt'
SOURCE_URL = 'https://archive.ics.uci.edu/dataset/267/banknote+authentication'
RETRIEVED_AT = '2026-11-25T15:17:00-03:00'
SEEDS = [11, 23, 42, 57, 89]
MAIN_SEED = 42
HIDDEN_SIZE = 8
E1_LEARNING_RATE = 0.03
E1_EPOCHS = 180
THRESHOLD = 0.5


def _json_default(value):
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, Path):
        return str(value)
    raise TypeError(f'Cannot serialize {type(value).__name__}')


def _write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, default=_json_default)
        + '\n',
        encoding='utf-8',
    )


def _project_paths(project_root):
    root = Path(project_root).resolve()
    return {
        'root': root,
        'raw': root / 'Datos' / 'Raw' / SOURCE_FILENAME,
        'processed': root / 'Datos' / 'Processed',
        'results': root / 'Resultados',
        'figures': root / 'Resultados' / 'Figuras',
    }


def _load_source(project_root):
    paths = _project_paths(project_root)
    if not paths['raw'].is_file():
        raise FileNotFoundError(
            f'Dataset not found at {paths['raw']}. Keep the original file in Datos/Raw.'
        )

    frame = pd.read_csv(
        paths['raw'],
        header=None,
        names=FEATURES + [TARGET],
        sep=',',
    )
    if frame.shape[1] != len(FEATURES) + 1:
        raise ValueError('The source must contain four features and one target column')
    frame.insert(0, 'ID', range(len(frame)))
    return frame, paths


def _quality_summary(frame):
    numeric = frame[FEATURES + [TARGET]]
    nulls = numeric.isna().sum().astype(int).to_dict()
    non_finite = {}
    for column in numeric.columns:
        values = pd.to_numeric(numeric[column], errors='coerce')
        non_finite[column] = int(
            (values.notna() & ~np.isfinite(values)).sum()
        )
    return {
        'missing_values_by_column': nulls,
        'missing_values_total': int(numeric.isna().sum().sum()),
        'non_finite_values_by_column': non_finite,
        'non_finite_values_total': int(sum(non_finite.values())),
        'duplicate_rows': int(numeric.duplicated().sum()),
        'class_counts': {
            str(label): int(count)
            for label, count in frame[TARGET].value_counts().sort_index().items()
        },
        'columns': list(frame.columns),
        'dtypes': {key: str(value) for key, value in frame.dtypes.items()},
        'shape': [int(frame.shape[0]), int(frame.shape[1])],
    }


def _validate_source(frame, quality):
    expected_columns = ['ID'] + FEATURES + [TARGET]
    if list(frame.columns) != expected_columns:
        raise ValueError(f'Unexpected source schema: {list(frame.columns)}')
    if quality['missing_values_total'] or quality['non_finite_values_total']:
        raise ValueError(
            'Source contains missing or non-finite values. Incidents were reported; '
            'no rows were silently removed or imputed.'
        )
    labels = set(pd.to_numeric(frame[TARGET], errors='raise').unique())
    if labels != {0, 1}:
        raise ValueError(f'Expected binary labels {{0, 1}}, found {sorted(labels)}')
    if not all(pd.api.types.is_numeric_dtype(frame[column]) for column in FEATURES):
        raise ValueError('All four feature columns must be numeric')


def _stratified_partitions(labels, seed=42, feature_rows=None):
    '''Split by class, keeping identical feature/label rows in one partition.'''
    if feature_rows is not None and len(feature_rows) != len(labels):
        raise ValueError('feature_rows and labels must have the same number of rows')
    generator = random.Random(seed)
    result = {}
    for label in sorted(set(int(value) for value in labels)):
        groups_by_row = {}
        for index, value in enumerate(labels):
            if int(value) != label:
                continue
            features = (
                tuple(feature_rows[index])
                if feature_rows is not None
                else (index,)
            )
            groups_by_row.setdefault(features, []).append(index)
        groups = list(groups_by_row.values())
        if len(groups) < 3:
            raise ValueError(
                f'class {label} needs at least three unique groups for a split'
            )
        generator.shuffle(groups)
        groups.sort(key=len, reverse=True)
        class_size = sum(len(group) for group in groups)
        targets = [0.60 * class_size, 0.20 * class_size, 0.20 * class_size]
        counts = [0, 0, 0]
        names = ['train', 'validation', 'test']
        for group in groups:
            partition_index = min(
                range(3),
                key=lambda candidate: sum(
                    (
                        counts[position]
                        + (len(group) if position == candidate else 0)
                        - targets[position]
                    )
                    ** 2
                    for position in range(3)
                ),
            )
            counts[partition_index] += len(group)
            for index in group:
                result[index] = names[partition_index]
    if len(result) != len(labels):
        raise RuntimeError('The split did not assign every observation exactly once')
    return result


def _fit_scaler(frame, train_mask):
    train_features = frame.loc[train_mask, FEATURES]
    means = train_features.mean()
    standard_deviations = train_features.std(ddof=0)
    safe_standard_deviations = standard_deviations.mask(
        standard_deviations == 0, 1.0
    )
    return {
        'mean': {key: float(value) for key, value in means.items()},
        'scale': {
            key: float(value) for key, value in safe_standard_deviations.items()
        },
        'fit_partition': 'train',
        'method': 'z-score; population standard deviation (ddof=0)',
    }


def _apply_scaler(frame, scaler):
    scaled = frame.copy()
    for feature in FEATURES:
        scaled[feature + '_scaled'] = (
            scaled[feature] - scaler['mean'][feature]
        ) / scaler['scale'][feature]
    return scaled


def _save_eda(frame, figures_path):
    figures_path.mkdir(parents=True, exist_ok=True)

    class_counts = frame[TARGET].value_counts().sort_index()
    fig, axis = plt.subplots(figsize=(6, 4))
    axis.bar(class_counts.index.astype(str), class_counts.values, color='#4472C4')
    axis.set(title='Distribución de clases', xlabel='Clase', ylabel='Registros')
    fig.tight_layout()
    fig.savefig(figures_path / 'e2_distribucion_clases.png', dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(10, 7))
    for axis, feature in zip(axes.flat, FEATURES):
        for label in sorted(frame[TARGET].unique()):
            axis.hist(
                frame.loc[frame[TARGET] == label, feature],
                bins=25,
                alpha=0.55,
                label=f'Clase {label}',
            )
        axis.set(title=feature, xlabel='Valor', ylabel='Frecuencia')
        axis.legend()
    fig.suptitle('Distribuciones de características por clase')
    fig.tight_layout()
    fig.savefig(figures_path / 'e2_distribuciones_caracteristicas.png', dpi=150)
    plt.close(fig)

    correlation = frame[FEATURES].corr()
    fig, axis = plt.subplots(figsize=(7, 6))
    image = axis.imshow(correlation, cmap='coolwarm', vmin=-1, vmax=1)
    axis.set_xticks(range(len(FEATURES)), FEATURES, rotation=35, ha='right')
    axis.set_yticks(range(len(FEATURES)), FEATURES)
    for row in range(len(FEATURES)):
        for column in range(len(FEATURES)):
            axis.text(
                column,
                row,
                f'{correlation.iloc[row, column]:.2f}',
                ha='center',
                va='center',
                fontsize=8,
            )
    fig.colorbar(image, ax=axis, label='Correlación de Pearson')
    axis.set_title('Relaciones lineales entre características')
    fig.tight_layout()
    fig.savefig(figures_path / 'e2_correlaciones.png', dpi=150)
    plt.close(fig)


def run_e2(project_root):
    frame, paths = _load_source(project_root)
    quality = _quality_summary(frame)
    _validate_source(frame, quality)

    split_by_index = _stratified_partitions(
        frame[TARGET].tolist(),
        feature_rows=frame[FEATURES].values.tolist(),
    )
    frame['Particion'] = [split_by_index[index] for index in range(len(frame))]
    train_mask = frame['Particion'] == 'train'
    scaler = _fit_scaler(frame, train_mask)
    transformed = _apply_scaler(frame, scaler)

    processed = paths['processed']
    processed.mkdir(parents=True, exist_ok=True)
    frame.to_csv(processed / 'dataset_con_ids_y_particiones.csv', index=False)
    transformed.to_csv(processed / 'dataset_escalado.csv', index=False)
    frame[['ID', 'Particion']].to_csv(processed / 'particiones.csv', index=False)
    split_counts = {}
    for partition in ('train', 'validation', 'test'):
        subset = transformed.loc[transformed['Particion'] == partition].copy()
        subset.to_csv(processed / f'{partition}.csv', index=False)
        split_counts[partition] = {
            'rows': int(len(subset)),
            'class_counts': {
                str(label): int(count)
                for label, count in subset[TARGET]
                .value_counts()
                .sort_index()
                .items()
            },
        }

    for name in ('train', 'validation', 'test'):
        if split_counts[name]['rows'] == 0:
            raise RuntimeError(f'The {name} partition is empty')
    if sum(part['rows'] for part in split_counts.values()) != len(frame):
        raise RuntimeError('Persisted partition row counts do not match the source')
    if frame['ID'].nunique() != len(frame):
        raise RuntimeError('IDs are not unique')

    source_bytes = paths['raw'].read_bytes()
    manifest = {
        'dataset': 'Banknote Authentication',
        'uci_dataset_id': 267,
        'source_url': SOURCE_URL,
        'source_citation': (
            'Lohweg, V. (2012). Banknote Authentication. '
            'UCI Machine Learning Repository. https://doi.org/10.24432/C55P57'
        ),
        'license': 'CC BY 4.0; attribution required',
        'retrieved_at_reported_by_student': RETRIEVED_AT,
        'source_file': SOURCE_FILENAME,
        'source_file_bytes': len(source_bytes),
        'source_sha256': hashlib.sha256(source_bytes).hexdigest(),
        'source_shape': quality['shape'],
        'feature_columns': FEATURES,
        'target_column': TARGET,
        'target_semantics': (
            'Binary values are 0 and 1; the source documentation does not establish '
            'which numeric label means genuine or forged.'
        ),
        'quality': quality,
        'split_method': (
            'deterministic approximately 60/20/20 by class; exact duplicate '
            'feature rows with the same label remain in one partition'
        ),
        'split_seed': 42,
        'split_counts': split_counts,
        'scaler': scaler,
        'scaler_fit_ids': [int(value) for value in frame.loc[train_mask, 'ID']],
        'source_was_modified': False,
        'transformations': [
            'Added row ID for traceability; it is not a model feature.',
            'Added a deterministic stratified partition label.',
            'Added z-score columns using parameters fitted only on train.',
            'No rows were removed or imputed.',
        ],
    }
    _write_json(processed / 'manifest.json', manifest)
    _save_eda(frame, paths['figures'])

    print('E2 ETL/EDA completed')
    print(json.dumps({'quality': quality, 'partitions': split_counts}, indent=2))
    return manifest


def _load_processed(project_root):
    paths = _project_paths(project_root)
    transformed_path = paths['processed'] / 'dataset_escalado.csv'
    if not transformed_path.is_file():
        raise FileNotFoundError('Run E2 before running E1 or E3')
    return pd.read_csv(transformed_path), paths


def _array_data(frame):
    x = frame[[feature + '_scaled' for feature in FEATURES]].values.tolist()
    y = frame[TARGET].astype(int).tolist()
    return x, y


def _calculate_metrics(actual, predicted):
    if len(actual) != len(predicted) or not actual:
        raise ValueError('actual and predicted must have the same non-zero length')
    tp = sum(a == 1 and p == 1 for a, p in zip(actual, predicted))
    tn = sum(a == 0 and p == 0 for a, p in zip(actual, predicted))
    fp = sum(a == 0 and p == 1 for a, p in zip(actual, predicted))
    fn = sum(a == 1 and p == 0 for a, p in zip(actual, predicted))
    accuracy = (tp + tn) / len(actual)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )
    return {
        'accuracy': accuracy,
        'precision_class_1': precision,
        'recall_class_1': recall,
        'f1_class_1': f1,
        'confusion_matrix': [[tn, fp], [fn, tp]],
        'tn': tn,
        'fp': fp,
        'fn': fn,
        'tp': tp,
        'n_test': len(actual),
        'positive_label': 1,
        'threshold': THRESHOLD,
    }


def _plot_confusion(metrics, output_path, title):
    matrix = np.asarray(metrics['confusion_matrix'])
    fig, axis = plt.subplots(figsize=(5, 4))
    image = axis.imshow(matrix, cmap='Blues')
    for row in range(2):
        for column in range(2):
            axis.text(column, row, str(matrix[row, column]), ha='center', va='center')
    axis.set_xticks([0, 1], ['0', '1'])
    axis.set_yticks([0, 1], ['0', '1'])
    axis.set_xlabel('Predicción')
    axis.set_ylabel('Etiqueta real')
    axis.set_title(title)
    fig.colorbar(image, ax=axis)
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)


def _save_predictions(frame, probabilities, output_path):
    output = pd.DataFrame(
        {
            'ID': frame['ID'].astype(int).tolist(),
            'y_real': frame[TARGET].astype(int).tolist(),
            'probabilidad_1': probabilities,
            'prediccion': [int(value >= THRESHOLD) for value in probabilities],
        }
    )
    output.to_csv(output_path, index=False)
    return output


def _save_metrics(path, metrics):
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(metrics).to_csv(path, index=False)


def _synthetic_sanity_check():
    model = MLP(n_features=2, hidden_size=3, seed=17)
    probabilities = model.predict_proba([[0.0, 1.0], [1.0, 0.0]])
    passed = (
        len(probabilities) == 2
        and all(math.isfinite(value) and 0 <= value <= 1 for value in probabilities)
    )
    if not passed:
        raise AssertionError('Synthetic forward-pass sanity check failed')
    return {
        'passed': passed,
        'checks': [
            'two observations produce two finite probabilities in [0, 1]',
            'the model accepts a small input with the declared feature dimension',
        ],
        'does_not_check': [
            'that the network learned the real dataset',
            'generalization to new data',
            'that a high accuracy is achieved',
        ],
        'probabilities': probabilities,
    }


def _plot_e1_history(history, output_path):
    fig, axis = plt.subplots(figsize=(7, 4))
    axis.plot(history['train_loss'], label='Train')
    axis.plot(history['validation_loss'], label='Validación')
    axis.set(
        title='E1: pérdida por época (semilla 42)',
        xlabel='Época',
        ylabel='Binary cross-entropy',
    )
    axis.legend()
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)


def _plot_input_weight_magnitudes(model, output_path):
    magnitudes = [
        sum(abs(model.weights_1[feature][hidden]) for hidden in range(model.hidden_size))
        / model.hidden_size
        for feature in range(model.n_features)
    ]
    fig, axis = plt.subplots(figsize=(7, 4))
    axis.bar(FEATURES, magnitudes, color='#70AD47')
    axis.set(
        title='E1: magnitud media de conexiones de entrada',
        ylabel='Promedio de |peso| hacia la capa oculta',
    )
    axis.tick_params(axis='x', rotation=20)
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return dict(zip(FEATURES, magnitudes))


def run_e1(project_root):
    frame, paths = _load_processed(project_root)
    results_dir = paths['results'] / 'E1'
    figures_dir = paths['figures']
    results_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)

    sanity = _synthetic_sanity_check()
    gradient_model = MLP(n_features=2, hidden_size=2, seed=19)
    gradient_error = gradient_check(
        gradient_model,
        [[0.2, -0.3], [0.7, 0.1]],
        [0, 1],
    )
    gradient_report = {
        'max_absolute_difference': gradient_error,
        'epsilon': 1e-6,
        'tolerance': 1e-5,
        'passed': gradient_error < 1e-5,
    }
    if not gradient_report['passed']:
        raise AssertionError(f'Gradient check failed: {gradient_report}')

    partitions = {
        name: frame.loc[frame['Particion'] == name].reset_index(drop=True)
        for name in ('train', 'validation', 'test')
    }
    x_train, y_train = _array_data(partitions['train'])
    x_validation, y_validation = _array_data(partitions['validation'])
    x_test, y_test = _array_data(partitions['test'])
    test_frame = partitions['test']

    all_seed_metrics = []
    primary_model = None
    primary_history = None
    primary_probabilities = None
    primary_training_seconds = None

    for seed in SEEDS:
        model = MLP(
            n_features=len(FEATURES),
            hidden_size=HIDDEN_SIZE,
            learning_rate=E1_LEARNING_RATE,
            seed=seed,
        )
        start = time.perf_counter()
        history = model.fit(
            x_train,
            y_train,
            epochs=E1_EPOCHS,
            validation_data=(x_validation, y_validation),
        )
        training_seconds = time.perf_counter() - start

        validation_probabilities = model.predict_proba(x_validation)
        validation_predictions = [
            int(value >= THRESHOLD) for value in validation_probabilities
        ]
        start = time.perf_counter()
        test_probabilities = model.predict_proba(x_test)
        inference_seconds = time.perf_counter() - start
        test_predictions = [int(value >= THRESHOLD) for value in test_probabilities]
        metrics = _calculate_metrics(y_test, test_predictions)
        metrics.update(
            {
                'model': 'E1 MLP propio',
                'seed': seed,
                'hidden_size': HIDDEN_SIZE,
                'learning_rate': E1_LEARNING_RATE,
                'epochs': E1_EPOCHS,
                'optimizer': 'full-batch gradient descent',
                'activation': 'tanh hidden; sigmoid output',
                'training_seconds': training_seconds,
                'inference_seconds': inference_seconds,
                'validation_accuracy': _calculate_metrics(
                    y_validation, validation_predictions
                )['accuracy'],
            }
        )
        all_seed_metrics.append(metrics)

        if seed == MAIN_SEED:
            primary_model = model
            primary_history = history
            primary_probabilities = test_probabilities
            primary_training_seconds = training_seconds
            history_frame = pd.DataFrame(
                {
                    'epoch': range(1, E1_EPOCHS + 1),
                    'train_loss': history['train_loss'],
                    'validation_loss': history['validation_loss'],
                }
            )
            history_frame.to_csv(results_dir / 'historial_entrenamiento_seed_42.csv', index=False)

    if primary_model is None:
        raise RuntimeError('The main seed is missing from the configured seed list')

    _save_metrics(results_dir / 'metricas_por_semilla.csv', all_seed_metrics)
    primary_metrics = next(row for row in all_seed_metrics if row['seed'] == MAIN_SEED)
    _save_predictions(
        test_frame,
        primary_probabilities,
        paths['results'] / 'predicciones_e1_seed_42.csv',
    )
    _plot_confusion(
        primary_metrics,
        figures_dir / 'e1_matriz_confusion_seed_42.png',
        'E1 MLP propio - test, semilla 42',
    )
    _plot_e1_history(
        primary_history, figures_dir / 'e1_perdida_seed_42.png'
    )
    weight_magnitudes = _plot_input_weight_magnitudes(
        primary_model, figures_dir / 'e1_magnitud_pesos_seed_42.png'
    )
    weight_rows = []
    for feature_index, feature in enumerate(FEATURES):
        for hidden_index in range(primary_model.hidden_size):
            weight_rows.append(
                {
                    'layer': 'input_hidden',
                    'source': feature,
                    'target': f'hidden_{hidden_index + 1}',
                    'weight': primary_model.weights_1[feature_index][hidden_index],
                }
            )
    for hidden_index in range(primary_model.hidden_size):
        weight_rows.append(
            {
                'layer': 'hidden_bias',
                'source': 'bias',
                'target': f'hidden_{hidden_index + 1}',
                'weight': primary_model.biases_1[hidden_index],
            }
        )
        weight_rows.append(
            {
                'layer': 'hidden_output',
                'source': f'hidden_{hidden_index + 1}',
                'target': 'output',
                'weight': primary_model.weights_2[hidden_index],
            }
        )
    weight_rows.append(
        {
            'layer': 'output_bias',
            'source': 'bias',
            'target': 'output',
            'weight': primary_model.bias_2,
        }
    )
    pd.DataFrame(weight_rows).to_csv(results_dir / 'pesos_seed_42.csv', index=False)

    majority_label = max(set(y_train), key=y_train.count)
    baseline_predictions = [majority_label] * len(y_test)
    baseline = _calculate_metrics(y_test, baseline_predictions)
    baseline['model'] = 'Baseline: clase mayoritaria de train'
    baseline['majority_label_from_train'] = majority_label
    pd.DataFrame([baseline]).to_csv(
        results_dir / 'baseline_seed_42.csv', index=False
    )
    environment = {
        'python': sys.version,
        'platform': platform.platform(),
        'numpy': np.__version__,
        'pandas': pd.__version__,
        'scikit_learn': sklearn.__version__,
        'cpu_count_logical': os.cpu_count(),
        'local_execution': True,
        'monetary_cost': 'No se incurrió en cargos de nube; no se valoró el tiempo local.',
    }
    pd.DataFrame(
        [{'property': key, 'value': value} for key, value in environment.items()]
    ).to_csv(results_dir / 'entorno.csv', index=False)
    print(
        'E1 completed:',
        json.dumps(
            {
                'gradient_check': gradient_report,
                'test_seed_42': primary_metrics,
                'training_seconds_seed_42': primary_training_seconds,
                'baseline': baseline,
            },
            indent=2,
        ),
    )
    return {
        'metrics_by_seed': all_seed_metrics,
        'metrics_seed_42': primary_metrics,
        'gradient_check': gradient_report,
        'synthetic_sanity': sanity,
        'baseline': baseline,
    }


def _save_comparison_plot(summary_frame, output_path):
    metric = 'f1_mean'
    fig, axis = plt.subplots(figsize=(7, 4))
    axis.bar(
        summary_frame['model'],
        summary_frame[metric],
        yerr=summary_frame['f1_std'],
        capsize=5,
        color=['#4472C4', '#ED7D31'],
    )
    axis.set(
        title='E3: comparación de F1 en test por semillas',
        ylabel='F1 para clase positiva 1',
        ylim=(0, 1),
    )
    axis.tick_params(axis='x', rotation=10)
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)


def run_e3(project_root):
    frame, paths = _load_processed(project_root)
    results_dir = paths['results'] / 'E3'
    figures_dir = paths['figures']
    results_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)
    partitions = {
        name: frame.loc[frame['Particion'] == name].reset_index(drop=True)
        for name in ('train', 'validation', 'test')
    }
    x_train, y_train = _array_data(partitions['train'])
    x_validation, y_validation = _array_data(partitions['validation'])
    x_test, y_test = _array_data(partitions['test'])

    configuration = {
        'class': 'sklearn.neural_network.MLPClassifier',
        'scikit_learn_version': sklearn.__version__,
        'hidden_layer_sizes': [HIDDEN_SIZE],
        'activation': 'tanh',
        'solver': 'adam',
        'alpha': 0.0001,
        'learning_rate_init': 0.001,
        'max_iter': 600,
        'tol': 0.0001,
        'early_stopping': False,
        'threshold': THRESHOLD,
        'seeds': SEEDS,
        'input_scale': 'same E2 train-fitted z-score parameters',
        'positive_label': 1,
    }
    all_seed_metrics = []
    main_probabilities = None
    convergence_notes = {}
    for seed in SEEDS:
        model = MLPClassifier(
            hidden_layer_sizes=(HIDDEN_SIZE,),
            activation='tanh',
            solver='adam',
            alpha=0.0001,
            learning_rate_init=0.001,
            max_iter=600,
            tol=0.0001,
            early_stopping=False,
            random_state=seed,
        )
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter('always')
            start = time.perf_counter()
            model.fit(x_train, y_train)
            training_seconds = time.perf_counter() - start
        convergence_notes[str(seed)] = [str(item.message) for item in captured]

        validation_probabilities = model.predict_proba(x_validation)[:, 1].tolist()
        validation_predictions = [
            int(value >= THRESHOLD) for value in validation_probabilities
        ]
        start = time.perf_counter()
        test_probabilities = model.predict_proba(x_test)[:, 1].tolist()
        inference_seconds = time.perf_counter() - start
        test_predictions = [int(value >= THRESHOLD) for value in test_probabilities]
        metrics = _calculate_metrics(y_test, test_predictions)
        metrics.update(
            {
                'model': 'E3 scikit-learn MLPClassifier',
                'seed': seed,
                'hidden_size': HIDDEN_SIZE,
                'optimizer': 'Adam',
                'activation': 'tanh hidden; sigmoid probability output',
                'iterations_run': int(model.n_iter_),
                'training_seconds': training_seconds,
                'inference_seconds': inference_seconds,
                'validation_accuracy': _calculate_metrics(
                    y_validation, validation_predictions
                )['accuracy'],
            }
        )
        all_seed_metrics.append(metrics)
        if seed == MAIN_SEED:
            main_probabilities = test_probabilities
            _save_predictions(
                partitions['test'],
                test_probabilities,
                paths['results'] / 'predicciones_e3_seed_42.csv',
            )

    if main_probabilities is None:
        raise RuntimeError('The main seed is missing from the configured seed list')

    metrics_frame = pd.DataFrame(all_seed_metrics)
    metrics_frame.to_csv(results_dir / 'metricas_por_semilla.csv', index=False)
    summary = (
        metrics_frame.groupby('model', as_index=False)
        .agg(
            accuracy_mean=('accuracy', 'mean'),
            accuracy_std=('accuracy', 'std'),
            precision_mean=('precision_class_1', 'mean'),
            precision_std=('precision_class_1', 'std'),
            recall_mean=('recall_class_1', 'mean'),
            recall_std=('recall_class_1', 'std'),
            f1_mean=('f1_class_1', 'mean'),
            f1_std=('f1_class_1', 'std'),
            training_seconds_mean=('training_seconds', 'mean'),
            training_seconds_std=('training_seconds', 'std'),
            inference_seconds_mean=('inference_seconds', 'mean'),
        )
    )
    summary.to_csv(results_dir / 'resumen_semillas.csv', index=False)
    pd.DataFrame(
        [
            {
                'parameter': key,
                'value': json.dumps(value, ensure_ascii=False)
                if isinstance(value, (list, dict))
                else value,
            }
            for key, value in configuration.items()
        ]
    ).to_csv(results_dir / 'configuracion.csv', index=False)
    pd.DataFrame(
        [
            {'seed': seed, 'warnings': ' | '.join(messages)}
            for seed, messages in convergence_notes.items()
        ]
    ).to_csv(results_dir / 'advertencias_convergencia.csv', index=False)

    e1_metrics_path = paths['results'] / 'E1' / 'metricas_por_semilla.csv'
    if not e1_metrics_path.is_file():
        raise FileNotFoundError('Run E1 before comparing results in E3')
    e1_metrics = pd.read_csv(e1_metrics_path)
    comparison = pd.concat(
        [e1_metrics, metrics_frame], ignore_index=True, sort=False
    )
    comparison.to_csv(results_dir / 'comparacion_por_semilla.csv', index=False)
    comparison_summary = (
        comparison.groupby('model', as_index=False)
        .agg(
            accuracy_mean=('accuracy', 'mean'),
            accuracy_std=('accuracy', 'std'),
            precision_mean=('precision_class_1', 'mean'),
            recall_mean=('recall_class_1', 'mean'),
            f1_mean=('f1_class_1', 'mean'),
            f1_std=('f1_class_1', 'std'),
            training_seconds_mean=('training_seconds', 'mean'),
            inference_seconds_mean=('inference_seconds', 'mean'),
        )
    )
    comparison_summary.to_csv(results_dir / 'comparacion_resumen.csv', index=False)
    _save_comparison_plot(
        comparison_summary, figures_dir / 'e3_comparacion_f1.png'
    )
    primary = next(row for row in all_seed_metrics if row['seed'] == MAIN_SEED)
    _plot_confusion(
        primary,
        figures_dir / 'e3_matriz_confusion_seed_42.png',
        'E3 MLPClassifier - test, semilla 42',
    )
    print(
        'E3 completed:',
        comparison_summary.to_json(orient='records', indent=2),
    )
    return comparison_summary


def run_all(project_root):
    run_e2(project_root)
    run_e1(project_root)
    return run_e3(project_root)


if __name__ == '__main__':
    project_directory = Path(__file__).resolve().parents[1]
    run_all(project_directory)