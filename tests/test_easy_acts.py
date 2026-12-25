"""RETT, Excise and committee rules: official text, names and dates."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src" / d) for d in ("parse", "pit", "render")]
import build_excise_law as excise  # noqa: E402
import build_single_version_act as single  # noqa: E402
from apply_official_text import read_texts  # noqa: E402
from pit_viewer import load_versions  # noqa: E402

SINGLE = {"sa-rett-law": (20, "2025-04-10"), "sa-rett-ir": (15, "2025-04-10"),
          "sa-gstc-committee-rules": (51, "2023-10-27"), "sa-gstc-rules": (9, "2024-05-24")}


def extracted(act: str) -> dict:
    return json.loads((ROOT / "data/extracted" / f"{act}.phase2a.json").read_text(encoding="utf-8"))


class TestSingleVersionActs(unittest.TestCase):
    def test_one_version_from_the_start_date(self):
        for act, (count, start) in SINGLE.items():
            with self.subTest(act):
                versions = single.build(act)["redactions"]
                self.assertEqual(len(versions), count)
                self.assertEqual({(v["effective_from_gregorian"], v["effective_to_gregorian"]) for v in versions},
                                 {(start, None)})
                self.assertEqual(extracted(act)["act"]["effective_date"], start)
                load_versions(extracted(act)["articles"], act)  # raises if the site and data/pit differ

    def test_no_split_words_or_presentation_forms(self):
        for act in [*SINGLE, "sa-excise-law"]:
            for key, text in read_texts(act).items():
                with self.subTest(f"{act} {key}"):
                    self.assertNotRegex(text, r"[\ufb50-\ufdff\ufe70-\ufeff]")
                    self.assertNotRegex(text, r"  | [،.؛:]")
                    # a lone letter is a split word, unless it is a list letter such as "أ." or "هـ)"
                    self.assertNotRegex(re.sub(r"[\u064b-\u0652]", "", text), r"(?<![\w(])[ء-ي] [ء-ي]")

    def test_committee_rules_carry_their_real_names(self):
        self.assertIn("لجان تسوية الخلافات", extracted("sa-gstc-rules")["act"]["name_ar"])
        self.assertEqual(extracted("sa-gstc-committee-rules")["act"]["name_ar"], "قواعد عمل اللجان الزكوية والضريبية والجمركية")


class TestExciseLaw(unittest.TestCase):
    def test_only_articles_25_and_27_changed(self):
        got = {}
        for v in excise.build()["redactions"]:
            got.setdefault(v["display_number"], []).append((v["effective_from_gregorian"], v["effective_to_gregorian"]))
        self.assertEqual(len(got), 30)
        self.assertEqual({k: v for k, v in got.items() if len(v) > 1}, {
            "25": [("2017-06-11", "2017-07-27"), ("2017-07-28", None)],
            "27": [("2017-06-11", "2017-07-27"), ("2017-07-28", "2020-01-09"), ("2020-01-10", None)]})
        self.assertEqual({tuple(v) for v in got.values() if len(v) == 1}, {(("2017-06-11", None),)})
        load_versions(extracted("sa-excise-law")["articles"], "sa-excise-law")

    def test_zakat_decree_date(self):
        self.assertEqual(extracted("sa-zakat-decree-m40")["act"]["effective_date"], "1985-03-23")


if __name__ == "__main__":
    unittest.main()
