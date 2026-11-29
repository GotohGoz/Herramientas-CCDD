'''Local E4 prototype: validate predictions, persist them, and report a threshold.'''

import argparse
import json
import logging
import math
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd


REQUIRED_COLUMNS = {'ID', 'y_real', 'probabilidad_1'}


def _metrics(actual, predicted, threshold):
    tp = sum(a == 1 and p == 1 for a, p in zip(actual, predicted))
    tn = sum(a == 0 and p == 0 for a, p in zip(actual, predicted))
    fp = sum(a == 0 and p == 1 for a, p in zip(actual, predicted))
    fn = sum(a == 1 and p == 0 for a, p in zip(actual, predicted))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )
    return {
        'threshold': threshold,
        'n': len(actual),
        'positive_label': 1,
        'accuracy': (tp + tn) / len(actual),
        'precision_class_1': precision,
        'recall_class_1': recall,
        'f1_class_1': f1,
        'confusion_matrix': [[tn, fp], [fn, tp]],
        'predicted_class_counts': {
            '0': tn + fn,
            '1': tp + fp,
        },
    }


def _configure_logger(output_dir):
    output_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger('e4_local_prototype')
    logger.setLevel(logging.INFO)
    logger.propagate = False
    handler = logging.FileHandler(output_dir / 'prototipo.log', encoding='utf-8')
    handler.setFormatter(
        logging.Formatter('%(asctime)s %(levelname)s %(message)s')
    )
    logger.addHandler(handler)
    return logger, handler


def _write_confusion_matrix(metrics, destination):
    matrix = metrics['confusion_matrix']
    figure, axis = plt.subplots(figsize=(5, 4))
    image = axis.imshow(matrix, cmap='Blues')
    for row in range(2):
        for column in range(2):
            axis.text(
                column,
                row,
                str(matrix[row][column]),
                ha='center',
                va='center',
            )
    axis.set_xticks([0, 1], ['0', '1'])
    axis.set_yticks([0, 1], ['0', '1'])
    axis.set_xlabel('Predicción')
    axis.set_ylabel('Etiqueta real')
    axis.set_title(f'Reporte E4: umbral {metrics['threshold']:.2f}')
    figure.colorbar(image, ax=axis)
    figure.tight_layout()
    figure.savefig(destination, dpi=150)
    plt.close(figure)


def run_prototype(
    predictions_path,
    output_dir,
    threshold=0.5,
    model_name='E3 MLPClassifier (semilla 42)',
):
    try:
        threshold = float(threshold)
    except (TypeError, ValueError) as error:
        raise ValueError('threshold must be between zero and one') from error
    if not math.isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError('threshold must be between zero and one')
    source_path = Path(predictions_path).resolve()
    destination = Path(output_dir).resolve()
    if not source_path.is_file():
        raise FileNotFoundError(f'Predictions file not found: {source_path}')

    data = pd.read_csv(source_path)
    missing_columns = REQUIRED_COLUMNS - set(data.columns)
    if missing_columns:
        raise ValueError(f'Predictions are missing columns: {sorted(missing_columns)}')
    if data.empty:
        raise ValueError('Predictions file must contain at least one row')
    if data['ID'].isna().any() or data['ID'].duplicated().any():
        raise ValueError('ID values must be present and unique')

    for column in ('y_real', 'probabilidad_1'):
        data[column] = pd.to_numeric(data[column], errors='raise')
        if not data[column].map(math.isfinite).all():
            raise ValueError(f'{column} must contain finite values')
    if not set(data['y_real'].unique()).issubset({0, 1}):
        raise ValueError('y_real must contain only binary values 0 and 1')
    if not data['probabilidad_1'].between(0.0, 1.0).all():
        raise ValueError('probabilidad_1 values must be between zero and one')

    actual = data['y_real'].astype(int).tolist()
    probabilities = data['probabilidad_1'].astype(float).tolist()
    predicted = [int(value >= threshold) for value in probabilities]
    metrics = _metrics(actual, predicted, float(threshold))
    run_id = str(uuid.uuid4())
    generated_at = datetime.now().astimezone().isoformat(timespec='seconds')
    output_name = f'{source_path.stem}_umbral_{threshold:.2f}'.replace('.', '_')
    logger, log_handler = _configure_logger(destination)

    database_path = destination / 'analitica.sqlite'
    with sqlite3.connect(database_path) as connection:
        connection.execute('PRAGMA foreign_keys = ON')
        connection.execute(
            '''
            CREATE TABLE IF NOT EXISTS e4_runs (
                run_id TEXT PRIMARY KEY,
                generated_at TEXT NOT NULL,
                source_file TEXT NOT NULL,
                model_name TEXT NOT NULL,
                threshold REAL NOT NULL,
                n INTEGER NOT NULL,
                accuracy REAL NOT NULL,
                precision_class_1 REAL NOT NULL,
                recall_class_1 REAL NOT NULL,
                f1_class_1 REAL NOT NULL,
                tn INTEGER NOT NULL,
                fp INTEGER NOT NULL,
                fn INTEGER NOT NULL,
                tp INTEGER NOT NULL
            )
            '''
        )
        connection.execute(
            '''
            CREATE TABLE IF NOT EXISTS e4_predictions (
                run_id TEXT NOT NULL,
                id INTEGER NOT NULL,
                y_real INTEGER NOT NULL,
                probabilidad_1 REAL NOT NULL,
                prediccion INTEGER NOT NULL,
                PRIMARY KEY (run_id, id),
                FOREIGN KEY (run_id) REFERENCES e4_runs(run_id)
            )
            '''
        )
        tn, fp = metrics['confusion_matrix'][0]
        fn, tp = metrics['confusion_matrix'][1]
        connection.execute(
            '''
            INSERT INTO e4_runs (
                run_id, generated_at, source_file, model_name, threshold, n,
                accuracy, precision_class_1, recall_class_1, f1_class_1,
                tn, fp, fn, tp
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''',
            (
                run_id,
                generated_at,
                source_path.name,
                model_name,
                float(threshold),
                metrics['n'],
                metrics['accuracy'],
                metrics['precision_class_1'],
                metrics['recall_class_1'],
                metrics['f1_class_1'],
                tn,
                fp,
                fn,
                tp,
            ),
        )
        connection.executemany(
            '''
            INSERT INTO e4_predictions (
                run_id, id, y_real, probabilidad_1, prediccion
            ) VALUES (?, ?, ?, ?, ?)
            ''',
            [
                (run_id, int(identifier), label, probability, prediction)
                for identifier, label, probability, prediction in zip(
                    data['ID'], actual, probabilities, predicted
                )
            ],
        )
        persisted_rows = connection.execute(
            'SELECT COUNT(*) FROM e4_predictions WHERE run_id = ?', (run_id,)
        ).fetchone()[0]
    connection.close()
    if persisted_rows != len(data):
        raise RuntimeError(
            f'Database integrity check failed: expected {len(data)}, got {persisted_rows}'
        )

    report = {
        'run_id': run_id,
        'generated_at': generated_at,
        # Solo nombres de archivo: el reporte no expone rutas locales ni usuarios.
        'source_file': source_path.name,
        'model_name': model_name,
        'database': database_path.name,
        'persisted_prediction_rows': persisted_rows,
        **metrics,
    }
    pd.DataFrame(
        [
            {
                key: value
                for key, value in report.items()
                if key != 'confusion_matrix'
            }
        ]
    ).to_csv(destination / f'reporte_{output_name}.csv', index=False)
    _write_confusion_matrix(
        metrics, destination / f'matriz_confusion_{output_name}.png'
    )
    logger.info(
        'run_id=%s model=%s threshold=%.2f rows=%s accuracy=%.6f f1=%.6f',
        run_id,
        model_name,
        threshold,
        persisted_rows,
        metrics['accuracy'],
        metrics['f1_class_1'],
    )
    logger.removeHandler(log_handler)
    log_handler.close()
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--predictions', required=True, type=Path)
    parser.add_argument('--output-dir', type=Path, default=Path('Resultados/E4'))
    parser.add_argument('--threshold', type=float, default=0.5)
    parser.add_argument(
        '--model-name', default='E3 MLPClassifier (semilla 42)'
    )
    arguments = parser.parse_args()
    run_prototype(
        arguments.predictions,
        arguments.output_dir,
        threshold=arguments.threshold,
        model_name=arguments.model_name,
    )


if __name__ == '__main__':
    main()
