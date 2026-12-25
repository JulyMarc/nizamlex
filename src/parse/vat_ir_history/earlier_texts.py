"""Rebuild the earlier texts of the VAT Implementing Regulations by undoing the dated changes, newest first.

Input: the current text (tenth edition parser) and data/texts/vat-ir-history/annex-pairs.json.
Output: `{(article, group): body}`, the text of an article as it stood once the changes of `group` were in force.
"""
import difflib
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src" / "parse"))
import vat_ir_tenth_edition as current  # noqa: E402

DATA = ROOT / "data" / "texts" / "vat-ir-history"
GROUPS = ("2018-00", "2018-01", "2019-07", "2020-07", "2020-10a", "2020-10b", "2021-11", "2021-12", "2022-12", "2023-06", "2025-04")
ORDER = "أبجدهوزحطيكلمن"
MARKS = "\u064b-\u0652\u0670\u0640"
LETTER = "أبتثجحخدذرزسشصضطظعغفقكلمنهوي"


def tokens(text):
    """[(word without vowel signs, start, end)] for words of two letters or more."""
    out = []
    for m in re.finditer(f"[ء-ي{MARKS}]+", text):
        word = re.sub(f"[{MARKS}]", "", m[0])
        if len(word) > 1:
            out.append((word, m.start(), m.end()))
    return out


def tidy(lines):
    """Table cell lines -> text with one list item per line, in the style of the current text."""
    t = re.sub(r"\)الفقرة \d+ سابق\S*\(", "", " ".join(lines))  # ZATCA's note, not part of the text
    t = re.sub(r"\)\s*([^()]{1,60}?)\s*\(", r"(\1)", t)  # the PDF layer has the brackets mirrored
    t = re.sub(r"\s+([.,،؛:])", r"\1", t).replace("(50)%", "(50%)")
    t = re.sub(rf"(?:^|\s)([{LETTER}]) \(\s", r" (\1) ", t)
    t = re.sub(rf"\(([{LETTER}]|هـ)\)\s*(?=[^\s.,،؛:])", lambda m: f"\n{m[1]}) ", t)
    t = re.sub(rf"(?:^|(?<=[.:؛-]))\s*([{LETTER}]|هـ)\s*-\s+", lambda m: f"\n{m[1]}) ", t)
    t = re.sub(r"(?:^|(?<=[.:؛]))\s*(\d{1,2})\s*-\s+", r"\n\1- ", t)
    t = re.sub(r"(^|\n)\s*ه\)", r"\1هـ)", t)
    return re.sub(r"[ \t]+", " ", re.sub(r"\s*\n\s*", "\n", t)).strip()


def region(body, after):
    """The run of whole lines of `body` that matches the text `after` best: (start, end, ratio)."""
    lines, wanted = body.split("\n"), [x[0] for x in tokens(after)]
    words, need, best = [[x[0] for x in tokens(line)] for line in lines], Counter(wanted), (0, 0, 0)
    for i in range(len(lines)):
        have = Counter()
        for j in range(i, len(lines)):
            have.update(words[j])
            score = 2 * (have & need).total() / max(1, have.total() + need.total())
            if words[j] and score > best[0] + 1e-9:
                best = (score, i, j + 1)
    _, i, j = best
    while i and re.fullmatch(r"\d+-\s*", lines[i - 1]) and re.match(r"\d+-", after):
        i -= 1  # a bare number on the line above its sub-items
    ratio = difflib.SequenceMatcher(None, [w for x in words[i:j] for w in x], wanted, autojunk=False).ratio()
    start = sum(len(x) + 1 for x in lines[:i])
    return start, start + len("\n".join(lines[i:j])), ratio


def marker(line):
    m = re.match(rf"(\d+-|(?:هـ|[{LETTER}])\))", line)
    return m[1] if m else ""


def insert(lines, item, paragraph=None):
    """Put a deleted paragraph or sub-item back in its place by its own number or letter."""
    mark = marker(item[0])
    if mark[:1].isdigit():
        n = int(mark[:-1])
        at = next((k for k, x in enumerate(lines) if marker(x)[:1].isdigit() and int(marker(x)[:-1]) >= n), len(lines))
    else:
        start = next(k for k, x in enumerate(lines) if marker(x) == f"{paragraph}-") if paragraph else 0
        if paragraph:  # stay inside the paragraph
            stop = next((k for k in range(start + 1, len(lines)) if marker(lines[k])[:1].isdigit()), len(lines))
        else:
            stop = len(lines)
        previous = ORDER[ORDER.index(mark[:-1].replace("هـ", "ه")) - 1] if mark else None
        at = max([k + 1 for k, x in enumerate(lines) if start <= k < stop and marker(x)[:-1].replace("هـ", "ه") == previous],
                 default=stop)
    return lines[:at] + item + lines[at:]


def undo(body, pair, log):
    before, after = tidy(pair["before"]), tidy(pair["after"])
    if re.match(r"(تحذف|حذف)", after) and len(after) < 40:
        log.append((pair["i"], "deleted", 1, before[:60]))
        lines = body.split("\n")
        scope = re.match(r"الفقرة\s*(\d+)\s*-\s*\n", before)
        before = before[scope.end():] if scope else before
        return "\n".join(insert(lines, before.split("\n"), scope and scope[1]))
    new = "جديدة" in before[:40] and len(before) < 40
    start, end, ratio = region(body, after)
    old = body[start:end]
    log.append((pair["i"], "new" if new else "swap", round(ratio, 3), old[:50]))
    if new:
        return (body[:start].rstrip("\n") + "\n" + body[end:].lstrip("\n")).strip()
    if ratio < 0.5:
        raise SystemExit(f"pair {pair['i']}: no match in Article {pair['article']}")
    if marker(old) and not marker(before):
        before = f"{marker(old)} {before}"
    return body[:start] + before + body[end:]


def renumber(body):
    """Paragraph numbers in sequence again after a paragraph was taken out or put back."""
    n, out = 0, []
    for line in body.split("\n"):
        if re.match(r"\d+-", line):
            n += 1
            line = re.sub(r"^\d+-", f"{n}-", line)
        out.append(line)
    return "\n".join(out)


def first_article_33(body):
    """Until July 2019 Article 33 was one unnumbered sentence with items a-f (gazette issue 4689, page 8)."""
    lines = [x for x in body.split("\n") if not x.startswith("2- لا تنطبق الفقرة الأولى")]
    if len(lines) != 7 or not lines[0].startswith("1- "):
        raise SystemExit("Article 33: unexpected first text")
    return "\n".join([lines[0][3:]] + lines[1:])


def first_article_66(body):
    """Item (b) of paragraph 3 before Resolution 9-3-2017 (gazette issue 4706), which ZATCA's table leaves out; issue 4689, page 15."""
    body, n = re.subn(r"\nب\) دون الإخلال بأي التزامات نظامية[^\n]*",
                      "\nب) يجب أن تكون البيانات التي يتم إدخالها في نظام الحاسب الآلي باللغة العربية ويجب أن تكون "
                      "مطابقة تماما لنسخة تلك الدفاتر.", body)
    if n != 1:
        raise SystemExit("Article 66: unexpected text")
    return body


def by_the_gazette(key, body):
    """Two slips of ZATCA's annex in the texts before July 2019, corrected by gazette issue 4689."""
    if key == "77":  # the old paragraph 3 is the present paragraph 4, so the annex would give it twice
        lines = body.split("\n")
        if [x[0] for x in tokens(lines[2])] != [x[0] for x in tokens(lines[3])]:
            raise SystemExit("Article 77: unexpected text")
        return renumber("\n".join(lines[:3] + lines[4:]))
    if key == "65":  # item e was run into item d, so the later letters are one short
        body = body.replace("\nو) ", "\nز) ").replace("\nهـ) ", "\nو) ")
        body, n = re.subn(r"\s+ف[إا]نه يجوز للهيئة إشعار", "\nهـ) فإنه يجوز للهيئة إشعار", body)
        if n != 1:
            raise SystemExit("Article 65: unexpected text")
    return body


# Typing slips of the annex's "before" column, put right by the full editions of 2017, 2020 and 2021:
# (article, slip, right text). Each must occur, or the source has changed.
SLIPS = [
    ("8", "بغرض شهادة", "بعرض شهادة"),  # the editions of 2020 and 2021 print the right word
    ("9", "نقل ملكية العقار دون مقابل كهبة موثقة لدى الجهة المختصة نظاما، وذلك لزوجه أو أحد أقاربه حتى الدرجة الثانية. )\n",
     "\n"),  # item d printed a second time at the end of item c
    ("36bis", "\nلمحافظ الهيئة", "\n4- لمحافظ الهيئة"),  # numbered in ZATCA's own table of changes
    ("38", "المدفوعة, ", "المدفوعة، "),
    ("39", "ضريبةالمدخلات", "ضريبة المدخلات"),
    ("51", "خاضعة للضريبة. فإن ضريبة المدخلات هذه", "خاضعة للضريبة.\nفإن ضريبة المدخلات هذه"),  # closes the whole list
    ("62", "\nأ) للهيئة أن تحدد إجراءات خاصة", "\n3-\nأ) للهيئة أن تحدد إجراءات خاصة"),
    ("63", "لل شخص", "للشخص"), ("63", "لل ضريبة", "للضريبة"),
    ("63", "للهي ئة، في جب عل يه إش عار الهي ئة", "للهيئة، فيجب عليه إشعار الهيئة"),
    ("70", "أ) المورد ورقم", "أ) اسم المورد ورقم"), ("70", "د) اسم إجمالي", "د) إجمالي"),  # gazette 2017
    ("70", "طلب الهيئة بعد معالجة الطلب.", "طلب الهيئة."),  # gazette 2019; the words open paragraph 12
    ("74", "2- الفقرة (2) إذا", "2- إذا"),
    ("79", "7- - قبل", "7- قبل"),
]


def build(log=None):
    log = [] if log is None else log
    pairs = json.loads((DATA / "annex-pairs.json").read_text(encoding="utf-8"))["pairs"]
    texts = {k: a["body"].strip() for k, a in current.parse().items()}
    out = {}
    for k, text in texts.items():
        if renumber(text) != text:
            raise SystemExit(f"Article {k}: the current text is not numbered in sequence")
    for group in reversed(GROUPS):
        out.update({(k, group): text for k, text in texts.items()})
        for pair in sorted((p for p in pairs if p["group"] == group), key=lambda p: -p["i"]):
            head = " ".join(pair["before"])[:40] + " ".join(pair["after"])[:40]
            if "عنوان المادة" in head:
                log.append((pair["i"], "title", 1, head))
            elif tidy(pair["before"]).startswith("مادة"):
                texts[pair["article"]] = ""
            else:
                texts[pair["article"]] = undo(texts[pair["article"]], pair, log)
        for k in {p["article"] for p in pairs if p["group"] == group}:
            texts[k] = renumber(texts[k])
    for k, slip, right in SLIPS:
        stages = [key for key in out if key[0] == k and slip in out[key]]
        if not stages:
            raise SystemExit(f"Article {k}: a known slip is no longer in the text: {slip[:40]}")
        for key in stages:
            out[key] = re.sub(r" +\n", "\n", out[key].replace(slip, right))
        texts[k] = re.sub(r" +\n", "\n", texts[k].replace(slip, right))
    out["33", "2018-00"] = out["33", "2018-01"] = first_article_33(out["33", "2018-00"])
    texts["33"] = first_article_33(texts["33"])
    for k in ("65", "77"):
        texts[k] = out[k, "2018-00"] = out[k, "2018-01"] = by_the_gazette(k, texts[k])
    texts["66"] = out["66", "2018-00"] = first_article_66(out["66", "2018-00"])
    out.update({(k, "2017"): text for k, text in texts.items()})  # as first printed in the gazette
    return out


def versions(texts):
    """{article: [(group, body), ...]}: a new version only where words or figures changed."""
    out = {}
    for k in current.KEYS:
        history = []
        for g in GROUPS:
            body = texts[k, g]
            essence = [x[0] for x in tokens(body)], re.findall(r"\d+", body)
            if body and (not history or essence != history[-1][2]):
                history.append((g, body, essence))
            elif body:
                history[-1] = (history[-1][0], body, essence)  # same words: keep the latest punctuation
        out[k] = [h[:2] for h in history]
    return out


if __name__ == "__main__":
    log = []
    found = versions(build(log))
    for x in sorted(log):
        if x[2] < 0.93:
            print("weak match", x)
    out = ROOT / "data" / "texts"
    write = {"sa-vat-ir.ar.txt": [(k, h[-1][1]) for k, h in found.items()],
             "sa-vat-ir.earlier.ar.txt": [(f"{k}@{g}", b) for k, h in found.items() for g, b in h[:-1]]}
    for name, items in write.items():
        (out / name).write_text("".join(f"### {k}\n{b}\n\n" for k, b in items), encoding="utf-8")
        print(name, len(items))
    starts = {k: h[-1][0] for k, h in found.items()}
    (DATA / "current-text-starts.json").write_text(json.dumps(starts, indent=1) + "\n", encoding="utf-8")
