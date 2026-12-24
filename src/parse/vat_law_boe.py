"""Read the VAT Law from the saved BOE page and compare it with ZATCA and the site.

BOE shows the original text of each article; the amended text of Articles 2 and
49 sits in a popup. The ZATCA PDF text layer keeps some words out of order, so
the comparison uses letters and figures only and reports order separately.
"""
import collections
import hashlib
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "parse"))
from parse_boe_popups import parse_article_title  # noqa: E402

BOE_HTML = ROOT / "data" / "raw" / "boe" / "vat-law" / "ar.html"
BOE_SHA256 = "dcb4b2a9869ddd57781ca47f5b6e0fa08d7ddae4c8d84c7031fe69056a70fa5a"
ZATCA_PDF = Path("/home/rumen/projects/sa-tax-ref/data/raw/zatca/vat_law_ar.pdf")
ZATCA_SHA256 = "383a7e04f909e5ca1bc6853759db874a5c96b0976134085d5352a8ab733c5819"
AMENDED = {2, 49}

_INVISIBLE = "[\u064b-\u0652\u0670\u0640\u200b-\u200f\u202a-\u202e\u2066-\u2069]"
_FOLD = str.maketrans("أإآىة٠١٢٣٤٥٦٧٨٩", "ااايه0123456789")


def _checked(path: Path, sha256: str) -> bytes:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha256:
        raise SystemExit(f"unexpected source file: {path}")
    return raw


def _text(node) -> str:
    """Element text with one paragraph per line."""
    # BOE types a lone tatweel as a dash (Article 9); as a tatweel it would be stripped before signing.
    text = re.sub(r"(?<=\s)\u0640(?=\s)", "-", node.get_text("\n"))
    lines = (re.sub(r"\s+", " ", x).strip() for x in text.split("\n"))
    return "\n".join(x for x in lines if x)


def load_boe() -> dict[int, dict]:
    """{article: {"original": text, "amended": text or None, "note": popup text or None}}"""
    soup = BeautifulSoup(_checked(BOE_HTML, BOE_SHA256).decode("utf-8"), "html.parser")
    out = {}
    for item in soup.select("div.article_item"):
        title = item.find_all("h3")[-1].get_text(" ", strip=True)
        number = parse_article_title(title)[0]
        if number in out or number is None:
            raise SystemExit(f"bad article heading: {title}")
        out[number] = {"original": _text(item.select_one(".HTMLContainer")), "amended": None, "note": None}
    for popup in soup.select("div.article_item_popup"):
        note = _text(popup)
        number = parse_article_title(note.split("\n")[0])[0]
        note = note.split("\n", 1)[1]
        body = re.split(r"بالنص الآتي:\s*", note, maxsplit=1)[1].strip()
        body = re.sub(r'^"(.*)"\.?$', r"\1.", body, flags=re.S)
        out[number]["amended"], out[number]["note"] = body, note
    if sorted(out) != list(range(1, 54)) or {n for n in out if out[n]["amended"]} != AMENDED:
        raise SystemExit("BOE page structure changed")
    return out


def load_zatca() -> dict[int, str]:
    _checked(ZATCA_PDF, ZATCA_SHA256)
    raw = subprocess.run(["pdftotext", str(ZATCA_PDF), "-"], capture_output=True, text=True, check=True).stdout
    raw = re.sub("[\u202a-\u202e\u064b-\u0652]", "", raw)
    parts = re.split(r"\n\s*المادة ([^\n:]{4,40}?):[^\n]*\n", raw)
    out = {}
    for number, body in enumerate(parts[2::2], 1):
        body = re.split(r"\n\s*الفصل [^\n]{3,20}:", body)[0]
        body = re.split(r"\n\s*\(\D{0,3}1\D{0,3}\)?\s*\W*عدلت هذه المادة", body)[0]     # footnote
        body = re.sub(r"\n\s*\d{1,2}\s*(?=\n|\f|$)", "\n", body)                        # page number
        out[number] = re.sub(r"(?<=[ء-ي])\(\W{0,3}[12]\b", "", body).strip() if number in AMENDED else body.strip()
    if len(out) != 53:
        raise SystemExit(f"ZATCA: {len(out)} articles")
    return out


def letters(text: str) -> str:
    """Letters only, spelling variants folded; lam-alef order is lost in the PDF layer."""
    text = re.sub(_INVISIBLE, "", unicodedata.normalize("NFKC", text)).translate(_FOLD)
    text = "".join(re.findall(r"[ء-ي]", text))
    return re.sub("[ال]+", lambda m: "".join(sorted(m[0])), text)


def figures(text: str) -> list[str]:
    """Amounts, rates and cross-references, without list numbering."""
    text = re.sub(_INVISIBLE, "", unicodedata.normalize("NFKC", text)).translate(_FOLD)
    found = re.findall(r"\d{2,}", text) + re.findall(r"\([^\w(]{0,4}(\d)(?!\d)", text)
    return sorted(found)


def compare(a: str, b: str) -> str:
    """same | order (same letters, different sequence) | differs"""
    x, y = letters(a), letters(b)
    if figures(a) != figures(b) or collections.Counter(x) != collections.Counter(y):
        return "differs"
    return "same" if x == y else "order"
