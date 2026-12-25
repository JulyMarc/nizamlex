"""Generic pdftotext-first AR extractor for text-layer Saudi legal PDFs.

Phase 2A pipeline: text-layer acts use pdftotext -layout for AR body, not vision.
Vision is reserved for blind-sample spot-check (Fable recommendation 2026-12-21).

For each act in ACT_REGISTRY:
  1. Run pdftotext -layout on the source PDF.
  2. Strip BiDi control chars, decorative tatweel, line-break hyphens.
  3. Split by Arabic ordinal article headers (`المادة <ordinal>:`).
  4. Emit a structured JSON mirroring Phase 1 schema so build.py can consume it.
"""
import argparse
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SA_TAX_REF = Path("/home/rumen/projects/sa-tax-ref")
OUT_DIR = ROOT / "data" / "extracted"

# Arabic ordinals we need for article-header detection — covers 1..100.
# Reused from Phase 1 numeric_diff.py (tested on VAT Law 53 articles).
ORDINALS_AR: dict[str, int] = {
    "الأولى": 1, "الثانية": 2, "الثالثة": 3, "الرابعة": 4, "الخامسة": 5,
    "السادسة": 6, "السابعة": 7, "الثامنة": 8, "التاسعة": 9, "العاشرة": 10,
    "الحادية عشرة": 11, "الثانية عشرة": 12, "الثالثة عشرة": 13,
    "الرابعة عشرة": 14, "الخامسة عشرة": 15, "السادسة عشرة": 16,
    "السابعة عشرة": 17, "الثامنة عشرة": 18, "التاسعة عشرة": 19,
    "العشرون": 20,
    "الحادية والعشرون": 21, "الثانية والعشرون": 22, "الثالثة والعشرون": 23,
    "الرابعة والعشرون": 24, "الخامسة والعشرون": 25, "السادسة والعشرون": 26,
    "السابعة والعشرون": 27, "الثامنة والعشرون": 28, "التاسعة والعشرون": 29,
    "الثلاثون": 30,
    "الحادية والثلاثون": 31, "الثانية والثلاثون": 32, "الثالثة والثلاثون": 33,
    "الرابعة والثلاثون": 34, "الخامسة والثلاثون": 35, "السادسة والثلاثون": 36,
    "السابعة والثلاثون": 37, "الثامنة والثلاثون": 38, "التاسعة والثلاثون": 39,
    "الأربعون": 40,
    "الحادية والأربعون": 41, "الثانية والأربعون": 42, "الثالثة والأربعون": 43,
    "الرابعة والأربعون": 44, "الخامسة والأربعون": 45, "السادسة والأربعون": 46,
    "السابعة والأربعون": 47, "الثامنة والأربعون": 48, "التاسعة والأربعون": 49,
    "الخمسون": 50,
    "الحادية والخمسون": 51, "الثانية والخمسون": 52, "الثالثة والخمسون": 53,
    "الرابعة والخمسون": 54, "الخامسة والخمسون": 55, "السادسة والخمسون": 56,
    "السابعة والخمسون": 57, "الثامنة والخمسون": 58, "التاسعة والخمسون": 59,
    "الستون": 60,
    "الحادية والستون": 61, "الثانية والستون": 62, "الثالثة والستون": 63,
    "الرابعة والستون": 64, "الخامسة والستون": 65, "السادسة والستون": 66,
    "السابعة والستون": 67, "الثامنة والستون": 68, "التاسعة والستون": 69,
    "السبعون": 70,
    "الحادية والسبعون": 71, "الثانية والسبعون": 72, "الثالثة والسبعون": 73,
    "الرابعة والسبعون": 74, "الخامسة والسبعون": 75, "السادسة والسبعون": 76,
    "السابعة والسبعون": 77, "الثامنة والسبعون": 78, "التاسعة والسبعون": 79,
    "الثمانون": 80,
}

# Act registry — Phase 2A.
# PDFs live under sa-tax-ref/data/raw/zatca/ or /gstc_rules/.
ACTS: dict[str, dict] = {
    "sa-einvoicing-reg": {
        "pdf": SA_TAX_REF / "data/raw/zatca/einvoicing_reg_ar.pdf",
        "name_en": "E-Invoicing Regulation",
        "name_ar": "لائحة الفوترة الإلكترونية",
        "group": "vat",
        "slug": "einvoicing-reg",
        "expected_arts": 7,
        "official_source": "https://zatca.gov.sa/ar/E-Invoicing/Pages/default.aspx",
        "effective_date": "2020-12-04",
    },
    "sa-einvoicing-res": {
        "pdf": SA_TAX_REF / "data/raw/zatca/einvoicing_res_2023_ar.pdf",
        "name_en": "E-Invoicing Resolution",
        "name_ar": "القرار الإداري للفوترة الإلكترونية",
        "group": "vat",
        "slug": "einvoicing-res",
        "expected_arts": 11,
        "official_source": "https://zatca.gov.sa/ar/E-Invoicing/Pages/default.aspx",
        "effective_date": "2023-05-26",  # Governor Decision 63631, gazette issue 4983
    },
    "sa-gstc-rules": {
        "pdf": SA_TAX_REF / "data/raw/zatca/gstc_working_rules_ar.pdf",
        "name_en": "Rules of the Zakat, Tax and Customs Settlement Committees",
        "name_ar": "قواعد وإجراءات عمل لجان تسوية الخلافات والمنازعات الزكوية والضريبية والجمركية",
        "group": "disputes",
        "slug": "gstc-rules",
        "expected_arts": 9,
        "official_source": "https://gstc.gov.sa/",
        "effective_date": "2024-05-24",
    },
    "sa-gstc-committee-rules": {
        "pdf": SA_TAX_REF / "data/raw/gstc_rules/gstc_committee_rules_ar.pdf",
        "name_en": "Working Rules of the Zakat, Tax and Customs Committees",
        "name_ar": "قواعد عمل اللجان الزكوية والضريبية والجمركية",
        "group": "disputes",
        "slug": "gstc-committee-rules",
        "expected_arts": 51,
        "official_source": "https://gstc.gov.sa/",
        "effective_date": "2023-10-27",
    },
    "sa-rett-law": {
        "pdf": SA_TAX_REF / "data/raw/zatca/rett_law_ar.pdf",
        "name_en": "Real Estate Transaction Tax Law",
        "name_ar": "نظام ضريبة التصرفات العقارية",
        "group": "rett",
        "slug": "law",
        "expected_arts": 20,
        "official_source": "https://zatca.gov.sa/ar/RulesRegulations/Taxes/Pages/RETTLaw.aspx",
        "effective_date": "2025-04-10",
    },
    "sa-rett-ir": {
        "pdf": SA_TAX_REF / "data/raw/zatca/rett_ir_ar.pdf",
        "name_en": "RETT Implementing Regulations",
        "name_ar": "اللائحة التنفيذية لنظام ضريبة التصرفات العقارية",
        "group": "rett",
        "slug": "ir",
        "expected_arts": 15,
        "official_source": "https://zatca.gov.sa/ar/RulesRegulations/Taxes/Pages/RETTLaw.aspx",
        "effective_date": "2025-04-10",
    },
    "gcc-vat-agreement": {
        "pdf": SA_TAX_REF / "data/raw/zatca/gcc_vat_agreement_ar.pdf",
        "name_en": "GCC VAT Framework Agreement",
        "name_ar": "الاتفاقية الموحدة لضريبة القيمة المضافة لدول الخليج",
        "group": "vat",
        "slug": "gcc",
        "expected_arts": 79,
        "official_source": "https://zatca.gov.sa/ar/RulesRegulations/Taxes/Pages/VATLaw.aspx",
        "effective_date": "2018-01-01",
        "header_style": "numeric",
    },
    # ------------------------------------------------------------------
    # 2026-12-22 Phase 2B wave — 8 additional acts already prepared in
    # sa-tax-ref (text-layer, no vision pipeline required). enrich_phase2a
    # reads sa-tax-ref/site/reader/data.json directly; the `pdf` field
    # below is a reference to the source material but is not needed for
    # enrichment.
    # ------------------------------------------------------------------
    "sa-vat-ir": {
        "pdf": SA_TAX_REF / "data/raw/zatca/vat_ir_ar.pdf",
        "name_en": "VAT Implementing Regulations",
        "name_ar": "اللائحة التنفيذية لنظام ضريبة القيمة المضافة",
        "group": "vat",
        "slug": "ir",
        "expected_arts": 82,
        "official_source": "https://zatca.gov.sa/ar/RulesRegulations/Taxes/Pages/VATLaw.aspx",
        "effective_date": "2017-11-01",
        "header_style": "numeric",
    },
    "sa-cit-law": {
        "pdf": SA_TAX_REF / "data/raw/zatca/cit_law_ar.pdf",
        "name_en": "Income Tax Law",
        "name_ar": "نظام ضريبة الدخل",
        "group": "income-tax",
        "slug": "law",
        "expected_arts": 69,
        "official_source": "https://zatca.gov.sa/ar/RulesRegulations/Taxes/Pages/IncomeTaxRegulations.aspx",
        "effective_date": "2004-07-30",
        "header_style": "numeric",
    },
    "sa-cit-ir": {
        "pdf": SA_TAX_REF / "data/raw/zatca/cit_ir_ar.pdf",
        "name_en": "Income Tax Implementing Regulations",
        "name_ar": "اللائحة التنفيذية لنظام ضريبة الدخل",
        "group": "income-tax",
        "slug": "ir",
        "expected_arts": 75,
        "official_source": "https://zatca.gov.sa/ar/RulesRegulations/Taxes/Pages/IncomeTaxRegulations.aspx",
        "effective_date": "2004-08-15",
        "header_style": "numeric",
    },
    "sa-tp-bylaws": {
        "pdf": SA_TAX_REF / "data/raw/zatca/tp_bylaws_ar.pdf",
        "name_en": "Transfer Pricing Bylaws",
        "name_ar": "تعليمات تسعير المعاملات",
        "group": "income-tax",
        "slug": "tp",
        "expected_arts": 27,
        "official_source": "https://zatca.gov.sa/ar/RulesRegulations/Taxes/Pages/transfer-pricing-byelaws.aspx",
        "effective_date": "2019-02-15",
        "header_style": "numeric",
    },
    "sa-excise-law": {
        "pdf": SA_TAX_REF / "data/raw/zatca/excise_law_ar.pdf",
        "name_en": "Excise Tax Law",
        "name_ar": "نظام الضريبة الانتقائية",
        "group": "excise",
        "slug": "law",
        "expected_arts": 30,
        "official_source": "https://zatca.gov.sa/ar/RulesRegulations/Taxes/Pages/ExciseTaxLaw.aspx",
        "effective_date": "2017-06-11",
        "header_style": "numeric",
    },
    "sa-excise-ir": {
        "pdf": SA_TAX_REF / "data/raw/zatca/excise_ir_ar.pdf",
        "name_en": "Excise Tax Implementing Regulations",
        "name_ar": "اللائحة التنفيذية لنظام الضريبة الانتقائية",
        "group": "excise",
        "slug": "ir",
        "expected_arts": 67,
        "official_source": "https://zatca.gov.sa/ar/RulesRegulations/Taxes/Pages/ExciseTaxLaw.aspx",
        "effective_date": "2017-06-11",
        "header_style": "numeric",
    },
    "sa-zakat-decree-m40": {
        "pdf": SA_TAX_REF / "data/raw/zatca/zakat_decree_m40_ar.pdf",
        "name_en": "Zakat Royal Decree M/40",
        "name_ar": "مرسوم ملكي رقم م/40 بشأن جباية الزكاة",
        "group": "zakat",
        "slug": "decree",
        "expected_arts": 3,
        "official_source": "https://zatca.gov.sa/ar/RulesRegulations/Taxes/Pages/Zakat.aspx",
        "effective_date": "1985-03-23",
        "header_style": "numeric",
    },
    "sa-zakat-ir": {
        "pdf": SA_TAX_REF / "data/raw/zatca/zakat_ir_ar.pdf",
        "name_en": "Zakat Implementing Regulations",
        "name_ar": "اللائحة التنفيذية لجباية الزكاة",
        "group": "zakat",
        "slug": "ir",
        "expected_arts": 128,
        "official_source": "https://zatca.gov.sa/ar/RulesRegulations/Taxes/Pages/Zakat.aspx",
        "effective_date": "2019-03-15",
        "header_style": "numeric",
    },
}


# Characters/ligatures/control chars we strip before parsing.
BIDI_CONTROLS_RE = re.compile(r"[‎‏؜‪-‮⁦-⁩]")
PRES_FORMS_RE = re.compile(r"[ﭐ-﻿]")  # Arabic Presentation Forms-A + B


def _strip_bidi(text: str) -> str:
    return BIDI_CONTROLS_RE.sub("", text or "")


def nfkc_normalize(text: str) -> str:
    """NFKC collapses presentation-form ligatures to base Arabic codepoints."""
    return unicodedata.normalize("NFKC", text)


def normalize_digits(text: str) -> str:
    """Arabic-Indic ٠-٩ → Western 0-9 so downstream regex / diff is uniform."""
    return text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))


def pdftotext_run(pdf: Path) -> str:
    r = subprocess.run(
        ["pdftotext", "-layout", str(pdf), "-"],
        capture_output=True, text=True, check=True,
    )
    return r.stdout


ARTICLE_HEAD_ORDINAL_RE = re.compile(
    r"المادة\s+(" + "|".join(re.escape(k) for k in ORDINALS_AR) + r")\s*:",
)
# Numeric form: `المادة (1)` or `المادة(1)` — used by gcc-vat-agreement etc.
# RTL storage reorders parens around digit: `()1` instead of `(1)`. Accept both.
ARTICLE_HEAD_NUMERIC_RE = re.compile(
    r"المادة\s*(?:\(\s*\)\s*(\d{1,3})|\(\s*(\d{1,3})\s*\))"
)


def _cleanup(text: str) -> str:
    """Strip BiDi controls, NFKC-normalize, drop isolated digit lines (page numbers),
    collapse tatweel runs, collapse ≥3 blank lines, canonicalize hamza-alif position."""
    text = _strip_bidi(text)
    text = nfkc_normalize(text)
    # Normalize pdftotext's reversed lam-alif storage: `ا أ ل` → `ا ل أ`
    # (same ligature visually, different byte order). Known on text-layer Arabic PDFs
    # for ordinals like الأولى / الأربعون. Also handle the ا إ ل / ا آ ل variants.
    text = text.replace("األ", "الأ")  # ا+أ+ل → ا+ل+أ
    text = text.replace("اإل", "الإ")  # ا+إ+ل → ا+ل+إ
    text = text.replace("اآل", "الآ")  # ا+آ+ل → ا+ل+آ
    # Drop stray page-number lines (just digits, up to 4)
    text = re.sub(r"\n\s*\d{1,4}\s*\n", "\n", text)
    # Collapse tatweel runs to a single tatweel (or delete entirely — tatweel is
    # purely decorative and often harms search). We delete.
    text = text.replace("ـ", "")
    # Collapse >3 newlines to 2.
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_articles(pdftotext_out: str, header_style: str = "ordinal") -> dict[int, str]:
    """Split pdftotext output by article headers.

    header_style: 'ordinal' (المادة الأولى:) or 'numeric' (المادة (1)).
    """
    clean = _cleanup(pdftotext_out)
    if header_style == "numeric":
        matches = list(ARTICLE_HEAD_NUMERIC_RE.finditer(clean))
        n_of = lambda m: int(m.group(1) or m.group(2))
    else:
        matches = list(ARTICLE_HEAD_ORDINAL_RE.finditer(clean))
        n_of = lambda m: ORDINALS_AR[m.group(1)]
    bodies: dict[int, str] = {}
    for i, m in enumerate(matches):
        n = n_of(m)
        if n in bodies:
            continue  # first occurrence wins (later ones are inline references)
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(clean)
        body = clean[start:end].strip()
        body = re.sub(r"\n\s*\d+\s*$", "", body).strip()
        bodies[n] = body
    return bodies


def extract(act_id: str) -> dict:
    cfg = ACTS[act_id]
    pdf = cfg["pdf"]
    if not pdf.exists():
        sys.exit(f"[{act_id}] source PDF missing: {pdf}")
    print(f"[{act_id}] pdftotext {pdf.name} ...")
    raw = pdftotext_run(pdf)
    bodies = split_articles(raw, header_style=cfg.get("header_style", "ordinal"))
    found = sorted(bodies.keys())
    missing = sorted(set(range(1, cfg["expected_arts"] + 1)) - set(bodies))
    print(f"[{act_id}] parsed {len(bodies)}/{cfg['expected_arts']} articles  "
          f"missing={missing}")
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
            "parsed_arts": len(bodies),
        },
        "articles": [
            {
                "article_number": n,
                "body_ar": bodies.get(n, ""),
            }
            for n in found
        ],
    }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("act_id", nargs="?", help="single act to extract (default: all)")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    targets = [args.act_id] if args.act_id else list(ACTS)
    for aid in targets:
        if aid not in ACTS:
            sys.exit(f"unknown act_id: {aid} (known: {list(ACTS)})")
        data = extract(aid)
        out_path = OUT_DIR / f"{aid}.pdftotext.json"
        out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
        print(f"[{aid}] wrote {out_path}")


if __name__ == "__main__":
    main()
