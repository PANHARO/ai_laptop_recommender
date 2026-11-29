"""Compare the price rule and classifiers on held-out respondents."""

from pathlib import Path

import numpy as np
import sklearn
from sklearn.metrics import log_loss
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits

from .features import differences, encoded_fold
from .models import MODEL_SETTINGS, SEED, predict
from .preprocessing import ALL_FIELDS, CONTRACT_FIELDS, CSV_SHA256, DATASET, PRODUCT_FIELDS, SOURCE, parse_pairs, read_source


OUTER_FOLDS = 5
INNER_FOLDS = 3
BOOTSTRAP_RESAMPLES = 2000


def choice_credit(labels, probabilities):
    ties = np.isclose(probabilities, 0.5, rtol=0, atol=1e-12)
    return np.where(ties, 0.5, (probabilities > 0.5) == labels)


def evaluate_fold(feature_rows, labels, train, test, inner_splits, model_names):
    inner = [(encoded_fold(feature_rows, labels, fit, validate), labels[validate])
             for fit, validate in inner_splits]
    outer = encoded_fold(feature_rows, labels, train, test)
    results = {}
    for name in model_names:
        trials = []
        for settings in MODEL_SETTINGS[name]:
            credits = [choice_credit(y, predict(name, settings, *fold)) for fold, y in inner]
            trials.append((float(np.concatenate(credits).mean()), settings))
        best_accuracy, settings = max(trials, key=lambda trial: trial[0])
        results[name] = (predict(name, settings, *outer), settings, best_accuracy)
    return results


def grouped_splits(labels, groups, n_splits):
    splitter = GroupKFold(n_splits=n_splits, shuffle=True, random_state=SEED)
    return splitter.split(np.zeros(len(labels)), labels, groups)


def paired_comparisons(credits, groups):
    _, indexes, counts = np.unique(groups, return_inverse=True, return_counts=True)
    rng = np.random.default_rng(SEED)
    sampled = rng.integers(len(counts), size=(BOOTSTRAP_RESAMPLES, len(counts)), dtype=np.int32)
    denominators = counts[sampled].sum(axis=1)
    comparisons = [(name, "cheaper_laptop") for name in MODEL_SETTINGS]
    comparisons.extend((name, "logistic_regression") for name in MODEL_SETTINGS if name != "logistic_regression")
    results = {}
    for method, baseline in comparisons:
        difference = credits[method] - credits[baseline]
        grouped = np.bincount(indexes, weights=difference)
        bootstrapped = grouped[sampled].sum(axis=1) / denominators
        results[f"{method}_minus_{baseline}"] = {
            "accuracy_difference": float(difference.mean()),
            "interval_95": np.quantile(bootstrapped, [0.025, 0.975]).tolist(),
        }
    return results


def evaluate(path: Path | None = None):
    pairs = parse_pairs(read_source(path))
    groups = np.array([pair.respondent for pair in pairs])
    labels = np.array([int(pair.left["choice"]) for pair in pairs])
    left_prices = np.array([int(pair.left["attr_price"][1:]) for pair in pairs])
    right_prices = np.array([int(pair.right["attr_price"][1:]) for pair in pairs])
    equal_prices = left_prices == right_prices
    probabilities = {"cheaper_laptop": np.where(equal_prices, 0.5, left_prices < right_prices)}
    probabilities.update({name: np.full(len(labels), np.nan) for name in MODEL_SETTINGS})
    feature_sets = (
        ([differences(pair, PRODUCT_FIELDS) for pair in pairs], ("logistic_regression", "random_forest", "small_mlp")),
        ([differences(pair, ALL_FIELDS) for pair in pairs], ("logistic_with_contract_terms",)),
    )

    folds = []
    with threadpool_limits(limits=1):
        for train, test in grouped_splits(labels, groups, OUTER_FOLDS):
            inner = [(train[fit], train[validate]) for fit, validate in grouped_splits(labels[train], groups[train], INNER_FOLDS)]
            fold = {"test_respondents": len(set(groups[test])), "test_pairs": len(test), "selected": {}}
            for features, model_names in feature_sets:
                results = evaluate_fold(features, labels, train, test, inner, model_names)
                for name, (predictions, settings, accuracy) in results.items():
                    probabilities[name][test] = predictions
                    fold["selected"][name] = {"settings": settings, "inner_accuracy": accuracy}
            folds.append(fold)

    credits = {}
    metrics = {}
    for method, predictions in probabilities.items():
        if not np.isfinite(predictions).all():
            raise RuntimeError(f"Missing out-of-fold predictions for {method}")
        credit = choice_credit(labels, predictions)
        credits[method] = credit
        metrics[method] = {
            "pairwise_accuracy": float(credit.mean()),
            "unequal_price_accuracy": float(credit[~equal_prices].mean()),
            "equal_price_accuracy": float(credit[equal_prices].mean()),
            "prediction_ties": int(np.isclose(predictions, 0.5, rtol=0, atol=1e-12).sum()),
            "log_loss": None if method == "cheaper_laptop" else float(log_loss(labels, predictions, labels=[0, 1])),
        }

    return {
        "dataset": DATASET, "source": SOURCE, "version": "IRW conjoint v5.0", "csv_sha256": CSV_SHA256,
        "license": "CC0 1.0", "respondents": len(set(groups)), "pairs": len(pairs),
        "equal_price_pairs": int(equal_prices.sum()), "product_features": list(PRODUCT_FIELDS),
        "secondary_contract_features": list(CONTRACT_FIELDS), "seed": SEED,
        "outer_folds": OUTER_FOLDS, "inner_folds": INNER_FOLDS, "bootstrap_resamples": BOOTSTRAP_RESAMPLES,
        "software": {"numpy": np.__version__, "scikit_learn": sklearn.__version__},
        "folds": folds, "metrics": metrics, "paired_accuracy_differences": paired_comparisons(credits, groups),
    }
