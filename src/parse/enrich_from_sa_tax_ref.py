"""Merge vision-extracted AR articles with EN translations + metadata from sa-tax-ref/data.json.

Produces data/extracted/vat-law-m113.enriched.json — one list, 53 articles,
each with: article_number, ordinal_ar, chapter_ar, body_ar (vision), title_en, body_en,
cross_refs (from `x`), related_decisions (from `dx`), editions.

Also extracts related decisions list with id, date, summary, keywords (from `dec`).
"""
import json
import re
from pathlib import Path

VISION = Path(__file__).resolve().parents[2] / "data" / "extracted" / "vat-law-m113.json"
SATR = Path("/home/rumen/projects/sa-tax-ref/site/reader/data.json")
OUT = Path(__file__).resolve().parents[2] / "data" / "extracted" / "vat-law-m113.enriched.json"
DECISIONS_OUT = Path(__file__).resolve().parents[2] / "data" / "extracted" / "vat-related-decisions.json"

ACT_ID = "sa-vat-law-m113"


def load_satr() -> dict:
    return json.loads(SATR.read_text())


def main():
    vision = json.loads(VISION.read_text())
    satr = load_satr()

    # Reader data.json schema: {groups, acts, x, dec, dx}
    # `acts[ACT_ID]` has arts dict: {art_num: {ta, te, body_en, ...}}
    acts = satr.get("acts", {})
    act = acts.get(ACT_ID)
    if not act:
        raise SystemExit(f"act {ACT_ID} not found in sa-tax-ref data.json; keys: {list(acts.keys())[:5]}...")

    arts = act.get("arts", {})
    eds = act.get("eds", [])
    act_url = act.get("url", "")
    act_title_en = act.get("te", "VAT Law")
    act_title_ar = act.get("ta", "")

    # Schema (verified from data.json):
    # x: cross-refs list; entry = {sa: source_act, sk: source_art_key, sv, l: lang, sp, ta: target_act, tk: target_art_key, tp}
    # dx: decision-article links list; entry = {i: idx into dec[], ta: cited_act, tk: cited_art_key, tp: paragraph}
    # dec: decisions list, index 0..N-1; each = {id, date, kw, sum, url, p}
    x_data = satr.get("x", [])
    dx_data = satr.get("dx", [])
    dec_data = satr.get("dec", [])

    # Cross-refs: articles in OUR act that cite other articles. sa == ACT_ID means our article cites elsewhere.
    xrefs_by_art: dict[int, list[dict]] = {}
    for entry in x_data:
        if not isinstance(entry, dict) or entry.get("sa") != ACT_ID:
            continue
        # Deduplicate by (lang, target) pairs — keep en only, skip ar duplicate
        if entry.get("l") not in (None, "en"):
            continue
        try:
            src_art_int = int(entry.get("sk"))
        except (ValueError, TypeError):
            continue
        xrefs_by_art.setdefault(src_art_int, []).append({
            "target_act": entry.get("ta"),
            "target_art": str(entry.get("tk")),
            "target_paragraph": entry.get("tp"),
        })

    # Decisions citing OUR articles: ta == ACT_ID means decision cites our article
    dec_by_art: dict[int, list[dict]] = {}
    for entry in dx_data:
        if not isinstance(entry, dict) or entry.get("ta") != ACT_ID:
            continue
        try:
            art_int = int(entry.get("tk"))
        except (ValueError, TypeError):
            continue
        idx = entry.get("i")
        if idx is None or idx >= len(dec_data):
            continue
        d = dec_data[idx]
        dec_by_art.setdefault(art_int, []).append({
            "id": d.get("id"),
            "date": d.get("date"),
            "keywords": d.get("kw", ""),
            "paragraph": entry.get("tp"),
        })

    # Collect used decision ids
    used_decision_ids: set[str] = set()
    for lst in dec_by_art.values():
        for item in lst:
            if item.get("id"):
                used_decision_ids.add(item["id"])

    # Build decisions index with full metadata for ALL referenced
    decisions_slim: dict[str, dict] = {}
    for d in dec_data:
        did = d.get("id")
        if did and did in used_decision_ids:
            decisions_slim[did] = {
                "id": did,
                "date": d.get("date"),
                "summary_en": d.get("sum"),
                "keywords": d.get("kw", ""),
                "official_url": d.get("url"),
                "page_in_compendium": d.get("p"),
            }

    # Merge vision articles with EN/metadata. Each article in satr has `v` list (versions).
    # v[0] = latest edition with: ta (title_ar), te (title_en), ar (ar body — BROKEN, ignore),
    # en (en body — our translation), enl (AI-assisted label), src, fn.
    enriched = []
    missing_en = []
    for art in vision:
        n = art["article_number"]
        sat_art = arts.get(str(n), {})
        versions = sat_art.get("v", [])
        latest = versions[0] if versions else {}
        body_en = latest.get("en") or ""
        title_en = latest.get("te") or f"Article {n}"
        title_ar_official = latest.get("ta") or art.get("title_ar")
        edition_label = latest.get("enl", "")  # AI-assisted translation label
        effective_date = latest.get("f")  # effective-from date for this edition
        source_note = latest.get("src", "")
        footnote = latest.get("fn", "")

        # All versions (for Редакции tab)
        edition_history = [
            {
                "n": v.get("n"),
                "effective_from": v.get("f"),
                "title_ar": v.get("ta"),
                "title_en": v.get("te"),
                "has_en_translation": bool(v.get("en")),
            }
            for v in versions
        ]

        enriched.append({
            **art,
            "title_en": title_en,
            "title_ar_official": title_ar_official,
            "body_en": body_en,
            "translation_label": edition_label,
            "effective_date": effective_date,
            "source_note": source_note,
            "footnote": footnote,
            "edition_history": edition_history,
            "cross_refs": xrefs_by_art.get(n, []),
            "related_decisions": dec_by_art.get(n, []),
        })
        if not body_en:
            missing_en.append(n)

    print(f"enriched {len(enriched)} articles")
    print(f"missing EN translation for articles: {missing_en[:10]}{'...' if len(missing_en) > 10 else ''}")
    print(f"cross-refs: {sum(len(a['cross_refs']) for a in enriched)} total")
    print(f"related-decisions: {sum(len(a['related_decisions']) for a in enriched)} total")
    print(f"unique decisions referenced: {len(decisions_slim)}")

    # Dump enriched articles + top-level act metadata
    out_data = {
        "act": {
            "id": ACT_ID,
            "slug": "vat-law",
            "title_en": act_title_en,
            "title_ar": act_title_ar,
            "official_source": act_url or "https://zatca.gov.sa/ar/RulesRegulations/Taxes/Pages/VATLaw.aspx",
            "editions": eds,
        },
        "articles": enriched,
    }
    OUT.write_text(json.dumps(out_data, ensure_ascii=False, indent=2))
    print(f"wrote {OUT}")

    DECISIONS_OUT.write_text(json.dumps(decisions_slim, ensure_ascii=False, indent=2))
    print(f"wrote {DECISIONS_OUT} with {len(decisions_slim)} decisions")


if __name__ == "__main__":
    main()
