from __future__ import annotations

import argparse
import json
from pathlib import Path

from .estimator import MVPEstimator


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="MVP award estimator from CSV stats")
    parser.add_argument("csv", nargs="+", help="One or more CSV files with player/team stats")
    parser.add_argument("--top", type=int, default=10, help="How many ranked results to return")
    parser.add_argument("--json", action="store_true", help="Output JSON instead of a text table")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    estimator = MVPEstimator()
    results = estimator.estimate_from_csvs([Path(p) for p in args.csv], top_n=args.top)

    if args.json:
        print(json.dumps([
            {"rank": i + 1, "player": r.player_id, "mvp_score": r.score, "breakdown": r.breakdown}
            for i, r in enumerate(results)
        ], indent=2))
        return

    print("\nMVP Estimator Ranking\n" + "-" * 60)
    for i, result in enumerate(results, start=1):
        print(f"{i:>2}. {result.player_id:<35} score={result.score:>6.2f}")


if __name__ == "__main__":
    main()
