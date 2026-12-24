"""VAT IR tenth edition: parser and translation checks."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src" / "parse"), str(ROOT / "scripts")]
import vat_ir_tenth_edition as v  # noqa: E402
from translate_vat_ir import problems  # noqa: E402


class TestTidy(unittest.TestCase):
    def test_parentheses_and_percent(self):
        self.assertEqual(v.tidy("لا تقل عن ) % 75 ( لأغراض"), "لا تقل عن (75%) لأغراض")
        self.assertEqual(v.tidy("أ ( نص ) 20 ( يومًا"), "أ) نص (20) يومًا")

    def test_visual_order_word(self):
        self.assertEqual(v.logical("ةداملا"), "المادة")
        self.assertEqual(v.logical("2020"), "2020")


class TestTranslationChecks(unittest.TestCase):
    AR = "1- خلال ثلاثين (30) يومًا.\nأ) نص."

    def test_accepts_matching(self):
        self.assertEqual(problems(self.AR, "1. Within thirty (30) days.\na) Some text."), [])

    def test_rejects_lost_figure_label_and_paragraph(self):
        self.assertTrue(problems(self.AR, "1. Within thirty days of it.\na) Some text."))
        self.assertTrue(problems(self.AR, "1. Within thirty (30) days.\nb) Some text."))
        self.assertTrue(problems(self.AR, "1. Within thirty (30) days."))


@unittest.skipUnless(v.PDF.exists(), "source PDF not available")
class TestGolden(unittest.TestCase):
    """Places where the older transcription was wrong; checked against page images."""

    @classmethod
    def setUpClass(cls):
        cls.a = v.parse()

    def test_all_articles_without_footnotes(self):
        self.assertEqual(list(self.a), v.KEYS)
        for key, art in self.a.items():
            self.assertTrue(art["body"], key)
            self.assertNotIn("بموجب قرار مجلس إدارة", art["body"], key)
            self.assertNotIn("الفصل الثاني:", art["body"], key)

    def test_transitional_contract_date(self):
        line = next(l for l in self.a["79"]["body"].split("\n") if l.startswith("ج) يجوز للمورد"))
        self.assertIn("قبل تاريخ 11 مايو 2020م", line)

    def test_restored_sentences(self):
        self.assertIn("المتعلقات الشخصية والهدايا التي يحملها المسافرون ضمن أمتعتهم", self.a["42"]["body"])
        self.assertIn("تثبت موقع السلع وقت التوريد", self.a["32bis"]["body"])
        self.assertIn("وعلى مشغل وسائل النقل أن يثبت تحقيق هذه النسبة", self.a["34"]["body"])
        self.assertIn("1445/04/08هـ", self.a["68"]["body"])

    def test_article_40_numbering(self):
        self.assertEqual(self.a["40"]["body"].split("\n")[-1][:3], "12-")


if __name__ == "__main__":
    unittest.main()
