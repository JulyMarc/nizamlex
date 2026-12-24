"""Parse the VAT Implementing Regulations, tenth edition (April 2025), into articles.

The official ZATCA PDF has a text layer, but words are stored in visual order.
This module rebuilds lines from word coordinates (`pdftotext -bbox`):
  - footnotes and footnote markers are recognised by their smaller type;
  - paragraphs by the numbering, the gap between lines, or a line that starts
    further right than the item above it (a closing sentence for all items).
Pages 7-83 hold the regulations; the amendment annex starts on page 84.

The page transcription in sa-tax-ref is only used as an independent check: it
paraphrases some sentences and drops others, so it must not be a text source.
"""
import hashlib
import html
import re
import subprocess
import unicodedata
from pathlib import Path

PDF = Path("/home/rumen/projects/sa-tax-ref/data/raw/zatca/vat_ir_ar.pdf")
PDF_SHA256 = "6edf0cb12d4b0736fd534f1e68074a19e6cce49cc8354c706aac6a27f22dc5d8"
FIRST_PAGE, LAST_PAGE = 7, 83

KEYS = ([str(n) for n in range(1, 33)] + ["32bis"] + [str(n) for n in range(33, 37)]
        + ["36bis", "36bis2"] + [str(n) for n in range(37, 80)])

BODY_MIN_HEIGHT = 13    # body type is ~19.5 pt high (some dashes 13.5), markers ~11, footnotes ~10
FOOTER_TOP = 750        # page number
PARAGRAPH_GAP = 24      # normal line pitch is ~21
MARKS = "\u064b-\u0652\u0670"
WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>')
HEADING = re.compile(r"^المادة\s+([^:]{3,40}?)\s*:\s*(.*)$|^المادة\s+(السادسة والثلاثون\s*[()]\s*مكرر\s*[()])$")
CHAPTER = re.compile(r"^الفصل\s+[^:]{3,20}:")
NUMBER_ITEM = re.compile(r"^(\d{1,2})\s*-\s*")
LETTER_ITEM = re.compile(r"^(هـ|[أ-ي])\s*[()]\s*")
DIGIT_ITEM = re.compile(r"^(\d{1,2})\s*[.)(]\s+(?=[ء-ي])")
BULLET = re.compile(r"^-\s*(?=[ء-ي])")

# Spaces the PDF puts inside a word or omits between words. Only spaces change.
SPACING = [(a, a.replace(" ", "")) for a in (
    "التعر يفات", "التس جيل", "تور يدات", "التور يدات", "ن طاق", "ا لاتصالات", "الس ادسة", "والع شرون",
    "ا لمادة", "والأر بعون", "ضري بة", "الإ قرارات", "ذُ كر", "تكوّ ن")] + [(a.replace("|", ""), a.replace("|", " ")) for a in (
    "هذه|المادة", "باستغلال|الحقوق", "السوقية|العادلة", "أو|الخدمات", "في|النظام", "في|المجموعة",
    "وسائل|النقل", "وقف|التوريد", "الضريبية|الخاصة", "على|الشخص", "الربح|المحسوب", "المتطلبات|الواردة",
    "التقويمية|التي", "الضريبة|المتكبدة", "الفقرة|الأولى", "الرأسمالي|المحدد", "تتضمن|الفاتورة",
    "المعلومات|المطلوبة", "توريدات|السلع", "السنة|التقويمية", "الشخص|الخاضع", "والوثائق|المحاسبية",
    "عن|القرار", "فيها|الهيئة", "مبلغ|الضريبة", "المادة|الرابعة", "لبعض|الفئات", "الحكومات|الأجنبية",
    "استرداد|الضريبة", "طلبات|الاسترداد")] + [("الإشعاراتا لدائنة", "الإشعارات الدائنة")]

# Titles that wrap onto a second line (that line would otherwise open the body).
WRAPPED_TITLES = {"5": "المملكة", "32bis": "بتعليق الضريبة"}

# Fractions are laid out in two dimensions; written here on one line, checked by eye.
FORMULAS = {
    "45": ("معدل الضريبة\nالضريبة = المقابل × (100 % + معدل\nالضريبة (",
           "الضريبة = المقابل × [معدل الضريبة ÷ (100% + معدل الضريبة)]"),
    "52": ("الخصم المبدئي لضريبة المدخلات\nفترة التعديل\n",
           "الخصم المبدئي لضريبة المدخلات ÷ فترة التعديل\n"),
    "52/8": ("العمر الافتراضي (قيمة شراء أصل رأس المال × نسبة الخصم المبدئي لضريبة المدخلات ×) المتبقي فترة التعديل",
             "(قيمة شراء أصل رأس المال × نسبة الخصم المبدئي لضريبة المدخلات × (العمر الافتراضي المتبقي ÷ فترة التعديل))"),
}


def logical(raw: str) -> str:
    """Visual-order PDF word -> logical order. Reverse before NFKC so ligatures survive."""
    raw = re.sub("[\u200e\u200f\u202a-\u202e\u2066-\u2069]", "", raw)
    if re.search(r"[\u0600-\u06ff\ufb50-\ufeff]", raw):
        raw = raw[::-1]
        raw = re.sub(r"[\d.,/%]*\d[\d.,/%]*", lambda m: m.group()[::-1], raw)
    # The PDF mixes in Persian yeh and kaf, which break Arabic text search.
    raw = unicodedata.normalize("NFKC", raw).replace("علی", "على")  # final letter is alef maqsura here
    return raw.translate({0x640: None, 0x6CC: "ي", 0x6A9: "ك"})


def page_lines(page: int) -> list[tuple[float, float, str]]:
    """Return [(top, right edge, text)] for the body lines of a page, in reading order."""
    out = subprocess.run(["pdftotext", "-bbox", "-f", str(page), "-l", str(page), str(PDF), "-"],
                         capture_output=True, text=True, check=True).stdout
    words, marks = [], []
    for x0, y0, x1, y1, raw in WORD.findall(out):
        x0, y0, x1, y1 = map(float, (x0, y0, x1, y1))
        if y1 - y0 < BODY_MIN_HEIGHT or y0 > FOOTER_TOP:
            continue
        text = logical(html.unescape(raw))
        if re.fullmatch(rf"\s*[{MARKS}]+", text):
            marks.append((x0, y0, text.strip()))
        elif text.strip():
            words.append([x0, y0, x1, text.strip()])
    rows: list[list] = []
    for w in sorted(words, key=lambda w: w[1]):
        if rows and w[1] - rows[-1][0][1] < 8:
            rows[-1].append(w)
        else:
            rows.append([w])
    lines = []
    for row in rows:
        row.sort(key=lambda w: -w[2])
        joined: list[list] = []
        for w in row:
            stray_alef = re.match(r"ا(?![ء-ي])", w[3])
            if joined and re.search(rf"[ء-ي{MARKS}]$", joined[-1][3]) and re.match(r"[ء-ي]", w[3]) \
                    and (joined[-1][0] - w[2] < 1.0 or stray_alef):
                joined[-1][0], joined[-1][3] = w[0], joined[-1][3] + w[3]
            else:
                joined.append(list(w))
        for x, y, mark in marks:
            if not -6 < y - row[0][1] < 8:
                continue
            host = min(joined, key=lambda w: max(w[0] - x, x - w[2], 0))
            word = host[3]
            tail = re.search(r"ا[^ء-ي]*$", word)
            # Only tanwin has a certain place; other loose vowel signs are optional and dropped.
            if mark == "\u064b":
                at = tail.start() if tail else re.search(r"[^ء-ي]*$", word).start()
                host[3] = word[:at] + mark + word[at:]
        line = " ".join(w[3] for w in joined)
        for wrong, right in SPACING:
            line = re.sub(rf"(?<![ء-ي]){wrong}(?![ء-ي])", right, line)
        lines.append((row[0][1], row[0][2], line))
    return lines


def tidy(text: str) -> str:
    """Fix spacing around punctuation and give parentheses their logical direction."""
    text = re.sub(r"\s+", " ", text).strip()
    prefix = ""
    m = LETTER_ITEM.match(text)
    sub_number = re.match(r"(\d{1,2})\s*[()]\s*(?=[ء-ي])", text)
    if sub_number:
        prefix, text = sub_number[1] + ") ", text[sub_number.end():]
    elif m:
        prefix, text = ("هـ" if m[1] in ("ه", "هـ") else m[1]) + ") ", text[m.end():]
    out, is_open = [], False
    for ch in text:
        if ch in "()":
            is_open = not is_open
            ch = "(" if is_open else ")"
        out.append(ch)
    text = "".join(out)
    text = re.sub(r"(\d+) ?/ ?(\d+) ?/ ?(1[34]\d\d) ?ه(?=\W|$)", r"\3/\2/\1هـ", text)
    text = re.sub(r"\b((?:19|20)\d\d) م(?![ء-ي])", r"\1م", text)
    text = re.sub(r"\s*[;؛]\s*", "؛ ", text)
    text = re.sub(r"(?<![ء-ي])و (?=[ء-ي])", "و", text)
    text = re.sub(r"\(\s+", "(", text)
    text = re.sub(r"\s+\)", ")", text)
    text = re.sub(r"(?<=[^\s(])\(", " (", text)
    text = re.sub(r"\)(?=[ء-ي\d])", ") ", text)
    text = re.sub(r"\((\d+)\)\s*%", r"(\1%)", text)
    text = re.sub(r"\(%\s*([\d.]+)\)|\(([\d.]+)\s*%\)", lambda m: f"({m[1] or m[2]}%)", text)
    text = re.sub(r"\s+([،؛:.])", r"\1", text)
    text = re.sub(r"([،؛:])(?=[^\s\d])", r"\1 ", text)
    text = re.sub(r"\.( ?\.)+", ".", text)
    text = re.sub(r"\.\)$", ").", text)
    return prefix + re.sub(r" {2,}", " ", text).strip()


def ended(art: dict) -> bool:
    return bool(art["paras"]) and art["paras"][-1].rstrip(" ()").endswith((".", ":"))


def parse() -> dict[str, dict]:
    """Return {article key: {ordinal, title, body, pages}}."""
    if hashlib.sha256(PDF.read_bytes()).hexdigest() != PDF_SHA256:
        raise ValueError("source PDF changed; review the new edition first")
    articles: list[dict] = []
    margin, last_sub = None, 0  # right edge of continuation lines; last number of a sub-list
    for page in range(FIRST_PAGE, LAST_PAGE + 1):
        prev_top = None
        for top, right, line in page_lines(page):
            gap = None if prev_top is None else top - prev_top
            prev_top = top
            if CHAPTER.match(line):
                continue
            heading = HEADING.match(line)
            if heading:
                articles.append({"ordinal": tidy(heading[1] or heading[3]), "title": tidy(heading[2] or ""),
                                 "paras": [], "pages": [page]})
                margin, last_sub = None, 0
                continue
            art = articles[-1]
            if page not in art["pages"]:
                art["pages"].append(page)
            # Article 17(1)(d) has a sub-list "1. ... 7." whose full stops are set in small type.
            sub_item = re.match(r"(\d) (?=[ء-ي])", line)
            if sub_item and (int(sub_item[1]) == last_sub + 1 if last_sub else sub_item[1] == "1" and ended(art)):
                last_sub = int(sub_item[1])
                art["paras"].append(f"{last_sub}. {line[2:]}")
                margin = None
                continue
            item = NUMBER_ITEM.match(line) or LETTER_ITEM.match(line) or DIGIT_ITEM.match(line) or BULLET.match(line)
            outdent = margin is not None and right > margin + 4 and ended(art)
            if not art["paras"] or item or outdent or (ended(art) if gap is None else gap > PARAGRAPH_GAP):
                art["paras"].append(line)
                margin, last_sub = None, 0
            else:
                art["paras"][-1] += " " + line
                margin = right if margin is None else margin
    if len(articles) != len(KEYS):
        raise ValueError(f"{len(articles)} headings, expected {len(KEYS)}: {[a['ordinal'] for a in articles]}")
    result = {}
    for key, art in zip(KEYS, articles):
        paras = [tidy(NUMBER_ITEM.sub(r"\1- ", p)) for p in art["paras"]]
        title = art["title"]
        if key in WRAPPED_TITLES:
            if paras[0] != WRAPPED_TITLES[key]:
                raise ValueError(f"article {key}: unexpected title layout")
            title = title.lstrip("(") + " " + paras.pop(0)
        if re.fullmatch(r"\d{1,2}-", paras[-1]):
            paras.pop()  # Article 32 ends with a printed number and no text
        body = "\n".join(paras)
        for name, (printed, linear) in FORMULAS.items():
            if name.split("/")[0] == key:
                if body.count(printed) != 1:
                    raise ValueError(f"article {key}: formula not found")
                body = body.replace(printed, linear)
        result[key] = {"ordinal": art["ordinal"], "title": title, "body": body, "pages": art["pages"]}
    return result
