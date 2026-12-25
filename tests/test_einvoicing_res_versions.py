"""E-Invoicing Resolution: three editions, their dates and the pages that show them (NZML-102)."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src" / d) for d in ("parse", "pit", "render")]
import build_einvoicing_res as editions  # noqa: E402
from apply_official_text import letters, read_texts  # noqa: E402
from pit_viewer import _row_diff, article_versions_html, editions_html, law_date_picker, load_versions  # noqa: E402

ACT = editions.ACT
FIRST, SECOND, THIRD = "2021-05-28", "2022-07-01", "2023-05-26"


def rows(text: str) -> list[list[str]]:
    return [line.split(" | ") for line in text.split("\n") if " | " in line]


class TestEditions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = editions.build()
        cls.texts = {year: read_texts(name) for year, (_, name) in zip((2021, 2022, 2023), editions.EDITIONS)}
        cls.site = json.loads((ROOT / "data/extracted" / f"{ACT}.phase2a.json").read_text(encoding="utf-8"))["articles"]
        cls.versions = load_versions(cls.site, ACT)

    def test_versions_follow_the_changes(self):
        got = {}
        for r in self.data["redactions"]:
            got.setdefault(r["display_number"], []).append((r["effective_from_gregorian"], r["effective_to_gregorian"]))
        twice = [(FIRST, "2022-06-30"), (SECOND, None)]
        self.assertEqual({k: v for k, v in got.items() if len(v) > 1},
                         {"1": twice, "3": twice, "annex1": twice,
                          "annex2": [(FIRST, "2022-06-30"), (SECOND, "2023-05-25"), (THIRD, None)]})
        self.assertEqual({tuple(v) for v in got.values() if len(v) == 1}, {((FIRST, None),)})
        self.assertEqual(len(self.data["redactions"]), 16)

    def test_spelling_only_exception_is_one_letter(self):
        gone = letters(self.texts[2021]["5"]) - letters(self.texts[2022]["5"])
        self.assertEqual(sum(gone.values()), 1)

    def test_2023_only_adds_eight_fields_to_annex_2(self):
        for key in self.texts[2022]:
            if key != "annex2":
                self.assertEqual(self.texts[2022][key], self.texts[2023][key])
        old, new = ([r[0] for r in rows(self.texts[y]["annex2"])] for y in (2022, 2023))
        for number in set(old):
            self.assertEqual(old.count(number), new.count(number), number)
        self.assertEqual({n for n in new if n not in old},
                         {"7.12", "7.13", "7.14", "7.15", "8.6", "8.7", "8.8", "8.9"})

    def test_field_rows_have_seven_columns_and_one_start_date(self):
        for text in [t["annex2"] for t in self.texts.values()] + [read_texts(ACT, "en")["annex2"]]:
            for r in rows(text):
                if re.fullmatch(r"\d+\.\d+", r[0]):
                    self.assertEqual(len(r), 7, r[0])
                    self.assertNotEqual(r[5] == "—", r[6] == "—", r[0])

    def test_english_rows_mirror_arabic_rows(self):
        ar, en = (read_texts(ACT, lang)["annex2"] for lang in ("ar", "en"))
        flags = [[(r[0], len(r), [c == "—" for c in r]) for r in rows(t)] for t in (ar, en)]
        self.assertEqual(flags[0], flags[1])

    def test_pages(self):
        for lang in ("en", "ar"):
            for key, vs in self.versions.items():
                page = article_versions_html(vs, lang, ACT)
                self.assertEqual(bool(page), len(vs) > 1, key)
            listing = editions_html(self.versions, lang, ACT)
            for number in ("19821", "62738", "63631", "4885", "4939", "4983"):
                self.assertIn(number, listing)
            self.assertNotIn("{", law_date_picker(self.versions, lang, ACT).replace("{d}", ""))
        self.assertIn("4 of 11 clauses and annexes", law_date_picker(self.versions, "en", ACT))

    def test_row_diff_lists_changed_rows_only(self):
        header = "title\n# | field\n"
        diff = _row_diff(header + "1 | same\n2 | أحمر قديم هنا", header + "1 | same\n2 | احمر جديد هنا\n3 | new")
        self.assertNotIn("same", diff)
        self.assertNotIn("<del>أحمر", diff)  # hamza spelling is not a change
        self.assertIn("<del>قديم</del> <ins>جديد</ins>", diff)
        self.assertIn("<ins>3 | new</ins>", diff)
        self.assertEqual(diff.count("title"), 1)

    def test_changed_annex_row_stops_the_build(self):
        site = [dict(a) for a in self.site]
        site[-1]["body_ar"] = site[-1]["body_ar"].replace("إلزامي", "اختياري", 1)
        with self.assertRaises(SystemExit):
            load_versions(site, ACT)


if __name__ == "__main__":
    unittest.main()
