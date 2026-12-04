"""Command line: generate, replay, scorecard, evidence."""

from __future__ import annotations

import argparse
from pathlib import Path

from .detect import alerts_until, scan
from .generate import generate
from .report import alert_timeline, evidence_summary, scorecard_text
from .scorecard import scorecard
from .store import Store


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ctrack", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    g = sub.add_parser("generate", help="Write synthetic project data as CSV files")
    g.add_argument("--out", type=Path, default=Path("data"))
    g.add_argument("--seed", type=int, default=11)
    for name, text in (("replay", "Replay the project and show alerts as they would have fired"),
                       ("scorecard", "Contractor scorecard as of a week"),
                       ("evidence", "Rebaselining evidence pack for one contractor")):  # fmt: skip
        p = sub.add_parser(name, help=text)
        p.add_argument("--data", type=Path, default=Path("data"))
        p.add_argument("--week", type=int, default=None, help="As-of week (default: last week)")
        if name == "evidence":
            p.add_argument("--contractor", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "generate":
        args.out.mkdir(parents=True, exist_ok=True)
        for name, df in generate(args.seed).items():
            df.to_csv(args.out / f"{name}.csv", index=False)
        print(f"Wrote progress.csv, change_orders.csv and claims.csv to {args.out}")
        return 0

    store = Store.from_dir(args.data)
    alerts = scan(store.progress, store.change_orders, store.claims)
    week = args.week or int(store.progress["week"].max())
    if args.command == "replay":
        print(alert_timeline(alerts_until(alerts, week)))
    elif args.command == "scorecard":
        print(scorecard_text(scorecard(store, week, alerts), week))
    else:
        print(evidence_summary(store, args.contractor, week, alerts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
