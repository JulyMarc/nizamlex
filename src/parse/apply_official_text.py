"""Put the Arabic text read from the official page images (data/texts/<act>.ar.txt) into the site data.

The text layer of these ZATCA PDFs keeps the letters but moves list numbers, brackets and
line ends. Each corrected article must have exactly the same letters and digits as the raw
extraction, except for the differences listed in EXPECTED, which were settled on the image.

Usage: python3 src/parse/apply_official_text.py sa-einvoicing-reg
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# act -> {article: (letters only in the raw extraction, letters only in the corrected text)}
EXPECTED: dict[str, dict[str, tuple[str, str]]] = {
    # Text of the gazette (Umm Al-Qura 4860, page 19); ZATCA's PDF has slips in case endings and hamzas.
    "sa-einvoicing-reg": {
        "1": ("ايي", "إوو"),
        "2": ("", "ا"),
        "4": ("ااوو", "إإيي"),
        "5": ("", "ااا"),
        "6": ("ان", "إإلى"),
        "7": ("ي", "و"),
    },
    "gcc-vat-agreement": {
        "16": ("القسم الثاني الحالات الخاصة", ""),  # heading of the next section
        "69": ("والمنظمات الدولية والهيئات والبعثات الدبلوماسية", ""),  # second line of the title
        "79": ("حررت هذه الاتفاقية باللغة العربية بتاريخ 1438/2/27 ه، الموافق 2016/11/27 من أصل واحد يودع لدى الأمانة "
               "العامة لمجلس التعاون لدول الخليج العربية وتسلم نسخة منه مطابقة للأصل لكل دولة عضو طرف في هذه الاتفاقية. "
               "دولة الإمارات العربية المتحدة مملكة البحرين المملكة العربية السعودية سلطنة عمان دولة قطر دولة الكويت", ""),
    },
}
TITLES = {"sa-einvoicing-reg": {"3": "المادة 3: الأشخاص الخاضعون للائحة"}, "gcc-vat-agreement": {
    "69": "المادة 69: استرداد الضريبة للحكومات الأجنبية والمنظمات الدولية والهيئات والبعثات الدبلوماسية"}}
# Saudi Arabia applies the Agreement from the day its own VAT Law took effect (Article 79(3)).
EFFECTIVE = {"gcc-vat-agreement": "2018-01-01"}
# Words that the English PDF splits at line ends, and list numbers it breaks.
ENGLISH = {
    "sa-einvoicing-reg": [
        (r"\b(pur|ac|elec|Author|accord|Im|ar|re|de|pe|deter)-(poses|cordance|tronic|ity|ance|plementing|ticle|quire|tect|riod|mine)\b", r"\1\2"),
        (r"article\n4\. \(54\)", "article (54)"),
        (r"\n5\. The provisions related to record keeping", "\n4. The provisions related to record keeping"),
        (r"article\n\(66\)", "article (66)"),
        (r"^The following words and phrases", "A. The following words and phrases"),
        (r"\nExcept for what is stated in paragraph \(A\)", "\nB. Except for what is stated in paragraph (A)"),
        (r"means, (?:meantain|maintain) and", "means, maintaining and"),
        (r"Electronic Notes:Persons", "Electronic Notes: Persons"),
    ],
    "gcc-vat-agreement": [(r"(?s)\n\nThis Agreement was drawn up in Arabic on 27/2/1438H.*", "")],
}


def read_texts(act_id: str) -> dict[str, str]:
    raw = (ROOT / "data" / "texts" / f"{act_id}.ar.txt").read_text(encoding="utf-8")
    return {k: v.strip() for k, v in re.findall(r"^### (\S+)\n(.*?)(?=^### |\Z)", raw, re.S | re.M)}


def letters(text: str) -> Counter:
    return Counter(re.findall(r"[^\W_]", text))


def main(act_id: str) -> int:
    path = ROOT / "data" / "extracted" / f"{act_id}.phase2a.json"
    data, texts = json.loads(path.read_text(encoding="utf-8")), read_texts(act_id)
    if set(texts) != {a["article_key"] for a in data["articles"]}:
        raise SystemExit("articles in the text file and in the site data differ")
    for a in data["articles"]:
        key = a["article_key"]
        before, after = letters(a["body_ar"]), letters(texts[key])
        gone, new = EXPECTED[act_id].get(key, ("", ""))
        # A second run compares the corrected text with itself.
        if before != after and (before - after, after - before) != (letters(gone), letters(new)):
            raise SystemExit(f"Article {key}: unexpected change: {dict(before - after)} / {dict(after - before)}")
        a["body_ar"] = texts[key]
        a["title_ar"] = TITLES.get(act_id, {}).get(key, a["title_ar"])
        a["effective_date"] = EFFECTIVE.get(act_id, a["effective_date"])
        for pattern, replacement in ENGLISH.get(act_id, []):
            a["body_en"] = re.sub(pattern, replacement, a["body_en"])
    data["act"]["effective_date"] = EFFECTIVE.get(act_id, data["act"]["effective_date"])
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{act_id}: {len(texts)} articles match the official text")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
