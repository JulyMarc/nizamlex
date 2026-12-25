"""Decode Arabic text of older Umm Al-Qura issues whose fonts have no Unicode table.

The gazette used the same two fonts (AXtYasmineBold, AXtShareQXL) for years. Issues from late 2020 embed a
glyph-to-Unicode table, issues of 2017-2019 do not, but the glyph numbers are the same. This is a decoding of the
text layer, not OCR. Needs PyMuPDF.

Usage: gazette_glyphs.py ISSUE.pdf FIRST LAST OUT.txt
"""
import collections
import functools
import re
import struct
import sys
from pathlib import Path

import fitz

RAW = Path(__file__).resolve().parents[3] / "data" / "raw" / "uqn_issues"
DONORS = ("4851", "4856", "4857", "4960")


def outlines(data):
    """TrueType file -> {glyph id: outline bytes}, empty glyphs left out."""
    tables = {}
    for i in range(struct.unpack(">H", data[4:6])[0]):
        tag, _, offset, length = struct.unpack(">4sLLL", data[12 + 16 * i:28 + 16 * i])
        tables[tag] = data[offset:offset + length]
    if b"glyf" not in tables:
        return {}
    long_format = struct.unpack(">h", tables[b"head"][50:52])[0]
    loca, glyf = tables[b"loca"], tables[b"glyf"]
    at = ([x for x in struct.unpack(f">{len(loca) // 4}L", loca[:len(loca) // 4 * 4])] if long_format
          else [2 * x for x in struct.unpack(f">{len(loca) // 2}H", loca[:len(loca) // 2 * 2])])
    raw = {i: glyf[at[i]:at[i + 1]].rstrip(b"\0") for i in range(len(at) - 1) if at[i + 1] > at[i]}

    def flat(i):
        """Replace component numbers, which differ between font revisions, by the component's own outline."""
        g = raw.get(i, b"")
        if len(g) < 10 or struct.unpack(">h", g[:2])[0] >= 0:
            return g
        out, k = g[2:10], 10
        while True:
            flags, part = struct.unpack(">HH", g[k:k + 4])
            size = 4 if flags & 1 else 2
            size += 2 if flags & 8 else 4 if flags & 0x40 else 8 if flags & 0x80 else 0
            out += b"|" + flat(part) + g[k + 4:k + 4 + size]
            k += 4 + size
            if not flags & 0x20:
                return out
    return {i: flat(i) for i in raw}


def fonts(pages):
    """xref -> (font tuple, outlines) for the AXt TrueType fonts of these pages (an issue can mix font revisions)."""
    out = {}
    for page in pages:
        doc = page.parent
        for font in page.get_fonts(full=True):
            if "AXt" in font[3] and font[0] not in out:
                out[font[0]] = (font, outlines(doc.extract_font(font[0])[3]) if font[1] == "ttf" else {})
    return out


@functools.cache
def outline_table():
    """Outline -> readings, from the issues whose fonts carry a Unicode table."""
    votes = collections.defaultdict(collections.Counter)
    for issue in DONORS:
        doc = fitz.open(RAW / f"{issue}.pdf")
        for xref, (font, shapes) in fonts(doc).items():
            ref = re.search(r"/ToUnicode (\d+) 0 R", doc.xref_object(xref))
            if font[5] != "Identity-H" or not ref:
                continue
            cmap, table = doc.xref_stream(int(ref[1])).decode("latin1"), {}
            for block in re.findall(r"beginbfchar(.*?)endbfchar", cmap, re.S):
                for a, b in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f ]+)>", block):
                    table[int(a, 16)] = bytes.fromhex(b.replace(" ", "")).decode("utf-16-be", "ignore")
            for block in re.findall(r"beginbfrange(.*?)endbfrange", cmap, re.S):
                for a, b, c in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
                    for i in range(int(a, 16), int(b, 16) + 1):
                        table[i] = chr(int(c, 16) + i - int(a, 16))
            for i, text in table.items():
                if i in shapes and text and "\ufffd" not in text:
                    votes[shapes[i]][text] += 1
    return votes


# The seen/sheen/sad/dad family is drawn as a body glyph plus a shared final tail, which the donors' tables do not
# describe. Read by eye from the 2017 issue; the numbers are the same in issues 4689 and 4789.
BY_EYE = {"AXtYasmineBold": {54: "س", 55: "ش", 56: "ص", 57: "ض", 126: "س", 127: "ش", 128: "ص", 129: "ض", 130: "", 131: ""},
          "AXtShareQXL": {57: "ض", 123: "", 126: ""}}
MARK = re.compile("[\u064b-\u0652\u0670]")
HAMZA = (("اأ", "أ"), ("اإ", "إ"), ("اآ", "آ"), ("وؤ", "ؤ"), ("ىئ", "ئ"))
UNREAD = "\u25a1"


def readings(pages):
    """(face, glyph id) -> text for these pages."""
    table, out = outline_table(), {}
    for font, shapes in fonts(pages).values():
        name = font[3].split("+")[-1]
        for i, shape in shapes.items():
            if shape in table:
                text = "لا" if "لا" in table[shape] else table[shape].most_common(1)[0][0]
                if out.setdefault((name, i), text) != text:
                    raise SystemExit(f"glyph {name} {i} has two readings")
    out.update({(name, i): text for name, m in BY_EYE.items() for i, text in m.items()})
    return out


def page_lines(page, read, unread):
    """Lines of a two-column page: right column first. Each line is (face, text)."""
    chars = []
    for span in page.get_texttrace():
        if "AXt" not in span["font"]:
            continue
        for _, gid, origin, box in span["chars"]:
            text = " " if gid == 3 else read.get((span["font"], gid), UNREAD)
            if text == UNREAD:
                unread[span["font"], gid] += 1
            chars.append((origin[1], box[0], box[2], text, span["size"], span["font"]))
    middle, out = page.rect.width * 0.443, []
    for column in (lambda c: c[1] >= middle, lambda c: c[1] < middle):
        rows = []
        for c in sorted(filter(column, chars)):
            if rows and abs(rows[-1][0] - c[0]) < 3.5:
                rows[-1][1].append(c)
            else:
                rows.append([c[0], [c]])
        for _, row in rows:
            row.sort(key=lambda c: -(c[1] + c[2]) / 2)
            text, left = "", None
            for c in row:
                if left is not None and c[3] != " " and not MARK.match(c[3]) and left - c[2] > c[4] * 0.13:
                    text += " "
                text += c[3]
                if c[3] != " " and not MARK.match(c[3]):
                    left = c[1]
            text = re.sub(r"\s+", " ", text.replace("\u0640", "")).strip()
            text = re.sub(r"[0-9][0-9./,-]*[0-9]", lambda m: m[0][::-1], text)
            for a, b in HAMZA:  # the hamza is a separate glyph drawn over its seat
                text = text.replace(a, b)
            if text:
                out.append((collections.Counter(c[5] for c in row).most_common(1)[0][0], text))
    return out


if __name__ == "__main__":
    doc = fitz.open(RAW / f"{sys.argv[1]}.pdf")
    unread, lines = collections.Counter(), []
    for n in range(int(sys.argv[2]) - 1, int(sys.argv[3])):
        read = readings([doc[n]])
        lines.append(f"=== page {n + 1}")
        lines += [("# " if font == "AXtShareQXL" else "") + text for font, text in page_lines(doc[n], read, unread)]
    Path(sys.argv[4]).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(len(lines), "lines; unread glyphs:", unread.most_common(20))
