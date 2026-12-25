"""Correct Article 77 of the Income Tax Law in data/extracted (NZML-093).

The text layer of the official PDF (pages 48-49) moved the negation in item (b)(1), so the
page said "not submitting false books" instead of "submitting false books that do not
reflect the true position". Read on the page image; the Bureau of Experts has the same wording.
Only Article 77 is covered: other articles of this act still need the same check.

Usage: python3 src/parse/apply_cit_law_corrections.py
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "data" / "extracted" / "sa-cit-law.phase2a.json"
PDF = ROOT / "data" / "raw" / "zatca" / "cit_law_gstc_ar.pdf"  # gstc.gov.sa/ar/DocumentsLb/Regulations/Documents/INCOME.pdf
PDF_SHA256 = "4e2422e2a62d"
TITLE_77 = "المادة 77: غرامات التأخير والغش"
ARTICLE_77 = """أ. إضافة إلى الغرامات الواردة في المادة السادسة والسبعين من هذا النظام وفي الفقرة (ب) من هذه المادة، على المكلف تسديد غرامة تأخير بواقع واحد بالمئة (1%) من الضريبة غير المسددة عن كل ثلاثين يوم تأخير، وهذا يشمل التأخير في تسديد الضريبة المطلوب استقطاعها والدفعات المعجلة، وتحسب من تاريخ استحقاق الضريبة إلى تاريخ السداد.
ب. علاوة على الغرامات الواردة في المادة السادسة والسبعين من هذا النظام وفي الفقرة (أ) من هذه المادة، تفرض على المكلف غرامة مالية قدرها خمسة وعشرون بالمئة (25%) من فرق الضريبة الناتجة عن تقديم المكلف أو محاسبه القانوني معلومات غير حقيقية أو الغش بقصد التهرب من الضريبة، وعلى الأخص في الحالات الآتية:
1. تقديم دفاتر أو سجلات أو حسابات أو مستندات غير حقيقية لا تعكس الوضع الصحيح للمكلف.
2. تقديم الإقرار على أساس عدم وجود دفاتر أو سجلات مع تضمينه معلومات تخالف ما تظهره دفاتره وسجلاته.
3. تقديم فواتير أو وثائق مزورة أو مصطنعة أو تغيير فواتير الشراء أو البيع أو غيرها من المستندات بقصد تقليل الأرباح أو زيادة الخسائر.
4. عدم الإفصاح عن نشاط أو أكثر من أنواع النشاط التي تخضع للضريبة.
5. إتلاف أو إخفاء الدفاتر أو السجلات أو المستندات قبل قيام الهيئة بالفحص."""


def squash(text: str) -> list[str]:
    return sorted(c for c in text if c.isalnum())


def main() -> int:
    if PDF.exists() and not hashlib.sha256(PDF.read_bytes()).hexdigest().startswith(PDF_SHA256):
        raise SystemExit(f"unexpected source file: {PDF}")
    data = json.loads(TARGET.read_text(encoding="utf-8"))
    article = next(a for a in data["articles"] if a["article_number"] == 77)
    if squash(article["body_ar"]) != squash(ARTICLE_77):
        raise SystemExit("Article 77: the letters differ from the official text, only their order may")
    article["body_ar"], article["title_ar"] = ARTICLE_77, TITLE_77
    TARGET.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print("sa-cit-law: Article 77 corrected")
    return 0


if __name__ == "__main__":
    sys.exit(main())
