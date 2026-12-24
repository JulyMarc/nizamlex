"""Load the tenth-edition VAT IR (Arabic + English) into data/extracted.

Keeps each article's amendment records and related decisions; replaces titles,
bodies, source and version date. Refuses to write unless all 82 articles have
an English text that passes the structural checks of scripts/translate_vat_ir.py.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src" / "parse"), str(ROOT / "scripts")]
import vat_ir_tenth_edition as source  # noqa: E402
from translate_vat_ir import OUT, problems  # noqa: E402

TARGET = ROOT / "data" / "extracted" / "sa-vat-ir.phase2a.json"
PDF_URL = ("https://zatca.gov.sa/ar/RulesRegulations/Taxes/Documents/"
           "Implmenting%20Regulations%20of%20the%20VAT%20Law.pdf")
# The latest amending resolution (No. 01-06-24) was adopted 2024-11-19 but published
# and generally in force from 2025-04-18; Article 47(3) applies from 2026-01-01.
VERSION_DATE = "2025-04-18"
EDITION = {"en": "Tenth edition, April 2025", "ar": "النسخة العاشرة، أبريل 2025م"}
LABELS = {"32bis": ("المادة 32 مكرر", "Article 32 bis"), "36bis": ("المادة 36 مكرر", "Article 36 bis"),
          "36bis2": ("المادة 36 مكرر (2)", "Article 36 bis (2)")}


def main() -> int:
    parsed = source.parse()
    english = {r["key"]: r for r in map(json.loads, OUT.read_text(encoding="utf-8").splitlines())}
    data = json.loads(TARGET.read_text(encoding="utf-8"))
    current = {a["article_key"]: a for a in data["articles"]}
    if set(parsed) != set(current):
        raise SystemExit("article keys differ")
    bad = {k: problems(a["body"], english[k]["body_en"]) if k in english else ["no English"] for k, a in parsed.items()}
    bad = {k: v for k, v in bad.items() if v}
    if bad:
        raise SystemExit(f"English not ready: {bad}")
    articles = []
    for key, new in parsed.items():
        art = current[key]
        label_ar, label_en = LABELS.get(key, (f"المادة {key}", f"Article {key}"))
        title_en = english[key]["title_en"]
        art["title_ar"] = f"{label_ar}: {new['title']}" if new["title"] else label_ar
        art["title_en"] = f"{label_en}: {title_en}" if title_en else label_en
        art["body_ar"] = new["body"]
        art["body_en"] = english[key]["body_en"].replace("\n", "\n\n")
        art["source_note"] = PDF_URL
        art["effective_date"] = VERSION_DATE
        articles.append(art)
    data["articles"] = articles
    data["act"]["effective_date"] = VERSION_DATE
    data["act"]["edition"] = EDITION
    TARGET.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"updated {len(articles)} articles")
    return 0


if __name__ == "__main__":
    sys.exit(main())
