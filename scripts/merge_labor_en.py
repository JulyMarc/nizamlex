#!/usr/bin/env python3
"""NZML-043c: merge body_en from MT jsonl into boe-labor-law.json.

Idempotent. Picks the last-written body_en per article number so re-translations
override earlier passes. Strips markdown emphasis (**bold**, __italic__) Haiku
occasionally sprinkles into otherwise-fine translations.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PUB = ROOT / "data" / "extracted" / "boe-labor-law.json"
MT = ROOT / "data" / "extracted" / "boe-labor-law.en.jsonl"


def strip_md(s: str) -> str:
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"__(.+?)__", r"\1", s)
    return s


def main() -> int:
    if not PUB.exists():
        print(f"missing {PUB}", file=sys.stderr)
        return 2
    if not MT.exists():
        print(f"missing {MT}", file=sys.stderr)
        return 2

    data = json.loads(PUB.read_text(encoding="utf-8"))
    articles = data["articles"]
    by_num = {a["number"]: a for a in articles}

    en_by_num: dict[int, str] = {}
    for line in MT.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        n = rec.get("number")
        body = rec.get("body_en")
        if n is not None and body:
            en_by_num[n] = body  # last write wins (handles re-translations)

    updated = 0
    for n, body_en in en_by_num.items():
        a = by_num.get(n)
        if not a:
            continue
        cleaned = strip_md(body_en)
        if a.get("body_en") != cleaned:
            a["body_en"] = cleaned
            updated += 1

    PUB.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    print(f"total articles: {len(articles)}")
    print(f"MT records in jsonl: {len(en_by_num)}")
    print(f"articles with body_en after merge: {sum(1 for a in articles if a.get('body_en'))}")
    print(f"updated this pass: {updated}")
    print(f"wrote {PUB}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
