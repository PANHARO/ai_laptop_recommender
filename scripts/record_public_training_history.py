"""Replay selected outer-fold fits and record aggregate metrics and MLP loss curves."""

import argparse
import json
from pathlib import Path

import numpy as np
import sklearn
from sklearn.metrics import log_loss
from sklearn.neural_network import MLPClassifier
from threadpoolctl import threadpool_limits

from laptop_pilot import public_choices as benchmark
from laptop_finder.public_transfer import FIELDS as TRANSFER_FIELDS

ROOT = Path(__file__).resolve().parents[1]
MODEL_LABELS = {
    "logistic_regression": "Logistic",
    "random_forest": "Random Forest",
    "small_mlp": "Small MLP",
    "logistic_with_contract_terms": "Logistic + terms",
    "public_tiebreaker": "App tie-breaker",
}


def mlp_predictions(settings, train_x, train_y, sample_x):
    # Match the benchmark's fixed architecture and two-orientation evaluation.
    model = MLPClassifier(hidden_layer_sizes=(32, 16), max_iter=150, batch_size=128,
                          tol=0.001, n_iter_no_change=12, random_state=benchmark.SEED,
                          **settings)
    model.fit(np.concatenate((train_x, -train_x)), np.concatenate((train_y, 1 - train_y)))
    forward = model.predict_proba(sample_x)[:, 1]
    reverse = model.predict_proba(-sample_x)[:, 1]
    return (forward + 1 - reverse) / 2, model.loss_curve_


def training_history(report, path):
    pairs = benchmark.parse_pairs(benchmark.read_source(path))
    labels = np.array([int(pair.left["choice"]) for pair in pairs])
    groups = np.array([pair.respondent for pair in pairs])
    features = {
        "product": [benchmark.differences(pair, benchmark.PRODUCT_FIELDS) for pair in pairs],
        "contract": [benchmark.differences(pair, benchmark.ALL_FIELDS) for pair in pairs],
        "transfer": [benchmark.differences(pair, TRANSFER_FIELDS) for pair in pairs],
    }
    oof = {name: np.full(len(pairs), np.nan) for name in MODEL_LABELS}
    rows, curves = [], []
    with threadpool_limits(limits=1):
        for fold, (train, test) in enumerate(benchmark.grouped_splits(labels, groups, benchmark.OUTER_FOLDS), start=1):
            saved = report["folds"][fold - 1]
            assert saved["test_pairs"] == len(test) and saved["test_respondents"] == len(set(groups[test]))
            sample = np.concatenate((train, test))
            designs = {key: benchmark.encoded_fold(values, labels, train, sample) for key, values in features.items()}
            rows.append(f"\nFold {fold}: {len(train):,} train pairs, {len(test):,} test pairs, "
                        f"{saved['test_respondents']} held-out respondents")
            for name, label in MODEL_LABELS.items():
                selected = saved["selected"].get(name)
                settings = selected["settings"] if selected else {"C": 1.0}
                validation = f"{selected['inner_accuracy']:.4f}" if selected else "fixed"
                design = ("contract" if name == "logistic_with_contract_terms" else
                          "transfer" if name == "public_tiebreaker" else "product")
                if name == "small_mlp":
                    predictions, loss = mlp_predictions(settings, *designs[design])
                    curves.append((fold, settings["alpha"], loss))
                else:
                    estimator = "logistic_regression" if name == "public_tiebreaker" else name
                    predictions = benchmark.predict(estimator, settings, *designs[design])
                train_prediction, test_prediction = np.split(predictions, [len(train)])
                oof[name][test] = test_prediction
                train_acc = benchmark.choice_credit(labels[train], train_prediction).mean()
                test_acc = benchmark.choice_credit(labels[test], test_prediction).mean()
                train_loss = log_loss(labels[train], train_prediction, labels=[0, 1])
                test_loss = log_loss(labels[test], test_prediction, labels=[0, 1])
                setting = ", ".join(f"{key}={value:g}" for key, value in settings.items())
                rows.append(f"{label:18} {setting:12} {train_acc:9.4f} {train_loss:10.4f} "
                            f"{validation:>10} {test_acc:9.4f} {test_loss:9.4f}")
    expected = {name: result["pairwise_accuracy"] for name, result in report["metrics"].items()}
    transfer = json.loads((ROOT / "data/public_choice_tiebreaker.json").read_text(encoding="utf-8"))
    expected["public_tiebreaker"] = transfer["pairwise_accuracy"]
    pooled = [f"Cheaper laptop      {expected['cheaper_laptop']:.4%} (rule without training)"]
    for name, results in oof.items():
        assert np.isfinite(results).all()
        accuracy = float(benchmark.choice_credit(labels, results).mean())
        assert np.isclose(accuracy, expected[name], atol=1e-12, rtol=0), (name, accuracy, expected[name])
        loss = log_loss(labels, results, labels=[0, 1])
        pooled.append(f"{MODEL_LABELS[name]:18} {accuracy:.4%}  log loss {loss:.6f}")
    trace_rows = []
    for fold, alpha, trace in curves:
        trace_rows.append(f"\nFold {fold}, alpha={alpha:g}, {len(trace)} iterations")
        trace_rows.append("iteration,training_objective")
        trace_rows.extend(f"{i},{loss:.9f}" for i, loss in enumerate(trace, start=1))
    return "\n".join([
        "ITM 360 CAMBODIA LAPTOP FINDER", "PUBLIC MODEL TRAINING HISTORY", "",
        f"Source: {benchmark.SOURCE}", f"CSV SHA-256: {benchmark.CSV_SHA256}",
        f"Rows used: {len(pairs):,} pairs from {len(set(groups)):,} respondents",
        f"Runtime: NumPy {np.__version__}, scikit-learn {sklearn.__version__}, seed {benchmark.SEED}",
        "Five respondent-grouped outer folds. Three inner folds selected benchmark settings.",
        "This history replays the selected outer-fold fits and checks their pooled accuracy.",
        "Accuracy gives ties half credit. Log loss is calculated on original pair orientations.",
        "Inner acc is the measured validation accuracy used to choose each benchmark setting.",
        "The app tie-breaker fixes C=1 and is refit on all pairs for use in Streamlit.", "",
        "Model              Setting      Train acc Train loss  Inner acc  Test acc Test loss",
        *rows, "", "POOLED OUT-OF-FOLD RESULTS", *pooled, "",
        "MLP PER-ITERATION TRAINING OBJECTIVE",
        "The MLP monitors its training objective. Validation accuracy is recorded by inner fold selection above.",
        *trace_rows, "",
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="Local copy of the pinned CSV")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = json.loads((ROOT / "reports/public_choice_benchmark.json").read_text(encoding="utf-8"))
    args.output.write_text(training_history(report, args.input), encoding="utf-8")


if __name__ == "__main__":
    main()
