"""Small trainable neural models for controlled representation experiments."""
import math
import random


def sigmoid(value):
    # Stable even when the input is a large negative number.
    if value >= 0:
        return 1 / (1 + math.exp(-value))
    scaled = math.exp(value)
    return scaled / (1 + scaled)


class PatchAutoencoder:
    """A 9-input, 4-hidden-unit, 9-output neural autoencoder.

    Train one normalized patch at a time using reconstruction loss. Hidden
    activations can be evaluated with a frozen encoder before changing the
    representation used by a downstream detector.
    """

    input_size = 9
    hidden_size = 4

    def __init__(self, seed=0, learning_rate=.1):
        if not 0 < learning_rate <= 1:
            raise ValueError('learning rate must be in (0, 1]')
        rng = random.Random(seed)
        self.learning_rate = learning_rate
        self.encoder = [[rng.uniform(-.6, .6) for _ in range(self.input_size)]
                        for _ in range(self.hidden_size)]
        self.decoder = [[rng.uniform(-.6, .6) for _ in range(self.hidden_size)]
                        for _ in range(self.input_size)]
        self.encoder_bias = [0.] * self.hidden_size
        self.decoder_bias = [0.] * self.input_size
        self.observations = 0

    def _validate(self, patch):
        values = list(patch)
        if (len(values) != self.input_size or
                any(not math.isfinite(value) or not 0 <= value <= 1 for value in values)):
            raise ValueError('expected a normalized 3x3 patch')
        return values

    @staticmethod
    def _layer(values, weights, biases):
        return [sigmoid(sum(weight * value for weight, value in zip(row, values)) + bias)
                for row, bias in zip(weights, biases)]

    def encode(self, patch):
        return self._layer(self._validate(patch), self.encoder, self.encoder_bias)

    def reconstruct(self, patch):
        return self._layer(self.encode(patch), self.decoder, self.decoder_bias)

    @staticmethod
    def _loss(values, output):
        eps = 1e-9
        return -sum(value * math.log(max(eps, predicted))
                    + (1 - value) * math.log(max(eps, 1 - predicted))
                    for value, predicted in zip(values, output)) / len(values)

    def loss(self, patch):
        values = self._validate(patch)
        return self._loss(values, self.reconstruct(values))

    def observe(self, patch):
        values = self._validate(patch)
        hidden = self._layer(values, self.encoder, self.encoder_bias)
        output = self._layer(hidden, self.decoder, self.decoder_bias)
        # Sigmoid plus binary cross-entropy gives dL/dlogit = prediction-target.
        # Compute both gradients from the original weights before updating.
        output_error = [(predicted - value) / self.input_size
                        for value, predicted in zip(values, output)]
        hidden_error = [
            h * (1 - h) * sum(self.decoder[i][j] * error
                              for i, error in enumerate(output_error))
            for j, h in enumerate(hidden)
        ]
        for weights, index, error in zip(self.decoder, range(self.input_size), output_error):
            for j, activation in enumerate(hidden):
                weights[j] -= self.learning_rate * error * activation
            self.decoder_bias[index] -= self.learning_rate * error
        for weights, index, error in zip(self.encoder, range(self.hidden_size), hidden_error):
            for j, value in enumerate(values):
                weights[j] -= self.learning_rate * error * value
            self.encoder_bias[index] -= self.learning_rate * error
        self.observations += 1
        return self._loss(values, output)
