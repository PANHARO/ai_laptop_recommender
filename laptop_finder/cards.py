"""Render verified retailer offers and their recorded specifications."""

from collections import Counter
from html import escape
import json
from pathlib import Path
from urllib.parse import urlsplit

import streamlit as st

from laptop_pilot.ranking import matches, number

PREVIEW_IMAGES = Path(__file__).resolve().parents[1] / "data/laptop_preview_images.json"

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
