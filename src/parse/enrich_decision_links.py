"""NZML-045: port sa-tax-ref's 1700 decision↔article links into our Phase 2A
enriched JSONs + the legacy 154-decision JSON.

Reads sa-tax-ref/site/reader/data.json:
  `dec` — array of decisions (id, date, keywords, summary, url, p)
  `dx`  — array of 1700 link records: {i, ta, tk, tp}
            i  = index into `dec`
            ta = target act_id
            tk = target article_key (string)
            tp = target paragraph (optional)

Emits:
  - updates `data/extracted/vat-related-decisions.json` (keyed by decision id)
    with per-decision `related_articles` field.
  - updates each `data/extracted/<act_id>.phase2a.json` with per-article
    `related_decisions` field.

Idempotent — safe to re-run.
"""
from __future__ import annotations

import json
import pathlib
import sys
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[2]
SA_TAX_REF_DATA = pathlib.Path("/home/rumen/projects/sa-tax-ref/site/reader/data.json")
OUT_DIR = ROOT / "data" / "extracted"

VAT_LAW_ENRICHED = OUT_DIR / "vat-law-m113.enriched.json"
LEGACY_DECISIONS = OUT_DIR / "vat-related-decisions.json"


def main() -> int:
    if not SA_TAX_REF_DATA.exists():
        print(f"missing {SA_TAX_REF_DATA}", file=sys.stderr)
        return 2
    d = json.loads(SA_TAX_REF_DATA.read_text())
    dec = d.get("dec", [])
    dx = d.get("dx", [])
    print(f"loaded {len(dec)} decisions, {len(dx)} links from sa-tax-ref")

    # Index decisions by position for fast lookup from dx.i
    # Decision record example: {id, date, kw, sum, url, p}
    id_to_dec = {rec.get("id"): rec for rec in dec}

    # Build maps
    # 1. per article → list of decision link records
    article_to_decisions: dict[tuple[str, str], list[dict]] = defaultdict(list)
    # 2. per decision → list of article refs
    decision_to_articles: dict[str, list[dict]] = defaultdict(list)

    for link in dx:
        i = link.get("i")
        ta = link.get("ta")
        tk = link.get("tk")
        tp = link.get("tp")
        if i is None or not ta or tk is None:
            continue
        if i < 0 or i >= len(dec):
            continue
        d_rec = dec[i]
        d_id = d_rec.get("id")
        if not d_id:
            continue
        # per-article → decision ref
        article_to_decisions[(ta, str(tk))].append({
            "id": d_id,
            "date": d_rec.get("date") or "",
            "keywords": d_rec.get("kw") or "",
            "paragraph": tp,
        })
        # per-decision → article ref
        decision_to_articles[d_id].append({
            "act_id": ta,
            "article_key": str(tk),
            "paragraph": tp,
        })

    # Deduplicate per-article decision refs (same id/paragraph twice)
    for k, lst in article_to_decisions.items():
        seen = set()
        out = []
        for r in lst:
            key = (r["id"], r["paragraph"])
            if key in seen:
                continue
            seen.add(key)
            out.append(r)
        article_to_decisions[k] = out

    # Deduplicate per-decision article refs
    for k, lst in decision_to_articles.items():
        seen = set()
        out = []
        for r in lst:
            key = (r["act_id"], r["article_key"], r["paragraph"])
            if key in seen:
                continue
            seen.add(key)
            out.append(r)
        decision_to_articles[k] = out

    # --- 1. Update legacy decisions (154) with related_articles
    if LEGACY_DECISIONS.exists():
        legacy = json.loads(LEGACY_DECISIONS.read_text())
        # legacy is a dict keyed by decision id
        touched = 0
        for did, meta in legacy.items():
            refs = decision_to_articles.get(did) or []
            if refs:
                meta["related_articles"] = refs
                touched += 1
            else:
                # ensure field exists but empty
                meta.setdefault("related_articles", [])
        LEGACY_DECISIONS.write_text(json.dumps(legacy, ensure_ascii=False, indent=2))
        print(f"  legacy decisions: {touched}/{len(legacy)} now have related_articles; wrote {LEGACY_DECISIONS.name}")
    else:
        print(f"[warn] {LEGACY_DECISIONS} not found; skipping legacy")

    # --- 2. Update VAT Law M/113 (Phase 1) — already has related_decisions from an
    # earlier pass; re-populate from authoritative dx so we never drift. Phase 1
    # uses article_number (int) as key.
    if VAT_LAW_ENRICHED.exists():
        vat = json.loads(VAT_LAW_ENRICHED.read_text())
        act_id = "sa-vat-law-m113"
        touched = 0
        for art in vat["articles"]:
            # Article key is `article_number` (int) stringified
            k = str(art.get("article_number"))
            refs = article_to_decisions.get((act_id, k)) or []
            # Keep refs in dx format (id/date/keywords/paragraph) — build.py already
            # reads this shape (see related_decisions_inline).
            art["related_decisions"] = refs
            if refs:
                touched += 1
        VAT_LAW_ENRICHED.write_text(json.dumps(vat, ensure_ascii=False, indent=2))
        print(f"  VAT Law M/113: {touched}/{len(vat['articles'])} articles got related_decisions")

    # --- 3. Update each *.phase2a.json with related_decisions per article
    for pj in sorted(OUT_DIR.glob("*.phase2a.json")):
        try:
            data = json.loads(pj.read_text())
        except json.JSONDecodeError:
            continue
        act_id = data["act"]["id"]
        touched = 0
        for art in data["articles"]:
            k = art.get("article_key") or str(art.get("article_number"))
            refs = article_to_decisions.get((act_id, k)) or []
            art["related_decisions"] = refs
            if refs:
                touched += 1
        pj.write_text(json.dumps(data, ensure_ascii=False, indent=2))
        if touched:
            print(f"  {act_id}: {touched}/{len(data['articles'])} articles got related_decisions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
