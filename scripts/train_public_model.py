"""Fit and export the optional public-study model from the pinned release."""

import argparse
import json
from pathlib import Path

from laptop_pilot.public_choices import fit_public_tiebreaker


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="Local copy of the pinned CSV")
    parser.add_argument("--output", type=Path, default=Path("data/public_choice_tiebreaker.json"))
    args = parser.parse_args()
    artifact = fit_public_tiebreaker(args.input)
    args.output.write_text(json.dumps(artifact, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(args.output)


if __name__ == "__main__":
    main()
