"""Put the Arabic text read from the official page images (data/texts/<act>.ar.txt) into the site data.

The text layer of these ZATCA PDFs keeps the letters but moves list numbers, brackets and
line ends. Each corrected article must have exactly the same letters and digits as the raw
extraction, except for the differences listed in EXPECTED, which were settled on the image.
If data/texts/<act>.en.txt exists, its sections replace the English of those articles.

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
    "sa-einvoicing-res": {  # second lines of the clause headings
        "3": ("والإشعارات الإلكترونية", ""),
        "4": ("وإصدار أختام التشفير، والرمز التعريفي المُحدد لأختام التشفير (Cryptographic Stamp Identifier)", ""),
        "5": ("بها", ""),
    },
    "gcc-vat-agreement": {
        "16": ("القسم الثاني الحالات الخاصة", ""),  # heading of the next section
        "69": ("والمنظمات الدولية والهيئات والبعثات الدبلوماسية", ""),  # second line of the title
        "79": ("حررت هذه الاتفاقية باللغة العربية بتاريخ 1438/2/27 ه، الموافق 2016/11/27 من أصل واحد يودع لدى الأمانة "
               "العامة لمجلس التعاون لدول الخليج العربية وتسلم نسخة منه مطابقة للأصل لكل دولة عضو طرف في هذه الاتفاقية. "
               "دولة الإمارات العربية المتحدة مملكة البحرين المملكة العربية السعودية سلطنة عمان دولة قطر دولة الكويت", ""),
    },
    # The raw extraction lost the list numbers with the digits 2 and 7. Text checked against Umm Al-Qura.
    "sa-rett-law": {k: ("", v) for k, v in {
        "2": "2", "3": "222277", "4": "2", "5": "2", "7": "2", "8": "2", "9": "22", "10": "2", "11": "2", "12": "2",
        "13": "2", "14": "2", "15": "222", "16": "2", "19": "22", "20": "2"}.items()},
    "sa-rett-ir": {},
    "sa-zakat-decree-m40": {},
    "sa-excise-law": {},
    "sa-vat-ir": {"36bis": ("", "4")},  # paragraph number missing in the consolidated PDF, printed in the table of changes
    "sa-gstc-committee-rules": {},
    "sa-gstc-rules": {  # the raw text was read from a scan: OCR slips, stamps, and one definition left out of Article 1
        "1": ("", "ءإاااااااااااابةةةةتتتجججخددرررزسضعععفققككللللللللممنوووووووييييي"),
        "2": ("اث", "أئ"),
        "3": ("ءأا", "إإى"),
        "4": ("ءءأااثثثثرسععكي", "إئئئ"),
        "6": ("1223ءءأإااااااتتثثثثثرسسععكلللني", "ئئئئئ"),
        "7": ("ءأارسععكي", ""),
        "8": ("ااثدذع", "ءإئحلم"),
    },
}
TITLES = {"sa-einvoicing-reg": {"3": "المادة 3: الأشخاص الخاضعون للائحة"}, "sa-einvoicing-res": {
    "3": "البند 3: مواصفات ومتطلبات الحلول التقنية المستخدمة في إصدار الفواتير الإلكترونية والإشعارات الإلكترونية",
    "4": "البند 4: متطلبات وآليات التحقق من مطابقة الحلول التقنية للمواصفات والمتطلبات، وإصدار أختام التشفير، والرمز "
         "التعريفي المُحدد لأختام التشفير (Cryptographic Stamp Identifier)",
    "5": "البند 5: حفظ السجلات والفواتير الإلكترونية والإشعارات الإلكترونية والبيانات المتعلقة بها"}, "gcc-vat-agreement": {
    "69": "المادة 69: استرداد الضريبة للحكومات الأجنبية والمنظمات الدولية والهيئات والبعثات الدبلوماسية"}}
# Saudi Arabia applies the Agreement from the day its own VAT Law took effect (Article 79(3)).
EFFECTIVE = {"gcc-vat-agreement": "2018-01-01", "sa-rett-law": "2025-04-10", "sa-rett-ir": "2025-04-10",
             "sa-gstc-committee-rules": "2023-10-27", "sa-gstc-rules": "2024-05-24", "sa-excise-law": "2017-06-11",
             "sa-zakat-decree-m40": "1985-03-23"}  # the day the decree was signed; its gazette date was not found
# Articles whose current text started later than the act.
ARTICLE_EFFECTIVE = {"sa-excise-law": {"25": "2017-07-28", "27": "2020-01-10"}}
# Names and sources that were wrong in the first import: both dispute acts carried the names of older documents.
ACT_FIELDS = {
    "sa-gstc-committee-rules": {
        "name_en": "Working Rules of the Zakat, Tax and Customs Committees",
        "name_ar": "قواعد عمل اللجان الزكوية والضريبية والجمركية",
        "official_source": "https://www.uqn.gov.sa/details?p=23956"},
    "sa-gstc-rules": {
        "name_en": "Rules of the Zakat, Tax and Customs Settlement Committees",
        "name_ar": "قواعد وإجراءات عمل لجان تسوية الخلافات والمنازعات الزكوية والضريبية والجمركية",
        "official_source": "https://www.uqn.gov.sa/details?p=25004"},
}
# act -> {article: instrument that set its current text}; the dates are read from data/pit/instruments.json.
SET_BY = {"sa-einvoicing-res": {**dict.fromkeys("2456789", "GD-19821-1442"), "1": "GD-62738-1443", "3": "GD-62738-1443",
                                "annex1": "GD-62738-1443", "annex2": "GD-63631-1444"}}
# Group of changes in data/texts/vat-ir-history -> the resolution that made them.
VAT_IR_GROUPS = {
    "2018-00": "BR-3839-1438", "2018-01": "BR-2-4-17-1439", "2019-07": "BR-9-3-19-1440", "2020-07": "BR-7-2-20-1441", "2020-10a": "BR-1-5-20-1442",
    "2020-10b": "BR-6-5-20-1442", "2021-11": "BR-06-02-21-1443", "2021-12": "BR-7-2-21-1443",
    "2022-12": "BR-05-09-22-1444", "2023-06": "BR-01-04-23-1444", "2025-04": "BR-01-06-24-1446"}
SET_BY["sa-vat-ir"] = {key: VAT_IR_GROUPS[group] for key, group in json.loads(
    (ROOT / "data" / "texts" / "vat-ir-history" / "current-text-starts.json").read_text(encoding="utf-8")).items()}
SET_BY["sa-vat-ir"]["79"] = "BR-2-3-20-1441"  # paragraph 10
# Words that the English PDF splits at line ends, and list numbers it breaks.
ENGLISH = {
    "sa-rett-ir": [  # found by the independent review of 2026-12-24
        (r"\(19-1-6\)", "(6-1-19)"),
        (r"completed, under construction or off-plan, and whether", "completed, under construction, off-plan or otherwise, and whether"),
        (r"transactions of undetermined or undisclosed value", "transactions whose value is undetermined or that are undisclosed"),
        (r"\n1\. In accordance with the following conditions:", "\n1. The persons subject to the examination or inspection must "
         "cooperate with the Authority in accordance with the following conditions:"),
        (r"(subject of the examination or inspection\.) The persons subject to the examination or inspection must cooperate with the Authority\.", r"\1"),
        (r"the person is concealing, destroying or tampering with", "the person may conceal, destroy or tamper with"),
        (r"and there is evidence or reason to doubt that the person may not pay", "and the Authority has evidence or reason to suspect that the person may not pay")],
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
    "sa-gstc-rules": [(  # the definition that the raw Arabic text had lost
        r"(is a party\.)\n(?=Work Rules:)",
        r"\1\nThe Rules: the Rules and Procedures of the Zakat, Tax and Customs Settlement Committees.\n")],
    "gcc-vat-agreement": [(r"(?s)\n\nThis Agreement was drawn up in Arabic on 27/2/1438H.*", "")],
}


def read_texts(act_id: str, lang: str = "ar") -> dict[str, str]:
    raw = (ROOT / "data" / "texts" / f"{act_id}.{lang}.txt").read_text(encoding="utf-8")
    return {k: v.strip() for k, v in re.findall(r"^### (\S+)\n(.*?)(?=^### |\Z)", raw, re.S | re.M)}


def letters(text: str) -> Counter:
    return Counter(re.findall(r"[^\W_\u0640]", text))  # \u0640: decorative stretching


def effective_dates(act_id: str) -> dict[str, str]:
    registry = json.loads((ROOT / "data" / "pit" / "instruments.json").read_text(encoding="utf-8"))["instruments"]
    start = {i["instrument_id"]: i["effective_from_gregorian"] for i in registry}
    return {key: start[instrument] for key, instrument in SET_BY.get(act_id, {}).items()}


def main(act_id: str) -> int:
    path = ROOT / "data" / "extracted" / f"{act_id}.phase2a.json"
    data, texts = json.loads(path.read_text(encoding="utf-8")), read_texts(act_id)
    english = read_texts(act_id, "en") if (ROOT / "data" / "texts" / f"{act_id}.en.txt").exists() else {}
    dates = effective_dates(act_id)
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
        a["effective_date"] = (dates.get(key) or ARTICLE_EFFECTIVE.get(act_id, {}).get(key)
                               or EFFECTIVE.get(act_id, a["effective_date"]))
        a["body_en"] = english.get(key, a["body_en"])
        for pattern, replacement in ENGLISH.get(act_id, []):
            a["body_en"] = re.sub(pattern, replacement, a["body_en"])
    data["act"]["effective_date"] = max(dates.values(), default="") or EFFECTIVE.get(act_id, data["act"]["effective_date"])
    data["act"].update(ACT_FIELDS.get(act_id, {}))
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{act_id}: {len(texts)} articles match the official text")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
