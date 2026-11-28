import csv
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

# Para ejecutar siete pruebas automáticas y comprobar que todas las piezas del MLP funcionan correctamente
# .\.venv\Scripts\python.exe -m unittest discover -s .\Prueba1_y_Anteproyecto\Tests -v

PROJECT_DIR = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PROJECT_DIR / 'Scripts'
sys.path.insert(0, str(SCRIPTS_DIR))

from modelo_mlp import MLP, gradient_check
from prototipo_analitico import run_prototype
from workflow import _fit_scaler, _stratified_partitions
import pandas as pd


class MLPTests(unittest.TestCase):
    def test_gradient_check_matches_finite_differences(self):
        model = MLP(n_features=2, hidden_size=2, seed=19)
        error = gradient_check(
            model,
            [[0.2, -0.3], [0.7, 0.1]],
            [0, 1],
        )
        self.assertLess(error, 1e-5)

    def test_training_reduces_loss_on_small_synthetic_data(self):
        features = [[-1, -1], [1, 1], [-1, 1], [1, -1]]
        labels = [0, 1, 0, 1]
        model = MLP(2, 4, learning_rate=0.1, seed=1)
        initial_loss, _ = model.loss_and_gradients(features, labels)
        model.fit(features, labels, epochs=100)
        final_loss, _ = model.loss_and_gradients(features, labels)
        self.assertLess(final_loss, initial_loss)

    def test_rejects_invalid_dimensions_and_labels(self):
        model = MLP(2, 3)
        with self.assertRaises(ValueError):
            model.predict_proba([[1.0]])
        with self.assertRaises(ValueError):
            model.loss_and_gradients([[0.0, 1.0]], [2])


class DataPreparationTests(unittest.TestCase):
    def test_stratified_split_is_complete_reproducible_and_balanced(self):
        labels = [0] * 100 + [1] * 80
        first = _stratified_partitions(labels, seed=42)
        second = _stratified_partitions(labels, seed=42)
        self.assertEqual(first, second)
        self.assertEqual(len(first), len(labels))
        for label in (0, 1):
            indices = [i for i, value in enumerate(labels) if value == label]
            counts = {
                name: sum(first[index] == name for index in indices)
                for name in ('train', 'validation', 'test')
            }
            self.assertAlmostEqual(counts['train'] / len(indices), 0.6, delta=0.02)
            self.assertAlmostEqual(counts['validation'] / len(indices), 0.2, delta=0.02)
            self.assertAlmostEqual(counts['test'] / len(indices), 0.2, delta=0.02)

    def test_scaler_is_fitted_only_on_train_rows(self):
        frame = pd.DataFrame(
            {
                'Varianza': [1.0, 3.0, 100.0],
                'Asimetria': [2.0, 4.0, -50.0],
                'Curtosis': [0.0, 2.0, 99.0],
                'Entropia': [4.0, 8.0, 200.0],
            }
        )
        scaler = _fit_scaler(frame, [True, True, False])
        self.assertEqual(scaler['mean']['Varianza'], 2.0)
        self.assertEqual(scaler['mean']['Asimetria'], 3.0)

    def test_identical_records_do_not_cross_partitions(self):
        labels = [0] * 30 + [1] * 30
        features = [[index, index % 4] for index in range(60)]
        features[1] = features[0]
        features[31] = features[30]
        partitions = _stratified_partitions(
            labels, seed=42, feature_rows=features
        )
        self.assertEqual(partitions[0], partitions[1])
        self.assertEqual(partitions[30], partitions[31])


class PrototypeTests(unittest.TestCase):
    def test_threshold_change_is_persisted_as_a_distinct_run(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            predictions = root / 'predicciones.csv'
            with predictions.open('w', newline='', encoding='utf-8') as file:
                writer = csv.writer(file)
                writer.writerow(['ID', 'y_real', 'probabilidad_1', 'prediccion'])
                writer.writerow([1, 1, 0.7, 1])
                writer.writerow([2, 0, 0.3, 0])

            first = run_prototype(predictions, root / 'out', threshold=0.5)
            second = run_prototype(predictions, root / 'out', threshold=0.8)
            self.assertNotEqual(
                first['predicted_class_counts'], second['predicted_class_counts']
            )
            connection = sqlite3.connect(root / 'out' / 'analitica.sqlite')
            try:
                runs = connection.execute('SELECT COUNT(*) FROM e4_runs').fetchone()[0]
                rows = connection.execute(
                    'SELECT COUNT(*) FROM e4_predictions'
                ).fetchone()[0]
            finally:
                connection.close()
            self.assertEqual(runs, 2)
            self.assertEqual(rows, 4)
            report_path = root / 'out' / 'reporte_predicciones_umbral_0_80.csv'
            self.assertTrue(report_path.is_file())
            with report_path.open(encoding='utf-8', newline='') as file:
                report = next(csv.DictReader(file))
            self.assertEqual(float(report['threshold']), 0.8)


if __name__ == '__main__':
    unittest.main()