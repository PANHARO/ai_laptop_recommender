"""Student-facing Streamlit app for the verified Cambodian laptop snapshot."""

from collections import Counter
from contextlib import nullcontext
from html import escape
import json
from pathlib import Path
from urllib.parse import urlsplit

import streamlit as st

from laptop_pilot.catalogue import load_catalogue
from laptop_pilot.ranking import PREFERENCES, content_score, eligibility, matches, number, profile_errors, rank

ROOT = Path(__file__).resolve().parent
CATALOG = ROOT / "data/pilot_catalogue.json"
BENCHMARK = ROOT / "reports/public_choice_benchmark.json"
PREVIEW_IMAGES = ROOT / "data/laptop_preview_images.json"
THEME = ROOT / "recommender_theme.css"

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


def load_preview_images():
    try:
        previews = json.loads(PREVIEW_IMAGES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return previews if isinstance(previews, dict) else {}


def show_preview(photo, model, offer_id):
    url = photo.get("url") if isinstance(photo, dict) and photo.get("offer_id") == offer_id else None
    if isinstance(url, str) and url.startswith("https://") and urlsplit(url).hostname:
        st.html(
            f'<div class="laptop-photo"><img src="{escape(url, quote=True)}" '
            f'alt="{escape(model, quote=True)} retailer photo" loading="lazy" decoding="async" '
            'referrerpolicy="no-referrer"></div>'
        )
    else:
        st.html('<div class="laptop-photo">Photo unavailable</div>')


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
            st.session_state["search_revision"] += 1
            return True
    return False


def show_no_matches(excluded, profile):
    st.info("No laptops meet this budget and all of your required specs.")
    prices = [number(card["offer"]["price_usd"]) for card, reasons in excluded if reasons == ["over_budget"]]
    if prices:
        lowest = min(prices)
        st.write(rf"The lowest recorded offer meeting your hardware requirements is **\{dollars(lowest)}**, "
                 rf"**\{dollars(lowest - profile['budget_usd'])}** over your budget.")
    counts = Counter(reason for _, reasons in excluded if "over_budget" not in reasons for reason in reasons)
    if counts:
        bottlenecks = [f"{REQUIREMENT_LABELS[reason]} ({count})" for reason, count in counts.most_common(2)]
        st.caption("Most common requirements missed by offers within budget: " + ", ".join(bottlenecks) + ".")
    elif not prices:
        st.caption("Try a higher budget or change a hardware requirement to see alternatives.")


def show_specs(hardware):
    graphics = " · ".join(filter(None, (
        hardware["gpu_model"], hardware["gpu_type"].capitalize(),
        f'{hardware["gpu_vram_gb"]} GB VRAM' if hardware["gpu_vram_gb"] else "",
    )))
    display = " · ".join(filter(None, (
        f'{hardware["screen_inches"]}-inch' if hardware["screen_inches"] else "",
        hardware["display_resolution"].replace("x", " × "),
        f'{hardware["refresh_hz"]} Hz' if hardware["refresh_hz"] else "",
    )))
    memory = f'{hardware["ram_gb"]} GB {hardware["ram_type"]}'.strip() if hardware["ram_gb"] else ""
    storage = (f'{hardware["storage_gb"]} GB {hardware["storage_type"].upper()}'.strip()
               if hardware["storage_gb"] else "")
    specs = (
        ("Processor", hardware["cpu_model"]),
        ("Graphics", graphics),
        ("Memory", memory),
        ("Storage", storage),
        ("Display", display),
        ("Weight", specification(hardware["weight_kg"], " kg")),
    )
    items = "".join(f"<div><dt>{label}</dt><dd>{escape(specification(value))}</dd></div>"
                    for label, value in specs)
    st.html(f'<dl class="laptop-specs" aria-label="Laptop specifications">{items}</dl>')


def show_laptop(card, profile, position, photo):
    hardware, offer = card["hardware"], card["offer"]
    price = number(offer["price_usd"])
    amount_left = profile["budget_usd"] - price
    stock = offer["availability_text"] or "Availability unlisted"
    delivered_os = (offer.get("delivered_os") or "").strip() or "Not stated"
    with st.container(border=True, key=f"laptop_{card['configuration_id']}"):
        preview, details = st.columns([1, 3], gap="medium", vertical_alignment="center")
        with preview:
            show_preview(photo, hardware["model"], offer["offer_id"])
        with details:
            st.markdown(f"### {position}. {hardware['model']}")
            with st.container(key=f"offer_price_{card['configuration_id']}"):
                st.markdown(f"**{dollars(price)}** · {offer['retailer']}")
            show_specs(hardware)
            st.caption(f"Listed operating system · {delivered_os}")
        st.caption(f"Price observed {offer['observed_date']} · {stock}")
        st.caption("Meets your required specs. "
                   + (f"{dollars(amount_left)} under budget." if amount_left else "Exactly at your budget limit."))
        preference_matches = matches(profile, card)
        strong_matches = [label for preference, label in PREFERENCE_LABELS.items()
                          if profile[f"importance_{preference}"] and preference_matches[preference] == 1]
        if strong_matches:
            st.caption("Also matches your " + ", ".join(strong_matches) + ".")
        with st.expander("Listing details and source"):
            st.markdown(f"**Manufacturer SKU** · {specification(hardware['manufacturer_sku'])}")
            if hardware["display_text"]:
                st.markdown(f"**Display notes** · {hardware['display_text']}")
            st.link_button("View recorded retailer listing", offer["source_url"])


def show_study():
    st.subheader("Public laptop choice benchmark")
    st.write("We use the public Item Response Warehouse dataset to train and evaluate choice "
             "models offline. Each task records which of two hypothetical laptops a U.S. "
             "adult chose. The app reads the saved benchmark results from that experiment.")
    st.write("Live recommendations use the verified Cambodian retailer catalogue. Your budget "
             "and required hardware determine eligibility. Your weighted preferences determine "
             "the ranking, with cheaper offers first when scores tie.")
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
    st.link_button("Open public dataset", report["source"])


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
            _, cards = load_catalogue(CATALOG)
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
                st.subheader("Recommended laptops")
                st.caption("Matches use your requirements and the Cambodian catalogue. See Study results for the public dataset benchmark.")
                profile = st.session_state.get("recommendation_profile")
                if profile is not None:
                    loading = st.spinner("Searching verified laptop offers…") if submitted else nullcontext()
                    with loading:
                        ranked, excluded = laptop_matches(cards, profile)
                    if ranked:
                        shown = ranked[:5]
                        photos = load_preview_images()
                        st.caption(f"Showing {len(shown)} of {len(ranked)} eligible laptops · Budget {dollars(profile['budget_usd'])}")
                        with st.container(key=f"search_results_{st.session_state.search_revision}"):
                            for position, card in enumerate(shown, start=1):
                                show_laptop(card, profile, position, photos.get(card["configuration_id"], {}))
                    else:
                        show_no_matches(excluded, profile)
    with study:
        show_study()


if __name__ == "__main__":
    main()
