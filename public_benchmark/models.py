"""Fit public-choice classifiers and predict with pair-order symmetry."""

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier


SEED = 42
MODEL_SETTINGS = {
    "logistic_regression": ({"C": 0.1}, {"C": 1.0}, {"C": 10.0}),
    "random_forest": ({"max_depth": 4}, {"max_depth": 8}),
    "small_mlp": ({"alpha": 0.01}, {"alpha": 0.1}),
    "logistic_with_contract_terms": ({"C": 0.1}, {"C": 1.0}, {"C": 10.0}),
}


def fit_model(model_name, settings, train_x, train_y):
    if model_name.startswith("logistic"):
        model = LogisticRegression(fit_intercept=False, **settings)
        return model.fit(train_x, train_y)

    if model_name == "random_forest":
        model = RandomForestClassifier(n_estimators=100, min_samples_leaf=8, n_jobs=2, random_state=SEED, **settings)
    else:
        model = MLPClassifier(hidden_layer_sizes=(32, 16), max_iter=150, batch_size=128,
                              tol=0.001, n_iter_no_change=12, random_state=SEED, **settings)
    return model.fit(np.concatenate((train_x, -train_x)), np.concatenate((train_y, 1 - train_y)))


def choice_probabilities(model, test_x):
    """Return P(first laptop chosen) for each pair."""
    forward = model.predict_proba(test_x)[:, 1]
    if isinstance(model, LogisticRegression):
        return forward
    reverse = model.predict_proba(-test_x)[:, 1]
    return (forward + 1 - reverse) / 2


def predict(model_name, settings, train_x, train_y, test_x):
    model = fit_model(model_name, settings, train_x, train_y)
    return choice_probabilities(model, test_x)
