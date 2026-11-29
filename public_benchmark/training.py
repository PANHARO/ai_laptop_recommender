"""Train the reduced logistic model exported for the Streamlit app."""

from pathlib import Path

import numpy as np
import sklearn
from threadpoolctl import threadpool_limits

from laptop_finder.public_transfer import FIELDS as TRANSFER_FIELDS, LEVELS as TRANSFER_LEVELS

from .evaluation import OUTER_FOLDS, choice_credit, grouped_splits
from .features import differences, encoded_fold, fit_encoder
from .models import SEED, fit_model, predict
from .preprocessing import CSV_SHA256, DATASET, SOURCE, parse_pairs, read_source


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
        encoder, train_x = fit_encoder(features)
        model = fit_model("logistic_regression", settings, train_x, labels)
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
