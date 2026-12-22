"""Inject sa-tax-ref/data/corpus/amendments/sa_vat_ir_amendments.jsonl into
data/extracted/sa-vat-ir.phase2a.json as a per-article `amendments[]` field.

sa-tax-ref amendments record:
  {act_id, article_number, seq_in_article, page_start, page_end, before_ar, after_ar}

Injected into our schema (compatible with _boe_amendment_timeline_html where
viewer_pdf_url is absent):
  {sequence, before_ar, after_ar, text_ar (= after_ar for display),
   source_note="sa-tax-ref amendments corpus"}
"""
from __future__ import annotations

import json
import pathlib
import sys
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = pathlib.Path("/home/rumen/projects/sa-tax-ref/data/corpus/amendments/sa_vat_ir_amendments.jsonl")
OUT = ROOT / "data" / "extracted" / "sa-vat-ir.phase2a.json"


def main() -> int:
    if not SRC.exists() or not OUT.exists():
        print(f"missing source or target", file=sys.stderr)
        return 2
    # Collect by article_number (string keys like "6", "47", "annex1")
    per_art: dict[str, list[dict]] = defaultdict(list)
    for line in SRC.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        ak = str(r.get("article_number", "")).strip()
        if not ak:
            continue
        per_art[ak].append({
            "sequence": r.get("seq_in_article") or len(per_art[ak]) + 1,
            "before_ar": r.get("before_ar") or "",
            "after_ar": r.get("after_ar") or "",
            "text_ar": (r.get("after_ar") or r.get("before_ar") or "").strip(),
            "page_start": r.get("page_start"),
            "page_end": r.get("page_end"),
            "source_note": "sa-tax-ref/data/corpus/amendments/sa_vat_ir_amendments.jsonl",
        })

    data = json.loads(OUT.read_text(encoding="utf-8"))
    touched = 0
    for art in data["articles"]:
        ak = art.get("article_key") or str(art.get("article_number"))
        if ak in per_art:
            art["amendments"] = per_art[ak]
            art["status"] = "amended"
            touched += 1
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    total_entries = sum(len(a.get("amendments") or []) for a in data["articles"])
    print(f"sa-vat-ir: injected amendments into {touched}/{len(data['articles'])} articles; {total_entries} amendment entries total")
    return 0


if __name__ == "__main__":
    sys.exit(main())
