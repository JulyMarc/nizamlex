"""VAT Law: official-text comparison, version dates and unsigned PIT versions."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src" / d) for d in ("parse", "pit", "render")]
import build_vat_law  # noqa: E402
import vat_law_boe as law  # noqa: E402
from phase1_vat import render_article_page  # noqa: E402


class TestCompare(unittest.TestCase):
    def test_spelling_variants_and_pdf_lam_alef_are_equal(self):
        self.assertEqual(law.compare("وفقاً للأحكام", "وفق ًا لألحكام"), "same")

    def test_changed_word_figure_and_order_are_seen(self):
        self.assertEqual(law.compare("الشروط التنافسية", "الشروط التنفيذية"), "differs")
        self.assertEqual(law.compare("بنسبة (15%)", "بنسبة (5%)"), "differs")
        self.assertEqual(law.compare("الفقرة (1)", "الفقرة (2)"), "differs")
        self.assertEqual(law.compare("شهادة تسجيل", "تسجيل شهادة"), "order")


class TestVersions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = build_vat_law.build()
        cls.site = {a["article_number"]: a for a in
                    json.loads(build_vat_law.SITE_DATA.read_text(encoding="utf-8"))["articles"]}

    def test_every_article_matches_both_sources(self):
        rows = self.data["rows"]
        self.assertEqual([r[0] for r in rows], list(range(1, 54)))
        self.assertEqual([r[0] for r in rows if r[1] == "differs"], [2])  # one letter in BOE
        self.assertEqual([r[0] for r in rows if r[2] != "same"], [])

    def test_55_versions_and_boundaries(self):
        got = {}
        for r in self.data["redactions"]:
            got.setdefault(int(r["provision_id"][-3:]), []).append(
                (r["effective_from_gregorian"], r["effective_to_gregorian"]))
            self.assertIsNone(r["sha256_signed"])
        self.assertEqual(got[2], [("2018-01-01", "2020-06-30"), ("2020-07-01", None)])
        self.assertEqual(got[49], [("2018-01-01", "2020-01-09"), ("2020-01-10", None)])
        self.assertEqual({tuple(v) for n, v in got.items() if n not in (2, 49)}, {(("2018-01-01", None),)})
        self.assertEqual(sum(map(len, got.values())), 55)

    def test_old_article_2_states_no_rate(self):
        old = next(r for r in self.data["redactions"] if r["redaction_id"] == "sa-vat-law:prov-002@2018-01-01")
        self.assertNotRegex(old["body_ar"], r"\d|%")

    def test_article_49_is_not_offered_for_signing(self):
        proposed = [p.name for p in (build_vat_law.OUT / "staging" / "proposed").glob("*.json")]
        self.assertEqual(len(proposed), 53)
        self.assertFalse([p for p in proposed if p.startswith("prov-049")])

    def test_pages_show_the_right_date(self):
        expected = {1: ("1 January 2018", '"2018-01-01"'), 2: ("1 July 2020", '"2020-07-01"'),
                    49: ("10 January 2020", '"2020-01-10"')}
        for n, (text, iso) in expected.items():
            page = render_article_page(self.site[n], "en", 53, {}, {})
            self.assertEqual(page.count(f"ext in force since {text}"), 2)  # meta line and citation
            self.assertIn(f'"legislationDateVersion": {iso}', page)
        self.assertNotIn("2020-07-01", render_article_page(self.site[1], "en", 53, {}, {}))


if __name__ == "__main__":
    unittest.main()
