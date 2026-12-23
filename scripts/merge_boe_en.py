#!/usr/bin/env python3
"""NZML-067: merge body_en from MT jsonl into boe-<slug>.json.

Generalises `scripts/merge_labor_en.py` for any BOE-ingested act.
Idempotent: picks the last-written body_en per article number.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def strip_md(s: str) -> str:
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"__(.+?)__", r"\1", s)
    return s


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", required=True)
    args = ap.parse_args()

    pub = ROOT / "data" / "extracted" / f"boe-{args.slug}.json"
    mt = ROOT / "data" / "extracted" / f"boe-{args.slug}.en.jsonl"
    if not pub.exists() or not mt.exists():
        print(f"missing {pub} or {mt}", file=sys.stderr)
        return 2

    data = json.loads(pub.read_text(encoding="utf-8"))
    articles = data["articles"]
    by_num = {a["number"]: a for a in articles}

    en_by_num: dict[int, str] = {}
    for line in mt.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        n = rec.get("number")
        body = rec.get("body_en")
        if n is not None and body:
            en_by_num[n] = body

    updated = 0
    for n, body_en in en_by_num.items():
        a = by_num.get(n)
        if not a:
            continue
        cleaned = strip_md(body_en)
        if a.get("body_en") != cleaned:
            a["body_en"] = cleaned
            a["body_en_source"] = {
                "publisher": "nizamlex",
                "translation_method": "Haiku 4.5 (unofficial MT)",
                "note": "Unofficial translation. Arabic original is authoritative.",
            }
            updated += 1

    pub.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    print(f"{args.slug}: {len(articles)} articles · {len(en_by_num)} MT records · {updated} updated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
