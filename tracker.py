#!/usr/bin/env python3
"""Winner tracker for Heldstead reel performance.

CSV columns: date, slug, hook, topic, views, saves, enquiries, example, notes

Commands:
  python tracker.py rank
  python tracker.py rank --top 5 --file tracker/winners.csv
  python tracker.py add --slug my-reel --hook "..." --topic "Automation basics" --views 1200 --saves 30 --enquiries 2
"""

from __future__ import annotations

import argparse
import csv
import datetime as _dt
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_CSV = BASE_DIR / "tracker" / "winners.csv"
FIELDS = ["date", "slug", "hook", "topic", "views", "saves", "enquiries", "example", "notes"]
TRUE_WORDS = {"yes", "y", "true", "1"}


def is_example(row: dict) -> bool:
    return str(row.get("example", "")).strip().lower() in TRUE_WORDS


def to_int(value) -> int:
    try:
        return int(float(str(value).strip() or 0))
    except ValueError:
        return 0


def read_rows(path: Path) -> list[dict]:
    if not path.exists():
        raise FileNotFoundError(f"Tracker file not found: {path}")
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        missing = [f for f in FIELDS if f not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path} is missing columns: {', '.join(missing)}")
        rows = []
        for raw in reader:
            if not any(str(v).strip() for v in raw.values() if v is not None):
                continue
            row = {k: (raw.get(k) or "").strip() for k in FIELDS}
            row["views"] = to_int(row["views"])
            row["saves"] = to_int(row["saves"])
            row["enquiries"] = to_int(row["enquiries"])
            rows.append(row)
        return rows


def _short(text: str, width: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= width else text[: width - 1].rstrip() + "\u2026"


def _table(rows: list[dict], sort_key: str, top: int) -> list[str]:
    ranked = sorted(rows, key=lambda r: (-r[sort_key], -r["views"], -r["saves"], -r["enquiries"], r["date"]))[:top]
    widths = (3, 8, 7, 5, 11, 32)
    out = [f"{'#':>3}  {'views':>8}  {'saves':>7}  {'enq':>5}  {'date':<11}  {'slug':<32}  hook"]
    out.append("-" * 118)
    for i, r in enumerate(ranked, start=1):
        out.append(
            f"{i:>3}  {r['views']:>8,}  {r['saves']:>7,}  {r['enquiries']:>5}  {r['date'][:10]:<11}  "
            f"{_short(r['slug'], 32):<32}  {_short(r['hook'], 48)}"
        )
    return out


def _group(rows: list[dict], key: str, top: int) -> list[dict]:
    groups: dict[str, dict] = {}
    for r in rows:
        k = r[key] or "(none)"
        g = groups.setdefault(k, {"key": k, "views": 0, "saves": 0, "enquiries": 0, "reels": 0})
        g["views"] += r["views"]
        g["saves"] += r["saves"]
        g["enquiries"] += r["enquiries"]
        g["reels"] += 1
    ranked = sorted(groups.values(), key=lambda g: (-g["views"], -g["saves"], -g["enquiries"]))
    for g in ranked:
        g["avg_views"] = g["views"] / g["reels"] if g["reels"] else 0
    return ranked[:top]


def cmd_rank(args) -> int:
    path = Path(args.file)
    try:
        rows = read_rows(path)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    examples = [r for r in rows if is_example(r)]
    real = [r for r in rows if not is_example(r)]

    print(f"File: {path}")
    print(f"Real reels: {len(real)}. Example rows skipped: {len(examples)}.")
    print("Examples are sample rows only. They are never ranked and never used for advice.\n")
    if not real:
        print("No real reels yet. Post one reel, then add it with:")
        print('  python tracker.py add --slug my-first-reel --hook "..." --topic "Automation basics" --views 0 --saves 0 --enquiries 0')
        return 0

    top = max(1, args.top)
    print("=" * 40 + " BY VIEWS " + "=" * 40)
    print("\n".join(_table(real, "views", top)))
    print("\n" + "=" * 40 + " BY SAVES " + "=" * 40)
    print("\n".join(_table(real, "saves", top)))
    print("\n" + "=" * 40 + " BY ENQUIRIES " + "=" * 39)
    print("\n".join(_table(real, "enquiries", top)))

    print("\n" + "=" * 39 + " TOP HOOKS " + "=" * 39)
    print(f"{'#':>3}  {'views':>8}  {'avg':>8}  {'saves':>7}  {'enq':>5}  reels  hook")
    print("-" * 112)
    for i, g in enumerate(_group(real, "hook", top), start=1):
        print(f"{i:>3}  {g['views']:>8,}  {g['avg_views']:>8.0f}  {g['saves']:>7,}  {g['enquiries']:>5}  {g['reels']:>5}  {_short(g['key'], 64)}")

    print("\n" + "=" * 39 + " TOP TOPICS " + "=" * 38)
    print(f"{'#':>3}  {'views':>8}  {'avg':>8}  {'saves':>7}  {'enq':>5}  reels  topic")
    print("-" * 100)
    for i, g in enumerate(_group(real, "topic", top), start=1):
        print(f"{i:>3}  {g['views']:>8,}  {g['avg_views']:>8.0f}  {g['saves']:>7,}  {g['enquiries']:>5}  {g['reels']:>5}  {_short(g['key'], 52)}")

    print("\nWhat to do next:")
    print("  1. Make more reels with the hooks and topics at the top.")
    print("  2. Use the numbers, not a feeling. Re-check after 10 or more real reels.")
    return 0


def cmd_add(args) -> int:
    path = Path(args.file)
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists()
    for name in ("views", "saves", "enquiries"):
        if getattr(args, name) < 0:
            print(f"Error: {name} cannot be negative.", file=sys.stderr)
            return 1
    row = {
        "date": args.date or _dt.date.today().isoformat(),
        "slug": args.slug.strip(),
        "hook": args.hook.strip(),
        "topic": args.topic.strip(),
        "views": args.views,
        "saves": args.saves,
        "enquiries": args.enquiries,
        "example": "no",
        "notes": (args.notes or "").strip(),
    }
    if not row["slug"] or not row["hook"]:
        print("Error: --slug and --hook are required.", file=sys.stderr)
        return 1
    exists = path.exists() and path.stat().st_size > 0
    with path.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        if not exists:
            writer.writeheader()
        writer.writerow(row)
    print(f"Added {row['slug']} ({row['views']} views) to {path}")
    if new_file:
        print("Created a new tracker file.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="tracker.py", description="Rank Heldstead reels by views, saves and enquiries.")
    sub = p.add_subparsers(dest="command", required=True)

    sp = sub.add_parser("rank", help="rank reels and show top hooks and topics")
    sp.add_argument("--file", default=None, help="CSV file (default: tracker/winners.csv)")
    sp.add_argument("--top", type=int, default=10, help="rows to show (default 10)")
    sp.set_defaults(func=cmd_rank)

    sp = sub.add_parser("add", help="add one reel row to the tracker")
    sp.add_argument("--slug", required=True)
    sp.add_argument("--hook", required=True)
    sp.add_argument("--topic", default="General")
    sp.add_argument("--views", type=int, default=0)
    sp.add_argument("--saves", type=int, default=0)
    sp.add_argument("--enquiries", type=int, default=0)
    sp.add_argument("--date", default=None, help="YYYY-MM-DD (default today)")
    sp.add_argument("--notes", default="")
    sp.add_argument("--file", default=None, help="CSV file (default: tracker/winners.csv)")
    sp.set_defaults(func=cmd_add)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.file is None:
        args.file = str(DEFAULT_CSV)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
