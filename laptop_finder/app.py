"""Streamlit search layout, form, and session state."""

from contextlib import nullcontext
from pathlib import Path

import streamlit as st

from laptop_pilot.catalogue import load_catalogue
from laptop_pilot.ranking import PREFERENCES, profile_errors

from .cards import dollars, load_preview_images, show_laptop, show_no_matches, specification
from .public_transfer import load_public_model
from .search import laptop_matches
from .study import show_study

CATALOGUE = Path(__file__).resolve().parents[1] / "data/pilot_catalogue.json"
THEME = Path(__file__).with_name("theme.css")

DEFAULT_PROFILE = {
    "budget_usd": 700,
    "min_ram_gb": 16,
    "min_storage_gb": 512,
    **{f"importance_{preference}": 0 for preference in PREFERENCES},
}
GPU_OPTIONS = {"": "Any", "integrated": "Integrated", "dedicated": "Dedicated"}
TIEBREAKER_LABEL = "Use the public study as a tie-breaker"


def search_form():
    with st.form("laptop_search", border=False):
        budget_input, ram_input, storage_input = st.columns(3)
        budget = budget_input.number_input("Maximum budget (USD)", min_value=1.0, value=700.0, step=25.0)
        ram = ram_input.selectbox("Minimum RAM", [None, 4, 8, 16, 24, 32, 64, 128], index=3,
                                  format_func=lambda value: specification(value, " GB") if value else "Any")
        storage = storage_input.selectbox("Minimum storage", [None, 128, 256, 512, 1000, 2000, 4000], index=3,
                                          format_func=lambda value: specification(value, " GB") if value else "Any")
        with st.expander("Weight and graphics requirements"):
            weight_input, gpu_input = st.columns(2)
            weight = weight_input.number_input("Maximum weight (kg)", min_value=0.1, value=None,
                                               step=0.1, placeholder="Any weight")
            gpu = gpu_input.selectbox("Required graphics", GPU_OPTIONS.keys(), format_func=GPU_OPTIONS.get)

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
                target, importance = st.columns(2)
                preferences[PREFERENCES[key]] = target.number_input(label, min_value=minimum,
                                                                   value=None, step=step, placeholder="Optional")
                name = "RAM" if key == "ram" else key.capitalize()
                preferences[f"importance_{key}"] = importance.slider(f"{name} importance", 0, 5, 0)
            target, importance = st.columns(2)
            preferences["preferred_gpu_type"] = target.selectbox("Preferred graphics", GPU_OPTIONS.keys(),
                                                                 format_func=GPU_OPTIONS.get)
            preferences["importance_gpu"] = importance.slider("Graphics importance", 0, 5, 0)

        use_public_study = st.checkbox(
            TIEBREAKER_LABEL,
            help="Experimental. Reorders supported offers with the same preference score using "
                 "RAM, storage and processor choices from a U.S. study.",
        )
        submitted = st.form_submit_button("Find matches", type="primary", width="stretch")
    if submitted:
        profile = dict(budget_usd=budget, min_ram_gb=ram, min_storage_gb=storage,
                       max_weight_kg=weight, required_gpu_type=gpu,
                       use_public_study=use_public_study, **preferences)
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
            st.session_state["search_revision"] += 1
            return True
    return False


def show_results(cards, profile, submitted):
    st.subheader("Recommended laptops")
    if profile is None:
        return
    use_public_study = profile.get("use_public_study", False)
    public_model = load_public_model() if use_public_study else None
    loading = st.spinner("Searching verified laptop offers…") if submitted else nullcontext()
    with loading:
        results = laptop_matches(cards, profile, public_model)
    if use_public_study and public_model is None:
        st.warning("The public-study model is unavailable. Results use local ranking.")
    if not results.ranked:
        show_no_matches(results.excluded, profile)
        return

    shown = results.ranked[:5]
    photos = load_preview_images()
    st.caption(f"Showing {len(shown)} of {len(results.ranked)} eligible laptops · Budget {dollars(profile['budget_usd'])}")
    if public_model is not None:
        st.caption(f"Public-study tie-breaker · {results.supported} of {len(results.ranked)} eligible offers "
                   f"have supported specs · {results.moved} changed position. "
                   "This model reflects U.S. laptop choices.")
    with st.container(key=f"search_results_{st.session_state.search_revision}"):
        for position, card in enumerate(shown, start=1):
            show_laptop(card, profile, position, photos.get(card["configuration_id"], {}))


def main():
    st.set_page_config(page_title="Cambodia Laptop Finder", layout="wide")
    st.html(THEME)
    with st.container(key="intro"):
        heading, appearance = st.columns([4, 1], vertical_alignment="top")
        with heading:
            st.title("Cambodia Laptop Finder")
            st.write("Find a laptop that fits your budget and the way you study.")
        with appearance:
            dark_mode = st.toggle("Dark mode", key="finder_dark_mode")
    if dark_mode:
        st.html('<span id="finder-dark-mode" hidden></span>')
    search, study = st.tabs(["Find a laptop", "Study results"])
    with search:
        try:
            _, cards = load_catalogue(CATALOGUE)
        except (OSError, ValueError, KeyError):
            st.error("The verified laptop catalog could not be loaded.")
        else:
            st.caption(f"{len(cards)} verified configurations · Dated Cambodian retailer offers. Confirm price and stock with the retailer.")
            with st.container(border=True, key="search_panel"):
                st.subheader("Your requirements")
                st.session_state.setdefault("recommendation_profile", DEFAULT_PROFILE)
                st.session_state.setdefault("search_revision", 0)
                submitted = search_form()
            with st.container(key="recommendations"):
                show_results(cards, st.session_state["recommendation_profile"], submitted)
    with study:
        show_study()
