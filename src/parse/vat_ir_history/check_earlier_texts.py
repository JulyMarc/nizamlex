"""Compare the rebuilt earlier texts with four independent editions.

2017 gazette issue 4689, edition 4 (June 2020), edition 6 (October 2020), edition 7 (October 2021).
Usage: check_earlier_texts.py   (reads data/texts/vat-ir-history/)
"""
import difflib
import re
from pathlib import Path

import earlier_texts as e

EDITIONS = (("gazette-2017.txt", "2017"), ("edition-4-june-2020.txt", "2020-07"), ("edition-6-october-2020.txt", "2020-10b"), ("edition-7-october-2021.txt", "2021-11"))
FOLD = str.maketrans("أإآىةؤئ", "ااايهوي")
NOTE = re.compile(r"بموجب قرار مجلس|بناء على قرار مجلس|والدخل رقم|الموافق \d{4}[/-]|^\W*(الموافق|وتاريخ) ")


def edition(path):
    out = []
    for line in path.read_text(encoding="utf-8").split("\n"):
        line = line.strip()
        if line.startswith(("===", "#")) or "...." in line or re.match(r"^(الصفحة\s*\d*|\d+|المادة [^.،]{3,40}:.*|الفصل .*)$", line):
            continue
        if path.name != "gazette-2017.txt" and NOTE.search(line) and re.search(r"14[34]\d|رقم", line):
            continue
        out += [w[0] for w in e.tokens(line)]
    return out


def main():
    texts = e.build()
    for name, group in EDITIONS:
        mine = [(w[0], k) for (k, g), body in texts.items() if g == group for w in e.tokens(body)]
        theirs = edition(e.DATA / name)
        a, b = [x[0].translate(FOLD) for x in mine], [w.translate(FOLD) for w in theirs]
        found, equal = {}, 0
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if tag == "equal":
                equal += i2 - i1
            elif "".join(a[i1:i2]) != "".join(b[j1:j2]):
                old, new = " ".join(x[0] for x in mine[i1:i2]), " ".join(theirs[j1:j2])
                if len(old) + len(new) > 9:
                    found.setdefault(mine[min(i1, len(mine) - 1)][1], []).append(f"[{old[:160]}]→[{new[:160]}]")
        print(f"\n== {name} {group}: {len(a)} words, {equal} equal; articles with differences {len(found)}")
        for k, x in found.items():
            print(" ", k, " ## ".join(x)[:900])


if __name__ == "__main__":
    main()
