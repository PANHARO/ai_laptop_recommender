"""Read and apply the public study's three-attribute choice model."""

from dataclasses import dataclass
from itertools import groupby
import json
from math import isfinite
from pathlib import Path

from laptop_pilot.ranking import number

MODEL_PATH = Path(__file__).resolve().parents[1] / "data/public_choice_tiebreaker.json"
FIELDS = ("attr_ram", "attr_storage_capacity", "attr_processor")
LEVELS = (
    ("4 GB", "10 GB", "16 GB"),
    ("128 GB", "256 GB", "512 GB"),
    ("AMD", "Intel", "Qualcomm snapdragon"),
)
PROCESSORS = (
    ("AMD", ("amd",)),
    ("Intel", ("intel", "raptor lake")),
    ("Qualcomm snapdragon", ("qualcomm", "snapdragon")),
)


@dataclass(frozen=True)
class PublicTieBreaker:
    weights: dict[str, dict[str, float]]
    pairwise_accuracy: float

    def score(self, hardware):
        ram, storage = (number(hardware.get(field)) for field in ("ram_gb", "storage_gb"))
        cpu = (hardware.get("cpu_model") or "").strip().lower()
        vendor = next((value for value, prefixes in PROCESSORS if cpu.startswith(prefixes)), "")
        values = (f"{ram:g} GB" if ram is not None else "",
                  f"{storage:g} GB" if storage is not None else "", vendor)
        if all(value in self.weights[field] for field, value in zip(FIELDS, values)):
            return sum(self.weights[field][value] for field, value in zip(FIELDS, values))
        return None


def load_public_model(path=MODEL_PATH):
    try:
        artifact = json.loads(path.read_text(encoding="utf-8"))
        weights, accuracy = artifact["weights"], artifact["pairwise_accuracy"]
        if artifact["schema_version"] != 1 or set(weights) != set(FIELDS):
            return None
        for field, levels in zip(FIELDS, LEVELS):
            if set(weights[field]) != set(levels) or not all(isfinite(value) for value in weights[field].values()):
                return None
        if not 0 <= accuracy <= 1:
            return None
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError):
        return None
    return PublicTieBreaker(weights, accuracy)


def break_content_ties(order, scores, cards, model):
    """Reorder supported offers in their existing slots within each tied group."""
    positions = list(order)
    supported = 0
    for _, group in groupby(enumerate(order), key=lambda entry: scores[entry[1]]):
        candidates = []
        for position, index in group:
            value = model.score(cards[index]["hardware"])
            if value is not None:
                candidates.append((position, index, value))
        supported += len(candidates)
        sorted_candidates = sorted(candidates, key=lambda candidate: -candidate[2])
        for (position, _, _), (_, index, _) in zip(candidates, sorted_candidates):
            positions[position] = index
    return positions, supported
