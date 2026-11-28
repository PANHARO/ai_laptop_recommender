"""Render the saved public study results and transfer model provenance."""

import json
from pathlib import Path

import streamlit as st

from .public_transfer import load_public_model

BENCHMARK = Path(__file__).resolve().parents[1] / "reports/public_choice_benchmark.json"

METHOD_LABELS = {
    "cheaper_laptop": "Choose the cheaper laptop",
    "logistic_regression": "Logistic regression",
    "random_forest": "Random Forest",
    "small_mlp": "Small neural network",
    "logistic_with_contract_terms": "Logistic regression with contract terms",
}


def show_study():
    st.subheader("Public laptop choice benchmark")
    st.write("We use the public Item Response Warehouse dataset to train and evaluate choice "
             "models offline. Each task records which of two hypothetical laptops a U.S. "
             "adult chose. The app reads the saved benchmark results from that experiment.")
    st.write("Live recommendations use the verified Cambodian retailer catalogue. Your budget "
             "and required hardware determine eligibility. Your weighted preferences determine "
             "the ranking. The default breaks ties by lower price.")
    try:
        report = json.loads(BENCHMARK.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st.warning("The public benchmark report is unavailable.")
        return

    st.write("The main benchmark uses price, brand, processor, RAM, and storage. We keep each "
             "respondent’s choices together when splitting data for evaluation. Pairwise accuracy "
             "measures how often a method picked the observed choice.")
    left, middle, right = st.columns(3)
    left.metric("Public choices", f"{report['pairs']:,}")
    middle.metric("Respondents", f"{report['respondents']:,}")
    right.metric("Evaluation folds", report["outer_folds"])
    rows = ["| Method | Pairwise accuracy |", "| :--- | ---: |"]
    rows.extend(f"| {label} | {report['metrics'][key]['pairwise_accuracy']:.2%} |"
                for key, label in METHOD_LABELS.items())
    st.markdown("\n".join(rows))
    gain = report["paired_accuracy_differences"]["logistic_regression_minus_cheaper_laptop"]["accuracy_difference"]
    st.write(f"Logistic regression improved on the cheaper-laptop baseline by **{100 * gain:.2f} percentage points**.")
    st.caption("These scores measure prediction of U.S. choices. Suitability for Cambodian students requires local evaluation.")
    st.subheader("Experimental tie-breaker in Find a laptop")
    st.write("The optional mode uses a second logistic model trained on RAM, storage and processor vendor. "
             "It can reorder offers with the same preference score when all three study categories are "
             "available. Other offers keep their position. Budget and required hardware still determine eligibility.")
    model = load_public_model()
    if model is not None:
        st.caption(f"Three-attribute model · {model.pairwise_accuracy:.2%} pairwise accuracy on held-out U.S. "
                   "respondents. Local recommendation quality remains to be evaluated.")
    st.link_button("Open public dataset", report["source"])
