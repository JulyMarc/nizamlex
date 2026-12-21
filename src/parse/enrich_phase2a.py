"""Phase 2A enrichment — pulls AR+EN directly from sa-tax-ref, no re-extraction.

Phase 2A used pdftotext as a trial extractor; comparison against the data in
`~/projects/sa-tax-ref/site/reader/data.json` showed sa-tax-ref's AR text is
already clean (proper lam-alif, titles present, no BiDi mangling) for these
text-layer acts. So Phase 2A reuses sa-tax-ref content directly; pdftotext is
reserved as the numeric-diff validator only (see `src/validate/numeric_diff.py`).

Emits one enriched JSON per act in `data/extracted/{act_id}.phase2a.json`
matching Phase 1 schema:
  {
    "act": {...metadata...},
    "articles": [{article_number, title_ar, body_ar, title_en, body_en, ...}],
  }
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SA_TAX_REF_DATA = Path("/home/rumen/projects/sa-tax-ref/site/reader/data.json")
OUT_DIR = ROOT / "data" / "extracted"

# Reuse registry from pdftotext_extract (same act metadata).
sys.path.insert(0, str(ROOT / "src"))
from parse.pdftotext_extract import ACTS  # noqa: E402


def _article_sort_key(k: str) -> tuple[int, str]:
    """Sort numeric keys first (1, 2, 3, ...), then annex1/annex2 after."""
    if k.isdigit():
        return (0, int(k))
    return (1, k)


def enrich(act_id: str) -> dict:
    cfg = ACTS[act_id]
    data = json.loads(SA_TAX_REF_DATA.read_text())
    if act_id not in data.get("acts", {}):
        sys.exit(f"[{act_id}] not in sa-tax-ref data")
    act = data["acts"][act_id]
    arts = act.get("arts", {})
    article_keys = sorted(arts.keys(), key=_article_sort_key)

    articles = []
    for k in article_keys:
        a = arts[k]
        v = (a.get("v") or [{}])[0]
        title_ar = v.get("ta") or ""
        title_en = v.get("te") or ""
        body_ar = v.get("ar") or ""
        body_en = v.get("en") or v.get("enl") or ""
        # Preserve the sa-tax-ref key as a string identifier (handles annex1/annex2).
        # For numeric keys we expose article_number as int; for annex keys we keep
        # the original string (build.py will render annex pages separately).
        article_number: int | str = int(k) if k.isdigit() else k
        articles.append({
            "article_key": k,
            "article_number": article_number,
            "title_ar": title_ar.strip(),
            "title_en": title_en.strip(),
            "body_ar": body_ar.strip(),
            "body_en": body_en.strip(),
            "effective_date": v.get("f") or cfg["effective_date"],
            "source_note": v.get("src") or cfg["official_source"],
        })

    out = {
        "act": {
            "id": act_id,
            "slug": cfg["slug"],
            "group": cfg["group"],
            "name_en": cfg["name_en"],
            "name_ar": cfg["name_ar"],
            "official_source": cfg["official_source"],
            "effective_date": cfg["effective_date"],
            "expected_arts": cfg["expected_arts"],
            "n_articles": len(articles),
            "header_style": cfg.get("header_style", "ordinal"),
        },
        "articles": articles,
    }
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("act_id", nargs="?", help="one act id, default: all")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    targets = [args.act_id] if args.act_id else list(ACTS)
    for aid in targets:
        if aid not in ACTS:
            sys.exit(f"unknown act_id: {aid} (known: {list(ACTS)})")
        enriched = enrich(aid)
        out = OUT_DIR / f"{aid}.phase2a.json"
        out.write_text(json.dumps(enriched, ensure_ascii=False, indent=2))
        print(
            f"[{aid}] enriched {enriched['act']['n_articles']} articles "
            f"(expected {enriched['act']['expected_arts']}); wrote {out}"
        )


if __name__ == "__main__":
    main()
