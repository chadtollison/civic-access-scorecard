"""Command line entry point: `fairsite-scorecard <command> --state MS`."""

from __future__ import annotations

import argparse
import csv
import logging
import sys
from collections.abc import Sequence

from fairsite_scorecard import pipeline, store, validate
from fairsite_scorecard.config import UnknownStateError, get_state
from fairsite_scorecard.http import UrllibClient


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="fairsite-scorecard", description=__doc__)
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="command", required=True)

    def add(name: str, help: str) -> argparse.ArgumentParser:
        sp = sub.add_parser(name, help=help)
        sp.add_argument("--state", required=True, help="postal code, e.g. MS")
        return sp

    b = add("build", "rebuild the jurisdiction list from Census, Wikidata and overrides")
    b.add_argument("--no-wikidata", action="store_true", help="use Census + overrides only")
    c = add("check", "link-check every website in the dataset")
    c.add_argument("--workers", type=int, default=16)
    c.add_argument("--only-stale", action="store_true", help="skip URLs already checked")
    add("validate", "verify dataset invariants (exit 1 on any problem)")
    add("summary", "print counts by type and URL status")
    add("review", "print rows that need a human to look at them, as CSV")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
    )
    try:
        state = get_state(args.state)
    except UnknownStateError as e:
        print(e, file=sys.stderr)
        return 2

    if args.command == "build":
        rows = pipeline.build(state, UrllibClient(), use_wikidata=not args.no_wikidata)
        print(pipeline.summarize(rows))
        return 0
    if args.command == "check":
        rows = pipeline.check(
            state, UrllibClient(), workers=args.workers, only_stale=args.only_stale
        )
        print(pipeline.summarize(rows))
        return 0

    _, rows = store.read(state.data_dir)
    if not rows:
        print(f"no dataset in {state.data_dir}; run `build` first", file=sys.stderr)
        return 1
    if args.command == "validate":
        problems = validate.check(state, rows)
        for p in problems:
            print(p, file=sys.stderr)
        print(f"{len(rows)} rows, {len(problems)} problems")
        return 1 if problems else 0
    if args.command == "summary":
        print(pipeline.summarize(rows))
        return 0
    if args.command == "review":
        w = csv.writer(sys.stdout, lineterminator="\n")
        w.writerow(
            ["id", "name", "type", "county", "website", "url_status", "http_status", "notes"]
        )
        for r in rows:
            if r.url_status.needs_review:
                w.writerow(
                    [
                        r.id,
                        r.name,
                        r.type,
                        r.county,
                        r.website,
                        r.url_status,
                        r.http_status or "",
                        "; ".join(r.notes),
                    ]
                )
        return 0
    raise AssertionError(args.command)  # argparse enforces the choices
