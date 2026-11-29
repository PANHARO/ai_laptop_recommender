"""Reproduce the benchmark and optionally write an aggregate training history."""

import argparse
import json
from pathlib import Path

from public_benchmark.evaluation import evaluate
from scripts.record_public_training_history import training_history


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="Local copy of the pinned CSV")
    parser.add_argument("--history", type=Path, help="Write a text history for this run")
    args = parser.parse_args()
    report = evaluate(args.input)
    print(json.dumps(report, indent=2))
    if args.history:
        args.history.write_text(training_history(report, args.input), encoding="utf-8")


if __name__ == "__main__":
    main()
