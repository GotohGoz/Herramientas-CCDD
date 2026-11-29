'''Análisis de sensibilidad de E1 usando SOLO el conjunto de validación.

Responde a una pregunta del análisis de E1: la curva de pérdida sigue bajando
en la época 180, ¿el modelo está subajustado? Para comprobarlo sin tocar el
test, se entrena el mismo MLP propio con varias tasas y presupuestos de
épocas, con las cinco semillas del protocolo, y se reporta la pérdida y la
exactitud en validación. El conjunto de prueba no se lee en este script.

Uso (desde la raíz del repositorio):
    python Prueba1_y_Anteproyecto/Scripts/sensibilidad_e1.py
'''

import statistics
import sys
import time
from pathlib import Path

import pandas as pd

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))

from modelo_mlp import MLP  # noqa: E402
from workflow import FEATURES, HIDDEN_SIZE, SEEDS, THRESHOLD, _array_data, _load_processed  # noqa: E402

LEARNING_RATES = [0.03, 0.1, 0.3]
EPOCH_BUDGETS = [180, 600]


def main():
    project_root = SCRIPTS_DIR.parent
    frame, paths = _load_processed(project_root)
    train = frame.loc[frame['Particion'] == 'train'].reset_index(drop=True)
    validation = frame.loc[frame['Particion'] == 'validation'].reset_index(drop=True)
    x_train, y_train = _array_data(train)
    x_validation, y_validation = _array_data(validation)

    rows = []
    for learning_rate in LEARNING_RATES:
        for epochs in EPOCH_BUDGETS:
            losses, accuracies, seconds = [], [], []
            for seed in SEEDS:
                model = MLP(len(FEATURES), HIDDEN_SIZE, learning_rate=learning_rate, seed=seed)
                start = time.perf_counter()
                history = model.fit(x_train, y_train, epochs=epochs,
                                    validation_data=(x_validation, y_validation))
                seconds.append(time.perf_counter() - start)
                losses.append(history['validation_loss'][-1])
                predictions = [int(p >= THRESHOLD) for p in model.predict_proba(x_validation)]
                accuracies.append(sum(int(a == b) for a, b in zip(predictions, y_validation)) / len(y_validation))
            rows.append({
                'learning_rate': learning_rate,
                'epochs': epochs,
                'validation_loss_mean': statistics.mean(losses),
                'validation_accuracy_mean': statistics.mean(accuracies),
                'validation_accuracy_min': min(accuracies),
                'validation_accuracy_std': statistics.pstdev(accuracies),
                'training_seconds_mean': statistics.mean(seconds),
                'is_reported_configuration': learning_rate == 0.03 and epochs == 180,
            })
            print(rows[-1])

    output = paths['results'] / 'E1' / 'sensibilidad_validacion.csv'
    pd.DataFrame(rows).to_csv(output, index=False)
    print('Guardado en', output)


if __name__ == '__main__':
    main()
