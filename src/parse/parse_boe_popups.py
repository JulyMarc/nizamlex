"""NZML-043a — parse boe.gov.sa LawDetails HTML into article + amendment JSON.

Reads a locally-archived boe HTML page (e.g. data/raw/boe/labor-law/ar.html) and
emits a structured JSON with:
  - act metadata (decree, dates, boe guid, snapshot info)
  - per-article: number, title, Arabic body, status (current/amended/revoked)
  - per-article amendments[]: {decree, decree_date_hijri, effective_date_hijri,
    text_ar, viewer_pdf_url}

Boe uses jQuery popups: each amended article has an `ancArticlePrevVersions`
anchor with a GUID in data-articleid; the sibling list is a `div` whose class
contains the same GUID and `popup-list`; each `article_item_popup` inside is
one historical edit with a short AR note and a link to the Umm Al-Qura PDF.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from datetime import date

from bs4 import BeautifulSoup

ROOT = pathlib.Path(__file__).resolve().parents[2]

# Ordinal Arabic → integer (masculine/feminine variants where boe uses feminine
# for most المادة headings). Covers 1..99; higher ranges fall back to a numeric
# regex (المادة (100), المادة 100 المكررة, etc.).
AR_ORDINALS = {
    "الأولى": 1, "الأول": 1,
    "الثانية": 2, "الثاني": 2,
    "الثالثة": 3, "الثالث": 3,
    "الرابعة": 4, "الرابع": 4,
    "الخامسة": 5, "الخامس": 5,
    "السادسة": 6, "السادس": 6,
    "السابعة": 7, "السابع": 7,
    "الثامنة": 8, "الثامن": 8,
    "التاسعة": 9, "التاسع": 9,
    "العاشرة": 10, "العاشر": 10,
}
# "الحادية عشرة" style compounds (11..19)
TEEN_UNITS = {
    "الحادية": 1, "الحادي": 1,
    "الثانية": 2, "الثاني": 2,
    "الثالثة": 3, "الثالث": 3,
    "الرابعة": 4, "الرابع": 4,
    "الخامسة": 5, "الخامس": 5,
    "السادسة": 6, "السادس": 6,
    "السابعة": 7, "السابع": 7,
    "الثامنة": 8, "الثامن": 8,
    "التاسعة": 9, "التاسع": 9,
}
# Tens (20, 30, ...): العشرون / الثلاثون / الأربعون / الخمسون / الستون / السبعون / الثمانون / التسعون
AR_TENS = {
    "العشرون": 20, "العشرين": 20,
    "الثلاثون": 30, "الثلاثين": 30,
    "الأربعون": 40, "الأربعين": 40,
    "الخمسون": 50, "الخمسين": 50,
    "الستون": 60, "الستين": 60,
    "السبعون": 70, "السبعين": 70,
    "الثمانون": 80, "الثمانين": 80,
    "التسعون": 90, "التسعين": 90,
}


def _strip_trailing_punct(s: str) -> str:
    """Drop trailing colon/comma/paren/period so token-exact lookups in AR_TENS
    etc. still match when boe forgets a space before the delimiter."""
    return re.sub(r"[:;,.)\]\}]+$", "", s)


def _parse_ordinal_base(t: str) -> int | None:
    """Parse the base number 1..99 from an "المادة <ordinal>..." title string.

    Shared helper for both plain and "بعد المائة" (after hundred) variants.
    Order matters: compound forms must be checked before pure-ordinal.
    """
    # Compound tens+units: "الحادية والعشرون" (21..99).
    # Also tolerate a stray space after و (BOE's Income Tax M/1 Art 61 shipped
    # as "المادة الحادية و الستون" — extra whitespace cost us one article).
    m = re.search(r"المادة\s+(\S+)\s+و\s*(\S+)", t)
    if m:
        g1 = _strip_trailing_punct(m.group(1))
        g2 = _strip_trailing_punct(m.group(2))
        if g1 in TEEN_UNITS and g2 in AR_TENS:
            return AR_TENS[g2] + TEEN_UNITS[g1]
    # Teen compound: "الحادية عشرة" (11..19)
    m = re.search(r"المادة\s+(\S+)\s+(عشرة?)", t)
    if m and _strip_trailing_punct(m.group(1)) in TEEN_UNITS:
        return 10 + TEEN_UNITS[_strip_trailing_punct(m.group(1))]
    # Pure tens (with optional trailing punct, no required word boundary)
    for key, val in AR_TENS.items():
        if re.search(rf"المادة\s+{key}(?=[\s:;,.)\]\}}]|$)", t):
            return val
    # Pure ordinal
    for key, val in AR_ORDINALS.items():
        if re.search(rf"المادة\s+{key}(?=[\s:;,.)\]\}}]|$)", t):
            return val
    return None


def parse_article_title(title_ar: str) -> tuple[int | None, str]:
    """Return (article_number_or_None, normalized_title). Covers 1..299."""
    t = re.sub(r"\s+", " ", title_ar.strip())
    # 1. Numeric form: المادة (N), المادة N
    m = re.search(r"المادة\s*(?:\()?\s*(\d{1,4})\s*(?:\))?", t)
    if m:
        return int(m.group(1)), t
    # 2. "المادة المائة" = 100 / "المادة المئتان" = 200 (special cases)
    if re.search(r"المادة\s+المائة(?=[\s:;,.)\]\}]|$)", t):
        return 100, t
    if re.search(r"المادة\s+(المئتان|المائتان|المئتين|المائتين)(?=[\s:;,.)\]\}]|$)", t):
        return 200, t
    # 3. "بعد المائتين" (after two hundreds) → +200 (e.g. 201..299)
    if "بعد المائتين" in t:
        base = _parse_ordinal_base(t)
        if base is not None:
            return 200 + base, t
    # 4. "بعد المائة" (after a hundred) → +100 (e.g. 101..199).
    #    Note: "المادة المائة" (exactly 100) is already handled in #2.
    if "بعد المائة" in t:
        base = _parse_ordinal_base(t)
        if base is not None:
            return 100 + base, t
    # 5. Plain 1..99 with no "بعد المائة" suffix
    base = _parse_ordinal_base(t)
    if base is not None:
        return base, t
    # Unknown form
    return None, t


# NZML-070: BOE popup text uses several spacing styles around the decree
# slash and often inserts a colon after "رقم":
#   "المرسوم الملكي رقم : (م / 113)"    — colon + spaces around slash
#   "المرسوم الملكي رقم (م\xa0/ 52)"    — NBSP between م and /
#   "المرسوم الملكي رقم (م/113)"         — no spaces (older style)
# Pattern tolerates: optional colon, optional parens, any whitespace
# (incl. NBSP U+00A0 since `\s` under Python's default re.UNICODE matches it)
# anywhere between م, /, and the number.
_DECREE_RE = re.compile(r"المرسوم\s+الملكي\s+رقم\s*:?\s*\(?\s*(م\s*/\s*\d+)\s*\)?")
# "\b" after an Arabic letter doesn't match (Arabic letters are word chars), so omit it.
# Date form also sometimes carries a colon and tolerates NBSP in day/month gaps.
_DECREE_DATE_RE = re.compile(r"وتاريخ\s*:?\s*(\d{3,4})\s*/\s*(\d{1,2})\s*/\s*(\d{1,2})")
_EFFECTIVE_RE = re.compile(r"(?:ويعمل\s+بها\s+من\s+تاريخ|ويُعمل\s+بها\s+من\s+تاريخ)\s*:?\s*(\d{3,4})\s*/\s*(\d{1,2})\s*/\s*(\d{1,2})")


# W0.3: Arabic repeal verbs that identify a repealing (as opposed to
# merely amending) amendment popup. If any of these appears in the popup
# text, the amendment is tagged `kind: "repeal"` instead of "amendment".
# Sources: standard Royal-Decree wording across BOE acts (verified on
# Income Tax Law M/70 Chapter 10 repeal, Labor Law multiple arts).
_AR_REPEAL_VERBS = (
    "يلغى",       # "is repealed"
    "تُلغى",     # feminine form
    "تلغى",      # feminine form without tashkil
    "ينسخ",      # "is abrogated"
    "يستعاض عن",  # "is replaced by" (common ZATCA/BOE)
    "ألغيت",      # past tense
    "أُلغيت",     # past tense with tashkil
    "ملغاة",      # "revoked" status
)


def _classify_amendment_kind(text_ar: str) -> str:
    """Return "repeal" if the popup text uses repealing language, else "amendment"."""
    if not text_ar:
        return "amendment"
    for verb in _AR_REPEAL_VERBS:
        if verb in text_ar:
            return "repeal"
    return "amendment"


def parse_amendment_text(text_ar: str) -> dict:
    """Pick decree + Hijri dates out of a popup body paragraph."""
    out = {
        "decree": None,
        "decree_date_hijri": None,
        "effective_date_hijri": None,
    }
    m = _DECREE_RE.search(text_ar)
    if m:
        # Normalise "م / 113" / "م\xa0/113" → "م/113" so the registry
        # and renderer see a stable canonical form.
        decree = m.group(1)
        decree = decree.replace("\xa0", "").replace(" ", "")
        out["decree"] = decree
    m = _DECREE_DATE_RE.search(text_ar)
    if m:
        out["decree_date_hijri"] = f"{m.group(1)}/{int(m.group(2)):02d}/{int(m.group(3)):02d}"
    m = _EFFECTIVE_RE.search(text_ar)
    if m:
        out["effective_date_hijri"] = f"{m.group(1)}/{int(m.group(2)):02d}/{int(m.group(3)):02d}"
    return out


def parse_act(html_path: pathlib.Path, act_id: str, act_meta: dict) -> dict:
    with html_path.open(encoding="utf-8") as f:
        soup = BeautifulSoup(f.read(), "lxml")

    articles_out: list[dict] = []
    skipped = 0
    seen_numbers: set[int] = set()

    for art_div in soup.select("div.article_item"):
        classes = art_div.get("class", [])
        if "article_item_popup" in classes:
            # Skip nested popup wrappers which some builds also tag as article_item.
            continue
        # First try the "المادة" h3 (boe sometimes wraps Article 1 together with a
        # preceding chapter heading in the same article_item div, so the first h3
        # is a chapter title and the second is the actual article).
        title_ar = ""
        number = None
        for h3 in art_div.find_all("h3"):
            text = h3.get_text(" ", strip=True)
            if "المادة" in text:
                title_ar = text
                number, _ = parse_article_title(text)
                if number is not None:
                    break
        if not title_ar:
            # fallback to first h3 (will almost certainly yield number=None below)
            h3 = art_div.find("h3")
            title_ar = h3.get_text(" ", strip=True) if h3 else ""
            number, _ = parse_article_title(title_ar)
        title_norm = re.sub(r"\s+", " ", title_ar.strip())
        if number is None:
            skipped += 1
            continue
        if number in seen_numbers:
            # Later occurrences are usually popup echoes; keep first.
            continue
        seen_numbers.add(number)

        status = "current"
        if "revoked-article" in classes:
            status = "revoked"
        elif "changed-article" in classes:
            status = "amended"

        # Body: all HTMLContainer text under this article_item that is NOT inside
        # a popup-list. We clone and drop popup-lists first.
        clone = BeautifulSoup(str(art_div), "lxml")
        for pop in clone.select("div.popup-list"):
            pop.decompose()
        body_html_divs = clone.select("div.HTMLContainer")
        body_ar = "\n".join(
            d.get_text("\n", strip=True) for d in body_html_divs
        ).strip()

        # Amendments: find the sibling popup-list via data-articleid on the anchor
        amendments: list[dict] = []
        anc = art_div.select_one("a.ancArticlePrevVersions[data-articleid]")
        if anc:
            aid = anc.get("data-articleid")
            # GUID class names start with digits → invalid CSS. Match via class list instead.
            popup_wrap = soup.find(
                "div",
                class_=lambda cl: cl and aid in cl and "popup-list" in cl,
            )
            if popup_wrap:
                for i, popup in enumerate(popup_wrap.select("div.article_item_popup"), 1):
                    htmlc = popup.select_one("div.HTMLContainer")
                    text_ar = htmlc.get_text(" ", strip=True) if htmlc else ""
                    viewer_a = popup.select_one("a[href*='Viewer']")
                    viewer_url = viewer_a.get("href") if viewer_a else None
                    meta = parse_amendment_text(text_ar)
                    amendments.append({
                        # W0.1 unified amendment schema (source_kind + kind).
                        # source_kind: "boe_popup" | "zatca_diff" | "manual_registry"
                        # kind:        "amendment" | "repeal"
                        "source_kind": "boe_popup",
                        "kind": _classify_amendment_kind(text_ar),
                        "sequence": i,
                        "decree": meta["decree"],
                        "decree_date_hijri": meta["decree_date_hijri"],
                        "effective_date_hijri": meta["effective_date_hijri"],
                        "text_ar": text_ar,
                        "viewer_pdf_url": viewer_url,
                    })

        articles_out.append({
            "number": number,
            "slug": f"article-{number}",
            "title_ar": title_norm,
            "status": status,
            "body_ar": body_ar,
            "amendments": amendments,
        })

    articles_out.sort(key=lambda a: a["number"])
    out = {
        "schema_version": 1,
        "act": {
            "id": act_id,
            "boe_guid": act_meta.get("boe_guid"),
            "title_ar": act_meta.get("title_ar"),
            "title_en": act_meta.get("title_en"),
            "royal_decree": act_meta.get("royal_decree"),
            "decree_date_hijri": act_meta.get("decree_date_hijri"),
            "snapshot_date": act_meta.get("snapshot_date") or date.today().isoformat(),
            "source_url": act_meta.get("source_url"),
            "pdf_sha256": act_meta.get("pdf_sha256"),
            "n_articles": len(articles_out),
        },
        "articles": articles_out,
        "_parse_stats": {
            "article_item_divs_total": len(soup.select("div.article_item")),
            "parsed_articles": len(articles_out),
            "skipped_unknown_number": skipped,
            "amended_articles": sum(1 for a in articles_out if a["amendments"]),
            "revoked_articles": sum(1 for a in articles_out if a["status"] == "revoked"),
            "total_amendment_entries": sum(len(a["amendments"]) for a in articles_out),
        },
    }
    return out


LABOR_LAW_META = {
    "boe_guid": "08381293-6388-48e2-8ad2-a9a700f2aa94",
    "title_ar": "نظام العمل",
    "title_en": "Labor Law",
    "royal_decree": "M/51",
    "decree_date_hijri": "1426/08/23",
    "snapshot_date": "2026-12-22",
    "source_url": "https://laws.boe.gov.sa/BoeLaws/Laws/LawDetails/08381293-6388-48e2-8ad2-a9a700f2aa94/1",
}

# 2026-12-22 expansion wave (owner-approved despite Fable+Neon triangulation).
# Additional boe archives with amendment data. commercial-court (210 amendments,
# 846 articles) intentionally deferred to a future wave.
BOE_ACTS_META = {
    "sa-labor-law": LABOR_LAW_META,
    "sa-income-tax-law-boe": {
        "boe_guid": "",  # filled after locating via search
        "slug": "income-tax-law",
        "title_ar": "نظام ضريبة الدخل",
        "title_en": "Income Tax Law (boe snapshot)",
        "royal_decree": "M/1",
        "decree_date_hijri": "1425/01/15",
        "snapshot_date": "2026-12-22",
        "source_url": "https://laws.boe.gov.sa/",
    },
    "sa-pdpl": {
        "boe_guid": "",
        "slug": "personal-data-protection",
        "title_ar": "نظام حماية البيانات الشخصية",
        "title_en": "Personal Data Protection Law",
        "royal_decree": "M/19",
        "decree_date_hijri": "1443/09/09",
        "snapshot_date": "2026-12-22",
        "source_url": "https://laws.boe.gov.sa/",
    },
    "sa-arbitration-law": {
        "boe_guid": "",
        "slug": "arbitration-law",
        "title_ar": "نظام التحكيم",
        "title_en": "Arbitration Law",
        "royal_decree": "M/34",
        "decree_date_hijri": "1433/05/24",
        "snapshot_date": "2026-12-22",
        "source_url": "https://laws.boe.gov.sa/",
    },
    "sa-bankruptcy-law": {
        "boe_guid": "",
        "slug": "bankruptcy-law",
        "title_ar": "نظام الإفلاس",
        "title_en": "Bankruptcy Law",
        "royal_decree": "M/50",
        "decree_date_hijri": "1439/05/28",
        "snapshot_date": "2026-12-22",
        "source_url": "https://laws.boe.gov.sa/",
    },
}


PER_ACT_META = {
    "sa-labor-law": LABOR_LAW_META,
    "sa-pdpl": {
        "title_ar": "نظام حماية البيانات الشخصية",
        "title_en": "Personal Data Protection Law",
        "royal_decree": "M/19",
        "decree_date_hijri": "1443/02/09",
        "snapshot_date": "2026-12-22",
        "source_url": "https://laws.boe.gov.sa/",
    },
    "sa-arbitration-law": {
        "title_ar": "نظام التحكيم",
        "title_en": "Arbitration Law",
        "royal_decree": "M/34",
        "decree_date_hijri": "1433/05/24",
        "snapshot_date": "2026-12-22",
        "source_url": "https://laws.boe.gov.sa/",
    },
    "sa-bankruptcy-law": {
        "title_ar": "نظام الإفلاس",
        "title_en": "Bankruptcy Law",
        "royal_decree": "M/50",
        "decree_date_hijri": "1439/05/28",
        "snapshot_date": "2026-12-22",
        "source_url": "https://laws.boe.gov.sa/",
    },
    "sa-commercial-court-law": {
        "title_ar": "نظام المحاكم التجارية",
        "title_en": "Law of Commercial Courts",
        "royal_decree": "M/93",
        "decree_date_hijri": "1441/08/15",
        "snapshot_date": "2026-12-23",
        "source_url": "https://laws.boe.gov.sa/",
    },
    # NZML-063b: Implementing Regulations. IRs are issued by Ministerial
    # Resolution (CoM Decision / Minister Order), NOT by Royal Decree —
    # the royal_decree field below carries the PARENT Law's decree
    # number for cross-reference, not this IR's own issuing instrument.
    "sa-arbitration-ir": {
        "title_ar": "اللائحة التنفيذية لنظام التحكيم",
        "title_en": "Implementing Regulation of the Arbitration Law",
        "royal_decree": "M/34",   # parent law decree
        "decree_date_hijri": "1433/05/24",
        "snapshot_date": "2026-12-23",
        "source_url": "https://laws.boe.gov.sa/",
        "parent_law_id": "sa-arbitration-law",
    },
    "sa-bankruptcy-ir": {
        "title_ar": "اللائحة التنفيذية لنظام الإفلاس",
        "title_en": "Implementing Regulations of the Bankruptcy Law",
        "royal_decree": "M/50",   # parent law decree
        "decree_date_hijri": "1439/05/28",
        "snapshot_date": "2026-12-23",
        "source_url": "https://laws.boe.gov.sa/",
        "parent_law_id": "sa-bankruptcy-law",
    },
    # W0.2 / NZML-068: income-tax-law-boe was previously falling through to
    # LABOR_LAW_META, writing Labor-Law metadata on top of an Income-Tax body.
    "sa-income-tax-law-boe": {
        "boe_guid": "23576008-1ce4-4685-ac3e-a9a700f2cb02",
        "title_ar": "نظام ضريبة الدخل",
        "title_en": "Income Tax Law (BOE snapshot)",
        "royal_decree": "M/1",
        "decree_date_hijri": "1425/01/15",
        "snapshot_date": "2026-12-23",
        "source_url": "https://laws.boe.gov.sa/BoeLaws/Laws/LawDetails/23576008-1ce4-4685-ac3e-a9a700f2cb02/1",
    },
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", default=str(ROOT / "data" / "raw" / "boe" / "labor-law" / "ar.html"))
    ap.add_argument("--act-id", default="sa-labor-law")
    ap.add_argument("--out", default=str(ROOT / "data" / "extracted" / "boe-labor-law.json"))
    args = ap.parse_args()

    html_path = pathlib.Path(args.html)
    if not html_path.exists():
        print(f"missing {html_path}", file=sys.stderr)
        return 2

    # Fail-closed: previously defaulting to LABOR_LAW_META caused Income-Tax-Law
    # to ship with Labor-Law metadata (header mislabel discovered in W0.2).
    if args.act_id not in PER_ACT_META:
        print(
            f"ERROR: act_id {args.act_id!r} is not registered in PER_ACT_META. "
            "Add it (boe_guid, title_ar/en, royal_decree, decree_date_hijri, "
            "snapshot_date, source_url) before running the parser.",
            file=sys.stderr,
        )
        return 2
    meta = PER_ACT_META[args.act_id]
    data = parse_act(html_path, args.act_id, meta)
    out_path = pathlib.Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    print(f"wrote {out_path}")
    print("stats:", json.dumps(data["_parse_stats"], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
