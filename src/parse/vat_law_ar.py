"""Parse vision-extracted AR per-page txt files into structured articles for VAT Law M/113.

Input: /tmp/vatlaw-pages/p-NN.ar.txt  (pages 1-16 from pdftoppm + Claude vision)
Output: /home/rumen/projects/nizamlex/data/extracted/vat-law-m113.json

Structure: list of articles with chapter, article_number (int), ordinal_ar (as in PDF),
body_ar, and raw page provenance.
"""
import json
import re
from pathlib import Path

PAGES_DIR = Path("/tmp/vatlaw-pages")
OUT = Path(__file__).resolve().parents[2] / "data" / "extracted" / "vat-law-m113.json"

ORDINAL_AR = {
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

CHAPTER_RE = re.compile(r"الفصل\s+([^\s:]+(?:\s+عشر)?)\s*:\s*(.+)")
ARTICLE_RE = re.compile(r"المادة\s+(" + "|".join(re.escape(k) for k in ORDINAL_AR) + r")\s*:")


def parse() -> list[dict]:
    # Concatenate pages 2-15 (cover + back cover excluded) with provenance
    full = []
    for p in sorted(PAGES_DIR.glob("p-*.ar.txt")):
        page_num = int(p.stem.split("-")[1].split(".")[0])
        if page_num in (1, 16):  # cover + back cover
            continue
        text = p.read_text()
        full.append((page_num, text))

    # Build a single stream with page markers (for later provenance)
    combined = ""
    page_marks: list[tuple[int, int]] = []  # (offset, page_num)
    for page_num, text in full:
        page_marks.append((len(combined), page_num))
        combined += text + "\n"

    # Find all article boundaries
    matches = list(ARTICLE_RE.finditer(combined))
    if not matches:
        raise RuntimeError("No articles found; check extraction")

    articles: list[dict] = []
    current_chapter_num: str | None = None
    current_chapter_title: str | None = None
    for i, m in enumerate(matches):
        ordinal = m.group(1)
        number = ORDINAL_AR[ordinal]
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(combined)
        body = combined[start:end].strip()

        # Pull any chapter heading that appears INSIDE the body — that heading belongs
        # to the NEXT article (chapters sit between articles). Strip it from body and
        # stash to apply to next article.
        trailing_chapter: tuple[str, str] | None = None
        chapter_in_body = CHAPTER_RE.search(body)
        if chapter_in_body and chapter_in_body.start() < len(body) - 50:
            # Chapter heading found — split body there
            trailing_chapter = (chapter_in_body.group(1), chapter_in_body.group(2).strip())
            body = body[: chapter_in_body.start()].strip()

        # Handle chapter FOUND ABOVE this article (looking back in the preceding text)
        preceding_start = matches[i - 1].end() if i > 0 else 0
        preceding = combined[preceding_start : m.start()]
        chap_above = CHAPTER_RE.search(preceding)
        if chap_above:
            current_chapter_num = chap_above.group(1)
            current_chapter_title = chap_above.group(2).strip()

        # Determine which page this article starts on
        page_of_start = 2
        for offset, pn in page_marks:
            if offset <= m.start():
                page_of_start = pn

        articles.append({
            "article_number": number,
            "ordinal_ar": ordinal,
            "title_ar": f"المادة {ordinal}",
            "body_ar": body,
            "chapter_ordinal_ar": current_chapter_num,
            "chapter_title_ar": current_chapter_title,
            "page_source": page_of_start,
        })

        if trailing_chapter:
            current_chapter_num, current_chapter_title = trailing_chapter

    return articles


def main():
    articles = parse()
    print(f"parsed {len(articles)} articles")
    missing = [n for n in range(1, 54) if n not in [a["article_number"] for a in articles]]
    if missing:
        print(f"MISSING article numbers: {missing}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(articles, ensure_ascii=False, indent=2))
    print(f"wrote {OUT}")
    print(f"first article preview:")
    print(f"  #{articles[0]['article_number']} ({articles[0]['ordinal_ar']}) chapter={articles[0]['chapter_ordinal_ar']}: {articles[0]['chapter_title_ar']}")
    print(f"  body ({len(articles[0]['body_ar'])} chars): {articles[0]['body_ar'][:150]}...")


if __name__ == "__main__":
    main()
