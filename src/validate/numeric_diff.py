"""Numeric-diff: compare numbers in vision-extracted AR vs pdftotext -layout AR.

Vision models can silently substitute digits (rates/penalties/dates) while staying fluent.
pdftotext may be BiDi-broken, but digits survive the BiDi mangle intact. So numbers extracted
from pdftotext are a GROUND TRUTH set that vision output must match.

Per-article workflow:
  1. Extract vision AR body from enriched.json
  2. Extract pdftotext -layout output for the same article range
  3. Pull all Arabic-Indic (٠-٩) + Western (0-9) numbers from both
  4. Compare as multisets; flag misses or extras

Output: data/validated/vat-law-m113.numeric-diff.json with per-article verdict.

Usage: python3 src/validate/numeric_diff.py
"""
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENRICHED = ROOT / "data" / "extracted" / "vat-law-m113.enriched.json"
PDF = Path("/home/rumen/projects/sa-tax-ref/data/raw/zatca/vat_law_ar.pdf")
OUT = ROOT / "data" / "validated" / "vat-law-m113.numeric-diff.json"

# Normalize Arabic-Indic digits to Western for comparison
AR_TO_WESTERN = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

# Match decimals, percentages, integers (allow Western/Arabic commas and U+066B as thousands sep)
NUM_RE = re.compile(r"\d+(?:[.,،٫]\d+)*")


# ZATCA prints footnote marks "(1)" and "(2)" after the last word of these articles. They are not part of the text.
FOOTNOTE_MARKS = {2: Counter(["1"]), 49: Counter(["2"])}


# Normalize minor variations
def normalize_number(s: str) -> str:
    # Treat commas / Arabic thousands sep (U+060C, U+066B followed by 3 digits) as thousands sep
    s = re.sub(r"[,،٫](?=\d{3}(?:\D|$))", "", s)
    s = s.replace(",", "").replace("،", "").replace("٫", ".").rstrip(".")
    # Trailing zeros after decimal: "15.00" == "15"
    if "." in s:
        head, _, tail = s.partition(".")
        tail = tail.rstrip("0")
        s = head if not tail else f"{head}.{tail}"
    return s


def pull_numbers(text: str) -> Counter:
    """Return multiset of numbers found in text, normalized."""
    text = text.translate(AR_TO_WESTERN)
    nums = NUM_RE.findall(text)
    return Counter(normalize_number(n) for n in nums)


def pdftotext_full() -> str:
    """Run pdftotext -layout once for the whole PDF."""
    r = subprocess.run(
        ["pdftotext", "-layout", str(PDF), "-"],
        capture_output=True, text=True, check=True,
    )
    return r.stdout


# Arabic ordinals used to find article boundaries in pdftotext output
ORDINALS_AR = {
    "الأولى": 1, "الثانية": 2, "الثالثة": 3, "الرابعة": 4, "الخامسة": 5,
    "السادسة": 6, "السابعة": 7, "الثامنة": 8, "التاسعة": 9, "العاشرة": 10,
    "الحادية عشرة": 11, "الثانية عشرة": 12, "الثالثة عشرة": 13, "الرابعة عشرة": 14,
    "الخامسة عشرة": 15, "السادسة عشرة": 16, "السابعة عشرة": 17, "الثامنة عشرة": 18,
    "التاسعة عشرة": 19, "العشرون": 20,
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
}
ARTICLE_RE = re.compile(r"المادة\s+(" + "|".join(re.escape(k) for k in ORDINALS_AR) + r")\s*:")


def strip_bidi(text: str) -> str:
    """Strip BiDi control chars that pdftotext inserts around RTL spans."""
    return re.sub(r"[\u200e\u200f\u061c\u202a-\u202e\u2066-\u2069]", "", text)


def normalize_pdf_headers(text: str) -> str:
    """Fix pdftotext lam-alif reversals in Arabic ordinals and strip page-number footers."""
    pages = text.split("\x0c")
    cleaned_pages = []
    for page in pages:
        lines = page.splitlines()
        # Strip trailing empty lines and standalone page number footer
        while lines and not lines[-1].strip():
            lines.pop()
        if lines and re.fullmatch(r"\s*[\d٠-٩]+\s*", lines[-1]):
            lines.pop()
        # Strip ZATCA editorial amendment footnotes at bottom of pages (stored separately from article body)
        cut = None
        for idx, ln in enumerate(lines):
            if re.search(r"عدلت هذه المادة بموجب", ln):
                cut = idx
                break
        if cut is not None:
            lines = lines[:cut]
        cleaned_pages.append("\n".join(lines))
    joined = "\n".join(cleaned_pages)
    # Fix common pdftotext lam-alif reversals affecting Arabic ordinals (1, 30-49)
    for bad, good in (
        ("األ", "الأ"),
        ("اإل", "الإ"),
        ("اآل", "الآ"),
        ("الثالثون", "الثلاثون"),
    ):
        joined = joined.replace(bad, good)
    return joined


def split_pdftotext_by_article(pdftotext_out: str) -> dict[int, str]:
    """Return {article_number: raw text body} by slicing pdftotext output at article headers."""
    clean = normalize_pdf_headers(strip_bidi(pdftotext_out))
    matches = list(ARTICLE_RE.finditer(clean))
    bodies: dict[int, str] = {}
    for i, m in enumerate(matches):
        ordinal = m.group(1)
        number = ORDINALS_AR[ordinal]
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(clean)
        bodies[number] = clean[start:end]
    return bodies


def main():
    enriched = json.loads(ENRICHED.read_text())
    articles = enriched["articles"]
    print(f"loading pdftotext -layout on {PDF.name} ...")
    pdftotext_out = pdftotext_full()
    pdf_bodies = split_pdftotext_by_article(pdftotext_out)
    print(f"pdftotext parsed {len(pdf_bodies)} articles")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    results = []
    flagged_count = 0
    for art in articles:
        n = art["article_number"]
        vision_nums = pull_numbers(art["body_ar"])
        pdftxt_body = pdf_bodies.get(n, "")
        pdftxt_nums = pull_numbers(pdftxt_body) - FOOTNOTE_MARKS.get(n, Counter())

        # Differences (symmetric)
        only_vision = vision_nums - pdftxt_nums
        only_pdftxt = pdftxt_nums - vision_nums

        flagged = bool(only_vision) or bool(only_pdftxt)
        if flagged:
            flagged_count += 1

        results.append({
            "article": n,
            "vision_numbers": sorted(vision_nums.elements()),
            "pdftotext_numbers": sorted(pdftxt_nums.elements()),
            "only_in_vision": sorted(only_vision.elements()),
            "only_in_pdftotext": sorted(only_pdftxt.elements()),
            "flagged": flagged,
        })

    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2))

    print(f"\n{'=' * 60}")
    print(f"Articles total: {len(articles)}")
    print(f"Flagged: {flagged_count}")
    print(f"Clean: {len(articles) - flagged_count}")
    print(f"{'=' * 60}")
    if flagged_count:
        print("\nFlagged articles (numbers that disagree):")
        for r in results:
            if r["flagged"]:
                print(f"  art {r['article']:>2}:")
                if r["only_in_vision"]:
                    print(f"    vision has (not in pdftotext): {r['only_in_vision']}")
                if r["only_in_pdftotext"]:
                    print(f"    pdftotext has (not in vision): {r['only_in_pdftotext']}")
    else:
        print("\nALL CLEAN — vision numbers match pdftotext for all 53 articles.")
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
