#!/usr/bin/env python3
"""Merge body_en from phase2a-missing-en.jsonl back into *.phase2a.json.

Last-write wins per (act_id, article_key). Strips Haiku's **bold** emphasis.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MT = ROOT / "data" / "extracted" / "phase2a-missing-en.jsonl"


def strip_md(s: str) -> str:
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"__(.+?)__", r"\1", s)
    return s


def main() -> int:
    if not MT.exists():
        print(f"missing {MT}", file=sys.stderr)
        return 2
    by_key: dict[tuple[str, str], str] = {}
    for line in MT.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if r.get("body_en"):
            by_key[(r["act_id"], r["article_key"])] = strip_md(r["body_en"])

    # Group by act
    from collections import defaultdict
    per_act = defaultdict(dict)
    for (aid, k), body in by_key.items():
        per_act[aid][k] = body

    for aid, mapping in per_act.items():
        pj = ROOT / "data" / "extracted" / f"{aid}.phase2a.json"
        if not pj.exists():
            print(f"[warn] {pj} missing, skipping")
            continue
        data = json.loads(pj.read_text())
        updated = 0
        for art in data["articles"]:
            k = art["article_key"]
            if k in mapping and art.get("body_en", "") != mapping[k]:
                art["body_en"] = mapping[k]
                updated += 1
        pj.write_text(json.dumps(data, ensure_ascii=False, indent=2))
        print(f"  {aid}: updated {updated} articles with body_en, wrote {pj.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
