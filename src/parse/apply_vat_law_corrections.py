"""Correct the VAT Law data in data/extracted against BOE and ZATCA (NZML-086/095).

- transcription errors in Articles 3, 15, 22 and 48 (both official sources agree);
- chapter headings and footnote markers left at the end of article bodies;
- the date from which each article's current text applies.
Refuses to write unless all 53 texts then match the official text. Safe to re-run.
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "parse"))
import vat_law_boe as law  # noqa: E402

TARGET = ROOT / "data" / "extracted" / "vat-law-m113.enriched.json"
REGISTRY = ROOT / "data" / "pit" / "instruments.json"

TYPOS = {
    3: [("وفقاً لأحكام المنصوص", "وفقاً للأحكام المنصوص")],
    15: [("الشروط التنفيذية اللازمة", "الشروط التنافسية اللازمة")],
    22: [("السلع المودرة له", "السلع الموردة له")],
    48: [("وفقًا لتصنيف المخالفات وتحديد العقوبات بصدره قرار من", "وفقًا لتصنيف للمخالفات وتحديد للعقوبات يصدر به قرار من"),
         ("الصادر بالعقوبة التي على نشر", "الصادر بالعقوبة النص على نشر")],
}
MONTHS_AR = {1: "يناير", 7: "يوليو"}


def versions() -> dict[int, tuple[str, dict]]:
    """{article: (date for JSON-LD, reader-facing label)} from the instrument registry."""
    ins = {i["instrument_id"]: i for i in json.loads(REGISTRY.read_text(encoding="utf-8"))["instruments"]}

    def day(instrument_id):
        d = date.fromisoformat(ins[instrument_id]["effective_from_gregorian"])
        return d.isoformat(), f"{d.day} {d:%B %Y}", f"{d.day} {MONTHS_AR[d.month]} {d.year}"

    iso, en, ar = day("RD-M113-1438")
    out = {n: (iso, {"en": f"Text in force since {en}, not amended", "ar": f"النص نافذ منذ {ar} ولم يُعدَّل"})
           for n in range(1, 54)}
    iso, en, ar = day("RO-A638-1441")
    out[2] = (iso, {"en": f"Text in force since {en}, as amended by Royal Order A/638",
                    "ar": f"النص نافذ منذ {ar} بعد تعديله بالأمر الملكي أ/638"})
    iso, en, ar = day("RD-M52-1441")
    out[49] = (iso, {"en": f"Text in force since {en}, as amended by Royal Decree M/52",
                     "ar": f"النص نافذ منذ {ar} بعد تعديله بالمرسوم الملكي م/52"})
    return out


# M/52 replaced "against him" («ضده») with "in respect of him" («في شأنه»).
ENGLISH = {49: [("A person against whom the Authority", "A person in respect of whom the Authority"),
                ("the rules of work of the committees", "the working rules of the committees")]}


def main() -> int:
    data = json.loads(TARGET.read_text(encoding="utf-8"))
    boe, zatca, version = law.load_boe(), law.load_zatca(), versions()
    wrong = []
    for art in data["articles"]:
        n = art["article_number"]
        body = art["body_ar"]
        for bad, good in TYPOS.get(n, []):
            if bad not in body and good not in body:
                raise SystemExit(f"Article {n}: neither reading found: {bad}")
            body = body.replace(bad, good)
        body = re.split(r"\n+الفصل [^\n:]{3,20}: [^\n]+\s*$", body)[0].strip()
        if n in law.AMENDED:
            body = re.sub(r"\([12]\)\.$", ".", body)
        art["body_ar"] = body.replace("\u064b\u0627", "\u0627\u064b")  # vowel sign after the alif, as in both sources
        # Article 49: a truncated footnote was appended to the English text.
        art["body_en"] = art["body_en"].split("\n[Footnote from source:")[0].strip()
        for bad, good in ENGLISH.get(n, []):
            art["body_en"] = art["body_en"].replace(bad, good)
        art["effective_date"], art["version_label"] = version[n]
        official = zatca[n] if n == 2 else boe[n]["amended"] or boe[n]["original"]
        if law.compare(body, official) == "differs":
            wrong.append(n)
    if len(data["articles"]) != 53 or wrong:
        raise SystemExit(f"text does not match the official sources: {wrong}")
    TARGET.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("53 articles match the official text")
    return 0


if __name__ == "__main__":
    sys.exit(main())
