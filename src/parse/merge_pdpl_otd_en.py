"""Parse SDAIA PDPL English PDF (OTD V2 April 2023) into per-article EN bodies
and merge into data/extracted/boe-personal-data-protection.json.

Input:  data/raw/otd/pdpl/sdaia-pdpl-en-v2.pdf  (SDAIA cached OTD)
Output: data/extracted/boe-personal-data-protection.json (updated in place)

Gate: must find exactly 43 articles (matches our AR count). Otherwise abort.
Article 1 boundary rule: text between "Article N" and "Article N+1" markers
(or EOF for the last one). Preamble (everything before "Article 1") is dropped.
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
PDF = ROOT / "data" / "raw" / "otd" / "pdpl" / "sdaia-pdpl-en-v2.pdf"
TARGET = ROOT / "data" / "extracted" / "boe-personal-data-protection.json"
EXPECTED_ARTICLE_COUNT = 43


def pdf_to_text(pdf: pathlib.Path) -> str:
    out = subprocess.run(
        ["pdftotext", "-layout", str(pdf), "-"],
        check=True, capture_output=True, text=True,
    )
    return out.stdout


ARTICLE_HEADER_RE = re.compile(r"^\s*Article\s+(\d{1,3})\s*$", re.MULTILINE)


def split_into_articles(text: str) -> dict[int, str]:
    """Return {article_number: body_en_text} by splitting on 'Article N' headers."""
    matches = list(ARTICLE_HEADER_RE.finditer(text))
    if not matches:
        return {}
    out: dict[int, str] = {}
    for i, m in enumerate(matches):
        n = int(m.group(1))
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        # Clean up: collapse multiple blank lines, strip trailing/leading noise.
        body = re.sub(r"\n{3,}", "\n\n", body)
        # Remove running headers/footers that repeat on each page.
        body = re.sub(r"^\s*Personal Data Protection Law\s*$\n?", "", body, flags=re.MULTILINE)
        body = body.strip()
        if n in out and len(out[n]) > len(body):
            # If "Article 1" appears twice (e.g. in a preamble index), keep
            # the longer one (the actual article body).
            continue
        out[n] = body
    return out


def main() -> int:
    if not PDF.exists():
        print(f"ERROR: PDF not found at {PDF}")
        return 1
    text = pdf_to_text(PDF)
    arts = split_into_articles(text)
    print(f"Parsed {len(arts)} articles from PDF.")
    found_nums = sorted(arts.keys())
    print(f"  Range: {min(found_nums)}..{max(found_nums)}; count {len(found_nums)}")
    if len(arts) != EXPECTED_ARTICLE_COUNT:
        print(f"ERROR: expected {EXPECTED_ARTICLE_COUNT} articles, got {len(arts)}.")
        print(f"       Range found: {min(found_nums)}..{max(found_nums)}")
        print(f"       Missing numbers: {[n for n in range(1, EXPECTED_ARTICLE_COUNT + 1) if n not in arts]}")
        return 2
    missing = [n for n in range(1, EXPECTED_ARTICLE_COUNT + 1) if n not in arts]
    if missing:
        print(f"ERROR: missing article numbers: {missing}")
        return 3
    # Sanity-check a known article: Art 1 definitions should contain "Personal Data" keyword
    if "Personal Data" not in arts[1]:
        print(f"ERROR: Art 1 body does not contain 'Personal Data' keyword. First 200 chars: {arts[1][:200]!r}")
        return 4
    # Art 43 should be the entry-into-force clause ("180 days" per AR side)
    if "180" not in arts[43] and "effect" not in arts[43].lower() and "Gazette" not in arts[43]:
        print(f"WARN: Art 43 does not look like entry-into-force clause: {arts[43][:200]!r}")

    # Merge into target JSON
    data = json.loads(TARGET.read_text())
    merged = 0
    overwrote = 0
    for art in data["articles"]:
        n = art["number"]
        if n in arts:
            new_body = arts[n]
            old_body = (art.get("body_en") or "").strip()
            if old_body and old_body != new_body:
                overwrote += 1
            art["body_en"] = new_body
            art["body_en_source"] = {
                "publisher": "SDAIA",
                "document": "Personal Data Protection Law — English V2 (reviewed April 2023)",
                "url": "https://sdaia.gov.sa/en/SDAIA/about/Documents/Personal%20Data%20English%20V2-23April2023-%20Reviewed-.pdf",
                "translation_authority": "Bureau of Experts, Official Translation Department (BoE OTD)",
                "note": "Unofficial translation. Arabic original is authoritative.",
            }
            merged += 1
    TARGET.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    print(f"\nMerged {merged}/{len(data['articles'])} EN bodies. {overwrote} overwrote non-empty.")
    print(f"Updated: {TARGET.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
