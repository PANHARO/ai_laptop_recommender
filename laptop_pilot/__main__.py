"""Command-line entry point for catalogue, pilot and public-study tasks."""

import argparse
import json
import sys
from pathlib import Path

from .importer import DEFAULT_CATALOGUE, ROOT


def main():
    parser = argparse.ArgumentParser(description="ITM360 pilot and public laptop-choice evaluation")
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect", help="Read ZIP README and inventory without printing participant records")
    inspect.add_argument("bundle", type=Path)
    recover = commands.add_parser("recover-catalogue", help="Validate original source export against displayed cards and canonical tables")
    recover.add_argument("source", type=Path)
    recover.add_argument("display", type=Path)
    recover.add_argument("--data", type=Path, default=ROOT / "data")
    recover.add_argument("--output", type=Path, default=DEFAULT_CATALOGUE)
    ingest = commands.add_parser("import", help="Keep raw/normalized data and validation under ignored private/")
    ingest.add_argument("bundle", type=Path)
    ingest.add_argument("--mapping", type=Path, default=ROOT / "config/pilot_import.json")
    ingest.add_argument("--catalogue", type=Path, default=DEFAULT_CATALOGUE)
    baseline = commands.add_parser("reproduce-price", help="Reproduce the budget-only ZIP result exactly")
    baseline.add_argument("bundle", type=Path)
    baseline.add_argument("--output", type=Path, default=ROOT / "private/itm360_pilot/price_baseline_reproduced.json")
    compare = commands.add_parser("compare", help="Locked primary comparison; --exploratory explicitly permits the small secondary cohort")
    compare.add_argument("dataset", type=Path)
    compare.add_argument("--exploratory", action="store_true")
    public = commands.add_parser("compare-public", help="Run the public laptop-choice benchmark")
    public.add_argument("--input", type=Path, help="Use a local copy of the original IRW v5.0 CSV instead of downloading it")
    tiebreak = commands.add_parser("fit-public-tiebreaker", help="Fit the public model used by the optional app ranking mode")
    tiebreak.add_argument("--input", type=Path, help="Use the pinned IRW v5.0 CSV from disk")
    tiebreak.add_argument("--output", type=Path, help="Write the UTF-8 coefficient JSON to this path")
    commands.add_parser("guard-index", help="Reject staged participant records and local artifacts")
    args = parser.parse_args()
    if args.command == "inspect":
        from .importer import inspect_bundle
        print(json.dumps(inspect_bundle(args.bundle), indent=2, ensure_ascii=True))
    elif args.command == "recover-catalogue":
        from .catalogue import recover
        result = recover(args.source, args.display, args.data, args.output)
        print(f"Recovered {len(result['cards'])} verified exact historical card-to-offer links")
    elif args.command == "import":
        from .importer import import_bundle
        path, report = import_bundle(args.bundle, args.mapping, args.catalogue)
        print(json.dumps(dict(dataset=str(path), status=report["status"], linked_rows=report["linked_rows"],
                              unresolved_links=len(report["unresolved_links"]), structural_errors=len(report["errors"]),
                              excluded_profiles=len({r["participant_id"] for r in report["excluded_profiles"]})), indent=2))
        return 0 if report["status"] == "ready" else 2
    elif args.command == "reproduce-price":
        from .baseline import reproduce
        print(json.dumps(reproduce(args.bundle, args.output), indent=2))
    elif args.command == "compare":
        from .evaluation import evaluate
        report = evaluate(args.dataset, minimum=2 if args.exploratory else 10)
        # Aggregate report only. Splits, histories and predictions remain private.
        print(json.dumps(report, indent=2))
        return 0 if report["status"] == "complete" else 2
    elif args.command == "compare-public":
        from public_benchmark.evaluation import evaluate
        print(json.dumps(evaluate(args.input), indent=2))
    elif args.command == "fit-public-tiebreaker":
        from public_benchmark.training import fit_public_tiebreaker
        artifact = json.dumps(fit_public_tiebreaker(args.input), indent=2)
        if args.output:
            args.output.write_text(artifact + "\n", encoding="utf-8", newline="\n")
        else:
            print(artifact)
    else:
        from .privacy import guard_index
        guard_index()
        print("Staged-file privacy check passed")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, FileNotFoundError, KeyError) as exc:
        print(f"Pilot operation stopped: {exc}", file=sys.stderr)
        sys.exit(2)
