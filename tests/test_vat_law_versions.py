"""VAT Law: official-text comparison, version dates and unsigned PIT versions."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src" / d) for d in ("parse", "pit", "render")]
import build_vat_law  # noqa: E402
import vat_law_boe as law  # noqa: E402
from phase1_vat import render_article_page, render_law_page  # noqa: E402
from pit_viewer import load_versions, twin_versions  # noqa: E402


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

    def test_every_version_is_signed(self):
        versions = load_versions(list(self.site.values()))
        self.assertEqual([v["redaction_id"] for vs in versions.values() for v in vs if not v["signed"]], [])

    def test_pages_show_the_right_date(self):
        expected = {1: ("1 January 2018", '"2018-01-01"'), 2: ("1 July 2020", '"2020-07-01"'),
                    49: ("10 January 2020", '"2020-01-10"')}
        versions = load_versions(list(self.site.values()))
        for n, (text, iso) in expected.items():
            page = render_article_page(self.site[n], "en", 53, {}, {}, versions[n])
            self.assertEqual(page.count(f"ext in force since {text}"), 2)  # meta line and citation
            self.assertIn(f'"legislationDateVersion": {iso}', page)
        self.assertNotIn("2020-07-01", render_article_page(self.site[1], "en", 53, {}, {}, versions[1]))

    def test_law_page_carries_the_earlier_texts(self):
        articles = [self.site[n] for n in sorted(self.site)]
        versions = load_versions(articles)
        for lang in ("en", "ar"):
            page = render_law_page(articles, lang, {}, {}, versions)
            self.assertEqual(page.count('<details class="earlier"'), 2)
            self.assertIn('data-from="2018-01-01" data-to="2020-06-30"', page)
            self.assertIn('data-from="2018-01-01" data-to="2020-01-09"', page)

    def test_unsigned_versions_carry_a_note(self):
        versions = load_versions(list(self.site.values()))
        for n in (2, 49):
            page = render_article_page(self.site[n], "en", 53, {}, {}, versions[n])
            self.assertNotIn("We have not finished our review", page)
            draft = [{**v, "signed": False} for v in versions[n]]
            page = render_article_page(self.site[n], "en", 53, {}, {}, draft)
            self.assertEqual(page.count("We have not finished our review"), 1)
        self.assertNotIn('id="versions"', render_article_page(self.site[1], "en", 53, {}, {}, versions[1]))

    def test_twins_carry_every_version(self):
        for n, versions in load_versions(list(self.site.values())).items():
            twin = twin_versions(versions)
            self.assertEqual([v["in_force_to"] for v in twin][0], None)
            self.assertEqual(sum(v["is_current"] for v in twin), 1)
            self.assertEqual(len(twin), 2 if n in (2, 49) else 1)
            for newer, older in zip(twin, twin[1:]):
                self.assertLess(older["in_force_to"], newer["in_force_from"])
            self.assertNotIn("<", "".join(v.get("note_en", "") for v in twin))

    def test_site_text_that_differs_from_the_version_stops_the_build(self):
        changed = {**self.site[2], "body_ar": self.site[2]["body_ar"].replace("15%", "5%")}
        with self.assertRaises(SystemExit):
            load_versions([changed])


if __name__ == "__main__":
    unittest.main()
