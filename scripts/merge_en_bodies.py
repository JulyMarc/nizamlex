#!/usr/bin/env python3
"""Merge body_en from MT jsonl into gstc-verified-decisions.json.

Idempotent. Run after scripts/mt_decisions.py and (optionally) QA/re-translate
pass. Produces the file that src/render/build.py reads.
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PUB = ROOT / "data" / "extracted" / "gstc-verified-decisions.json"
MT = ROOT / "data" / "extracted" / "gstc-verified-decisions.en.jsonl"


def main() -> int:
    if not PUB.exists():
        print(f"missing {PUB}", file=sys.stderr)
        return 2
    if not MT.exists():
        print(f"missing {MT} — run scripts/mt_decisions.py first", file=sys.stderr)
        return 2

    data = json.loads(PUB.read_text(encoding="utf-8"))
    decisions = data["decisions"]
    by_id = {d["id"]: d for d in decisions}

    en_by_id: dict[str, str] = {}
    for line in MT.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if rec.get("id") and rec.get("body_en"):
            # keep the LAST occurrence (so re-translations overwrite earlier ones)
            en_by_id[rec["id"]] = rec["body_en"]

    updated = 0
    for dec_id, body_en in en_by_id.items():
        d = by_id.get(dec_id)
        if not d:
            continue
        if d.get("body_en") != body_en:
            d["body_en"] = body_en
            updated += 1

    PUB.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    print(f"total decisions: {len(decisions)}")
    print(f"MT records in jsonl: {len(en_by_id)}")
    print(f"decisions with body_en after merge: {sum(1 for d in decisions if d.get('body_en'))}")
    print(f"updated this pass: {updated}")
    print(f"wrote {PUB}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
