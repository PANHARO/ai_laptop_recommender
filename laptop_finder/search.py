"""Eligibility, local matching, and optional public-study tie-breaking."""

from dataclasses import dataclass

from laptop_pilot.ranking import content_score, eligibility, rank

from .public_transfer import break_content_ties


@dataclass(frozen=True)
class SearchResults:
    ranked: list
    excluded: list
    supported: int = 0
    moved: int = 0


def laptop_matches(cards, profile, public_model=None):
    eligible, excluded = [], []
    for card in cards.values():
        reasons = eligibility(profile, card)
        if reasons:
            excluded.append((card, reasons))
        else:
            eligible.append(card)
    scores = [content_score(profile, card) for card in eligible]
    rows = [{"card": card, "configuration_id": card["configuration_id"]} for card in eligible]
    baseline = rank(rows, scores)
    if public_model is None:
        return SearchResults([eligible[i] for i in baseline], excluded)
    order, supported = break_content_ties(baseline, scores, eligible, public_model)
    moved = sum(before != after for before, after in zip(baseline, order))
    return SearchResults([eligible[i] for i in order], excluded, supported, moved)
