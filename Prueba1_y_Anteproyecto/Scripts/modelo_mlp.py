'''Small binary MLP implemented with the Python standard library only.'''

import math
import random


def _as_finite_float(value, name):
    try:
        converted = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f'{name} must contain numeric values') from error
    if not math.isfinite(converted):
        raise ValueError(f'{name} must contain only finite values')
    return converted


class MLP:
    '''A d-h-1 network with tanh hidden units and a sigmoid output.'''

    def __init__(self, n_features, hidden_size, learning_rate=0.03, seed=42):
        if not isinstance(n_features, int) or n_features < 1:
            raise ValueError('n_features must be a positive integer')
        if not isinstance(hidden_size, int) or hidden_size < 1:
            raise ValueError('hidden_size must be a positive integer')
        try:
            learning_rate = float(learning_rate)
        except (TypeError, ValueError) as error:
            raise ValueError(
                'learning_rate must be finite and greater than zero'
            ) from error
        if not math.isfinite(learning_rate) or learning_rate <= 0:
            raise ValueError('learning_rate must be finite and greater than zero')

        self.n_features = n_features
        self.hidden_size = hidden_size
        self.learning_rate = learning_rate
        generator = random.Random(seed)
        limit_1 = math.sqrt(6.0 / (n_features + hidden_size))
        limit_2 = math.sqrt(6.0 / (hidden_size + 1))
        self.weights_1 = [
            [generator.uniform(-limit_1, limit_1) for _ in range(hidden_size)]
            for _ in range(n_features)
        ]
        self.biases_1 = [0.0 for _ in range(hidden_size)]
        self.weights_2 = [generator.uniform(-limit_2, limit_2) for _ in range(hidden_size)]
        self.bias_2 = 0.0

    def _validate_data(self, features, labels=None):
        if not features:
            raise ValueError('features must contain at least one observation')

        checked_features = []
        for row in features:
            if len(row) != self.n_features:
                raise ValueError(
                    f'each observation must have {self.n_features} features'
                )
            checked_features.append(
                [_as_finite_float(value, 'features') for value in row]
            )

        if labels is None:
            return checked_features, None
        if len(labels) != len(checked_features):
            raise ValueError('features and labels must have the same number of rows')

        checked_labels = []
        for label in labels:
            value = _as_finite_float(label, 'labels')
            if value not in (0.0, 1.0):
                raise ValueError('binary labels must be either 0 or 1')
            checked_labels.append(value)
        return checked_features, checked_labels

    @staticmethod
    def _sigmoid(logit):
        if logit >= 0:
            return 1.0 / (1.0 + math.exp(-logit))
        exponential = math.exp(logit)
        return exponential / (1.0 + exponential)

    def _forward_one(self, row):
        hidden = []
        for hidden_index in range(self.hidden_size):
            activation_input = self.biases_1[hidden_index]
            for feature_index in range(self.n_features):
                activation_input += (
                    row[feature_index]
                    * self.weights_1[feature_index][hidden_index]
                )
            hidden.append(math.tanh(activation_input))

        logit = self.bias_2
        for hidden_index in range(self.hidden_size):
            logit += hidden[hidden_index] * self.weights_2[hidden_index]
        return hidden, logit

    def predict_proba(self, features):
        checked_features, _ = self._validate_data(features)
        probabilities = []
        for row in checked_features:
            _, logit = self._forward_one(row)
            probabilities.append(self._sigmoid(logit))
        return probabilities

    def predict(self, features, threshold=0.5):
        try:
            threshold = float(threshold)
        except (TypeError, ValueError) as error:
            raise ValueError('threshold must be between zero and one') from error
        if not math.isfinite(threshold) or not 0 <= threshold <= 1:
            raise ValueError('threshold must be between zero and one')
        return [
            int(probability >= threshold)
            for probability in self.predict_proba(features)
        ]

    def loss_and_gradients(self, features, labels):
        checked_features, checked_labels = self._validate_data(features, labels)
        n_rows = len(checked_features)
        grad_weights_1 = [
            [0.0 for _ in range(self.hidden_size)]
            for _ in range(self.n_features)
        ]
        grad_biases_1 = [0.0 for _ in range(self.hidden_size)]
        grad_weights_2 = [0.0 for _ in range(self.hidden_size)]
        grad_bias_2 = 0.0
        total_loss = 0.0

        for row, label in zip(checked_features, checked_labels):
            hidden, logit = self._forward_one(row)
            total_loss += max(logit, 0.0) - label * logit + math.log1p(
                math.exp(-abs(logit))
            )
            delta_output = self._sigmoid(logit) - label
            grad_bias_2 += delta_output

            for hidden_index in range(self.hidden_size):
                grad_weights_2[hidden_index] += (
                    hidden[hidden_index] * delta_output
                )
                delta_hidden = (
                    delta_output
                    * self.weights_2[hidden_index]
                    * (1.0 - hidden[hidden_index] ** 2)
                )
                grad_biases_1[hidden_index] += delta_hidden
                for feature_index in range(self.n_features):
                    grad_weights_1[feature_index][hidden_index] += (
                        row[feature_index] * delta_hidden
                    )

        scale = 1.0 / n_rows
        gradients = {
            'weights_1': [
                [value * scale for value in row] for row in grad_weights_1
            ],
            'biases_1': [value * scale for value in grad_biases_1],
            'weights_2': [value * scale for value in grad_weights_2],
            'bias_2': grad_bias_2 * scale,
        }
        return total_loss * scale, gradients

    def fit(self, features, labels, epochs, validation_data=None):
        if not isinstance(epochs, int) or epochs < 1:
            raise ValueError('epochs must be a positive integer')
        checked_features, checked_labels = self._validate_data(features, labels)
        validation = None
        if validation_data is not None:
            validation = self._validate_data(*validation_data)

        history = {'train_loss': [], 'validation_loss': []}
        for _ in range(epochs):
            train_loss, gradients = self.loss_and_gradients(
                checked_features, checked_labels
            )
            history['train_loss'].append(train_loss)

            if validation is not None:
                validation_loss, _ = self.loss_and_gradients(*validation)
                history['validation_loss'].append(validation_loss)

            for feature_index in range(self.n_features):
                for hidden_index in range(self.hidden_size):
                    self.weights_1[feature_index][hidden_index] -= (
                        self.learning_rate
                        * gradients['weights_1'][feature_index][hidden_index]
                    )
            for hidden_index in range(self.hidden_size):
                self.biases_1[hidden_index] -= (
                    self.learning_rate * gradients['biases_1'][hidden_index]
                )
                self.weights_2[hidden_index] -= (
                    self.learning_rate * gradients['weights_2'][hidden_index]
                )
            self.bias_2 -= self.learning_rate * gradients['bias_2']

        return history


def gradient_check(model, features, labels, epsilon=1e-6):
    '''Return the largest absolute analytical/numerical gradient difference.'''
    _, gradients = model.loss_and_gradients(features, labels)
    largest_difference = 0.0

    def compare(getter, setter, analytical):
        nonlocal largest_difference
        original = getter()
        setter(original + epsilon)
        plus_loss, _ = model.loss_and_gradients(features, labels)
        setter(original - epsilon)
        minus_loss, _ = model.loss_and_gradients(features, labels)
        setter(original)
        numerical = (plus_loss - minus_loss) / (2.0 * epsilon)
        largest_difference = max(
            largest_difference, abs(numerical - analytical)
        )

    for feature_index in range(model.n_features):
        for hidden_index in range(model.hidden_size):
            compare(
                lambda i=feature_index, j=hidden_index: model.weights_1[i][j],
                lambda value, i=feature_index, j=hidden_index: model.weights_1[i].__setitem__(j, value),
                gradients['weights_1'][feature_index][hidden_index],
            )
    for hidden_index in range(model.hidden_size):
        compare(
            lambda j=hidden_index: model.biases_1[j],
            lambda value, j=hidden_index: model.biases_1.__setitem__(j, value),
            gradients['biases_1'][hidden_index],
        )
        compare(
            lambda j=hidden_index: model.weights_2[j],
            lambda value, j=hidden_index: model.weights_2.__setitem__(j, value),
            gradients['weights_2'][hidden_index],
        )
    compare(
        lambda: model.bias_2,
        lambda value: setattr(model, 'bias_2', value),
        gradients['bias_2'],
    )
    return largest_difference