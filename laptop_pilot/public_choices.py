"""Evaluate laptop choices in the public IRW conjoint experiment."""

import csv
from dataclasses import dataclass
import hashlib
import io
from pathlib import Path
import re
from urllib.request import urlopen

import numpy as np
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from sklearn.model_selection import GroupKFold
from sklearn.neural_network import MLPClassifier
from threadpoolctl import threadpool_limits

from laptop_finder.public_transfer import FIELDS as TRANSFER_FIELDS, LEVELS as TRANSFER_LEVELS


DATASET = "kantorowicz_2026_rights_computers"
SOURCE = f"https://itemresponsewarehouse.org/tables/{DATASET}/"
CSV_URL = f"https://redivis.com/api/v1/tables/datapages.irw_conjoint%3Av5_0.{DATASET}/rows?format=csv"
CSV_SHA256 = "bf61327ac1901f42bb25186321f5b33669697f7c496c6e360e198f6f94e86d5d"
CSV_SIZE = 3_190_311
PRODUCT_FIELDS = ("attr_price", "attr_brand", "attr_processor", "attr_ram", "attr_storage_capacity")
CONTRACT_FIELDS = ("attr_warranty", "attr_conflict_resolution", "attr_liability", "attr_privacy")
ALL_FIELDS = PRODUCT_FIELDS + CONTRACT_FIELDS
SEED = 42
OUTER_FOLDS = 5
INNER_FOLDS = 3
BOOTSTRAP_RESAMPLES = 2000
MODEL_SETTINGS = {
    "logistic_regression": ({"C": 0.1}, {"C": 1.0}, {"C": 10.0}),
    "random_forest": ({"max_depth": 4}, {"max_depth": 8}),
    "small_mlp": ({"alpha": 0.01}, {"alpha": 0.1}),
    "logistic_with_contract_terms": ({"C": 0.1}, {"C": 1.0}, {"C": 10.0}),
}


@dataclass(frozen=True)
class ChoicePair:
    respondent: str
    left: dict[str, str]
    right: dict[str, str]


def read_source(path: Path | None):
    if path is None:
        try:
            with urlopen(CSV_URL, timeout=30) as response:
                content = response.read(CSV_SIZE + 1)
        except OSError as exc:
            raise ValueError(f"Could not retrieve the IRW CSV. Use --input with the original CSV. {exc}") from exc
    else:
        with path.open("rb") as stream:
            content = stream.read(CSV_SIZE + 1)
    if hashlib.sha256(content).hexdigest() != CSV_SHA256:
        raise ValueError("CSV bytes differ from the pinned IRW v5.0 export. Supply the original download without resaving it.")
    return content


def parse_pairs(content: bytes):
    reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig"), newline=""))
    required = {"id", "task", "profile", "choice", *ALL_FIELDS}
    if not reader.fieldnames or len(reader.fieldnames) != len(required) or set(reader.fieldnames) != required:
        raise ValueError("Unexpected laptop-choice CSV columns")

    tasks = {}
    for line, raw in enumerate(reader, start=2):
        if None in raw or any(value is None or not value.strip() for value in raw.values()):
            raise ValueError(f"Missing or malformed laptop-choice fields on CSV line {line}")
        row = {key: value.strip() for key, value in raw.items()}
        if row["profile"] not in {"1", "2"} or row["choice"] not in {"0", "1"}:
            raise ValueError(f"Invalid alternative or choice on CSV line {line}")
        if not re.fullmatch(r"\$[1-9][0-9]*", row["attr_price"]):
            raise ValueError(f"Invalid USD price on CSV line {line}")
        alternatives = tasks.setdefault((row["id"], row["task"]), {})
        if row["profile"] in alternatives:
            raise ValueError(f"Duplicate alternative on CSV line {line}")
        alternatives[row["profile"]] = row

    pairs = []
    for (respondent, _), alternatives in sorted(tasks.items()):
        if len(alternatives) != 2 or {row["choice"] for row in alternatives.values()} != {"0", "1"}:
            raise ValueError("Every task must contain two alternatives with exactly one chosen")
        pairs.append(ChoicePair(respondent, alternatives["1"], alternatives["2"]))
    if not pairs:
        raise ValueError("The CSV contains no laptop-choice pairs")
    return pairs


def differences(pair, fields):
    values = {}
    for field in fields:
        left, right = pair.left[field], pair.right[field]
        if left != right:
            values[f"{field}={left}"] = 1.0
            values[f"{field}={right}"] = -1.0
    return values


def choice_credit(labels, probabilities):
    ties = np.isclose(probabilities, 0.5, rtol=0, atol=1e-12)
    return np.where(ties, 0.5, (probabilities > 0.5) == labels)


def predict(model_name, settings, train_x, train_y, test_x):
    if model_name.startswith("logistic"):
        model = LogisticRegression(fit_intercept=False, **settings)
        return model.fit(train_x, train_y).predict_proba(test_x)[:, 1]

    if model_name == "random_forest":
        model = RandomForestClassifier(n_estimators=100, min_samples_leaf=8, n_jobs=2, random_state=SEED, **settings)
    else:
        model = MLPClassifier(hidden_layer_sizes=(32, 16), max_iter=150, batch_size=128,
                              tol=0.001, n_iter_no_change=12, random_state=SEED, **settings)
    model.fit(np.concatenate((train_x, -train_x)), np.concatenate((train_y, 1 - train_y)))
    return (model.predict_proba(test_x)[:, 1] + 1 - model.predict_proba(-test_x)[:, 1]) / 2


def encoded_fold(rows, labels, train, test):
    encoder = DictVectorizer(sparse=False)
    train_x = encoder.fit_transform(rows[i] for i in train)
    test_x = encoder.transform(rows[i] for i in test)
    return train_x, labels[train], test_x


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


def fit_public_tiebreaker(path: Path | None = None):
    """Evaluate the reduced model by respondent, then export its full-data fit."""
    pairs = parse_pairs(read_source(path))
    features = [differences(pair, TRANSFER_FIELDS) for pair in pairs]
    labels = np.array([int(pair.left["choice"]) for pair in pairs])
    groups = np.array([pair.respondent for pair in pairs])
    settings = {"C": 1.0}
    credits = np.empty(len(pairs))
    with threadpool_limits(limits=1):
        for train, test in grouped_splits(labels, groups, OUTER_FOLDS):
            predictions = predict("logistic_regression", settings, *encoded_fold(features, labels, train, test))
            credits[test] = choice_credit(labels[test], predictions)
        encoder = DictVectorizer(sparse=False)
        model = LogisticRegression(fit_intercept=False, **settings).fit(encoder.fit_transform(features), labels)
    coefficients = dict(zip(encoder.feature_names_, model.coef_[0].tolist()))
    weights = {
        field: {level: coefficients[f"{field}={level}"] for level in levels}
        for field, levels in zip(TRANSFER_FIELDS, TRANSFER_LEVELS)
    }
    return {
        "schema_version": 1,
        "dataset": DATASET,
        "source": SOURCE,
        "csv_sha256": CSV_SHA256,
        "license": "CC0 1.0",
        "pairs": len(pairs),
        "respondents": len(set(groups)),
        "seed": SEED,
        "outer_folds": OUTER_FOLDS,
        "pairwise_accuracy": float(credits.mean()),
        "method": "Pairwise logistic regression",
        "settings": {"fit_intercept": False, **settings},
        "software": {"numpy": np.__version__, "scikit_learn": sklearn.__version__},
        "weights": weights,
    }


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
