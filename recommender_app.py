"""Student-facing Streamlit app for the verified Cambodian laptop snapshot."""

from collections import Counter
import json
from pathlib import Path

import streamlit as st

from laptop_pilot.catalogue import load_catalogue
from laptop_pilot.ranking import PREFERENCES, content_score, eligibility, matches, number, profile_errors, rank

ROOT = Path(__file__).resolve().parent
CATALOG = ROOT / "data/pilot_catalogue.json"
BENCHMARK = ROOT / "reports/public_choice_benchmark.json"

DEFAULT_PROFILE = {
    "budget_usd": 700,
    "min_ram_gb": 16,
    "min_storage_gb": 512,
    **{f"importance_{preference}": 0 for preference in PREFERENCES},
}
GPU_OPTIONS = {"": "Any", "integrated": "Integrated", "dedicated": "Dedicated"}
REQUIREMENT_LABELS = {
    "fails_min_ram_gb": "minimum RAM",
    "fails_min_storage_gb": "minimum storage",
    "fails_max_weight_kg": "maximum weight",
    "fails_required_gpu_type": "required graphics type",
}
PREFERENCE_LABELS = {
    "ram": "RAM target",
    "storage": "storage target",
    "weight": "portability target",
    "screen": "screen size preference",
    "gpu": "graphics preference",
}
METHOD_LABELS = {
    "cheaper_laptop": "Choose the cheaper laptop",
    "logistic_regression": "Logistic regression",
    "random_forest": "Random Forest",
    "small_mlp": "Small neural network",
    "logistic_with_contract_terms": "Logistic regression with contract terms",
}


def dollars(value):
    return f"${float(value):,.2f}".removesuffix(".00")


def specification(value, unit=""):
    return f"{value}{unit}" if value not in ("", None) else "Unlisted"


def laptop_matches(cards, profile):
    rows, excluded = [], []
    for card in cards.values():
        reasons = eligibility(profile, card)
        if reasons:
            excluded.append((card, reasons))
        else:
            rows.append(card)
    scores = [content_score(profile, card) for card in rows]
    order = rank([{"card": card, "configuration_id": card["configuration_id"]} for card in rows], scores)
    return [rows[i] for i in order], excluded


def search_form():
    with st.form("laptop_search", border=False):
        budget = st.number_input("Maximum budget (USD)", min_value=1.0, value=700.0, step=25.0)
        ram = st.selectbox("Minimum RAM", [None, 4, 8, 16, 24, 32, 64, 128], index=3,
                           format_func=lambda value: specification(value, " GB") if value else "Any")
        storage = st.selectbox("Minimum storage", [None, 128, 256, 512, 1000, 2000, 4000], index=3,
                               format_func=lambda value: specification(value, " GB") if value else "Any")
        with st.expander("Weight and graphics requirements"):
            weight = st.number_input("Maximum weight (kg)", min_value=0.1, value=None,
                                     step=0.1, placeholder="Any weight")
            gpu = st.selectbox("Required graphics", GPU_OPTIONS.keys(), format_func=GPU_OPTIONS.get)

        preferences = {}
        with st.expander("Advanced preferences"):
            st.caption("Set a target and importance for anything you’d like the ranking to favor. Importance 0 turns a preference off.")
            preferences["importance_savings"] = st.slider("Save money", 0, 5, 0)
            for key, label, minimum, step in (
                ("ram", "RAM target (GB)", 1, 1),
                ("storage", "Storage target (GB)", 1, 64),
                ("weight", "Preferred maximum weight (kg)", 0.1, 0.1),
                ("screen", "Preferred screen size (inches)", 1.0, 0.5),
            ):
                preferences[PREFERENCES[key]] = st.number_input(label, min_value=minimum,
                                                               value=None, step=step, placeholder="Optional")
                name = "RAM" if key == "ram" else key.capitalize()
                preferences[f"importance_{key}"] = st.slider(f"{name} importance", 0, 5, 0)
            preferences["preferred_gpu_type"] = st.selectbox("Preferred graphics", GPU_OPTIONS.keys(),
                                                             format_func=GPU_OPTIONS.get)
            preferences["importance_gpu"] = st.slider("Graphics importance", 0, 5, 0)

        submitted = st.form_submit_button("Find matches", type="primary", width="stretch")
    if submitted:
        profile = dict(budget_usd=budget, min_ram_gb=ram, min_storage_gb=storage,
                       max_weight_kg=weight, required_gpu_type=gpu, **preferences)
        problems = profile_errors(profile)
        if problems:
            targets = [problem.removeprefix("missing_active_target_") for problem in problems
                       if problem.startswith("missing_active_target_")]
            st.session_state["recommendation_profile"] = None
            if targets:
                st.error("Set a target or lower the importance to 0 for " + ", ".join(targets) + ".")
            else:
                st.error("Check your budget and hardware preferences.")
        else:
            st.session_state["recommendation_profile"] = profile


def show_no_matches(excluded, profile):
    st.info("No laptops meet this budget and all of your required specs.")
    prices = [number(card["offer"]["price_usd"]) for card, reasons in excluded if reasons == ["over_budget"]]
    if prices:
        st.write(f"The lowest recorded offer meeting your hardware requirements is **{dollars(min(prices))}**, "
                 f"**{dollars(min(prices) - profile['budget_usd'])}** over your budget.")
    counts = Counter(reason for _, reasons in excluded if "over_budget" not in reasons for reason in reasons)
    if counts:
        bottlenecks = [f"{REQUIREMENT_LABELS[reason]} ({count})" for reason, count in counts.most_common(2)]
        st.caption("Most common requirements missed by offers within budget: " + ", ".join(bottlenecks) + ".")
    elif not prices:
        st.caption("Try a higher budget or change a hardware requirement to see alternatives.")


def show_laptop(card, profile, position):
    hardware, offer = card["hardware"], card["offer"]
    price = number(offer["price_usd"])
    amount_left = profile["budget_usd"] - price
    stock = offer["availability_text"] or "Availability unlisted"
    delivered_os = (offer.get("delivered_os") or "").strip() or "Not stated"
    with st.container(border=True, key=f"laptop_{card['configuration_id']}"):
        st.markdown(f"### {position}. {hardware['model']}")
        st.markdown(f"**{dollars(price)}** · {offer['retailer']}")
        st.caption(f"Price observed {offer['observed_date']} · {stock}")
        st.write(f"{specification(hardware['ram_gb'], ' GB RAM')} · "
                 f"{specification(hardware['storage_gb'], ' GB storage')}")
        st.caption(f"Listed operating system · {delivered_os}")
        st.caption("Meets your required specs. "
                   + (f"{dollars(amount_left)} under budget." if amount_left else "Exactly at your budget limit."))
        preference_matches = matches(profile, card)
        strong_matches = [label for preference, label in PREFERENCE_LABELS.items()
                          if profile[f"importance_{preference}"] and preference_matches[preference] == 1]
        if strong_matches:
            st.caption("Also matches your " + ", ".join(strong_matches) + ".")
        with st.expander("Full specs and retailer"):
            for label, value in (
                ("Processor", specification(hardware["cpu_model"])),
                ("Graphics", specification(hardware["gpu_model"])),
                ("Screen", specification(hardware["screen_inches"], " inches")),
                ("Weight", specification(hardware["weight_kg"], " kg")),
            ):
                st.markdown(f"**{label}** · {value}")
            st.link_button("View recorded retailer listing", offer["source_url"])


def show_study():
    st.subheader("Public laptop choice benchmark")
    try:
        report = json.loads(BENCHMARK.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st.warning("The public benchmark report is unavailable.")
        return

    st.write("The benchmark predicts which of two hypothetical laptops a U.S. adult chose. "
             "Pairwise accuracy measures how often each method picked the observed choice.")
    left, middle, right = st.columns(3)
    left.metric("Public choices", f"{report['pairs']:,}")
    middle.metric("Respondents", f"{report['respondents']:,}")
    right.metric("Evaluation folds", report["outer_folds"])
    st.dataframe(
        [{"Method": label,
          "Pairwise accuracy": f"{report['metrics'][key]['pairwise_accuracy']:.2%}"}
         for key, label in METHOD_LABELS.items()],
        hide_index=True,
    )
    gain = report["paired_accuracy_differences"]["logistic_regression_minus_cheaper_laptop"]["accuracy_difference"]
    st.write(f"Logistic regression improved on the cheaper-laptop baseline by **{100 * gain:.2f} percentage points**.")
    st.caption("The benchmark evaluates the U.S. experiment. The Cambodian shortlist uses the shopper’s own inputs and dated retailer offers.")
    st.link_button("Open public dataset", report["source"])


def main():
    st.set_page_config(page_title="Cambodia Laptop Finder", layout="wide")
    st.markdown(
        """
        <style>
        .block-container { max-width: 1190px; padding-top: 2.6rem; }
        .st-key-intro h1 { font-size: clamp(2rem, 5vw, 3.25rem); line-height: 1.08; }
        .st-key-intro { padding-bottom: .75rem; }
        .st-key-search_panel { border-radius: 1rem; }
        [class*="st-key-laptop_"] h3 { padding-top: 0; font-size: 1.18rem; line-height: 1.3; }
        </style>
        """,
        unsafe_allow_html=True,
    )
    with st.container(key="intro"):
        st.title("Cambodia Laptop Finder")
        st.write("Find a laptop that fits your budget and the way you study.")
    search, study = st.tabs(["Find a laptop", "Study results"])
    with search:
        try:
            _, cards = load_catalogue(CATALOG)
        except (OSError, ValueError, KeyError):
            st.error("The verified laptop catalog could not be loaded.")
        else:
            st.caption(f"{len(cards)} verified configurations · Dated Cambodian retailer offers. Confirm price and stock with the retailer.")
            form, results = st.columns([0.85, 1.15], gap="large")
            with form:
                with st.container(border=True, key="search_panel"):
                    st.subheader("Your requirements")
                    st.session_state.setdefault("recommendation_profile", DEFAULT_PROFILE)
                    search_form()
            with results:
                st.subheader("Recommended laptops")
                profile = st.session_state.get("recommendation_profile")
                if profile is not None:
                    ranked, excluded = laptop_matches(cards, profile)
                    if ranked:
                        shown = ranked[:5]
                        st.caption(f"Showing {len(shown)} of {len(ranked)} eligible laptops · Budget {dollars(profile['budget_usd'])}")
                        for position, card in enumerate(shown, start=1):
                            show_laptop(card, profile, position)
                    else:
                        show_no_matches(excluded, profile)
    with study:
        show_study()


if __name__ == "__main__":
    main()
