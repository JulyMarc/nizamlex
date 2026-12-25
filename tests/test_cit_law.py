"""Income Tax Law: text from data/texts, later wording of Articles 2(a) and 66(a), resolution number in other acts."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "parse"))
import apply_official_text as apply  # noqa: E402

EXTRACTED = ROOT / "data" / "extracted"


def articles(act_id: str) -> dict[str, dict]:
    data = json.loads((EXTRACTED / f"{act_id}.phase2a.json").read_text(encoding="utf-8"))
    return {a["article_key"]: a for a in data["articles"]}


@unittest.skipUnless((EXTRACTED / "sa-cit-law.phase2a.json").exists(), "site data not built")
class IncomeTaxLaw(unittest.TestCase):
    def setUp(self):
        self.site, self.text = articles("sa-cit-law"), apply.read_texts("sa-cit-law")

    def test_site_follows_text_file(self):
        self.assertEqual({k: a["body_ar"] for k, a in self.site.items()}, self.text)
        self.assertEqual(sorted(map(int, self.text)), [*range(1, 44), *range(56, 82)])  # 44-55 repealed by M/70

    def test_wording_of_2020(self):
        self.assertIn("وتستثنى من ذلك الحصص", self.text["2"].split("\n")[0])
        self.assertIn("listed on the Saudi stock market", self.site["2"]["body_en"])
        self.assertIn("الاعتراض عليه وفقاً لما تقضي به قواعد عمل لجان الفصل", self.text["66"].split("\n")[0])
        self.assertNotIn("thirty days", self.site["66"]["body_en"])
        self.assertEqual((self.site["2"]["effective_date"], self.site["66"]["effective_date"]), ("2020-07-03", "2020-01-10"))

    def test_start_date_note(self):
        sys.path.insert(0, str(ROOT / "src" / "render"))
        from core import special_act_banner
        self.assertIn("first tax year", special_act_banner("en", "sa-cit-law", "2"))
        self.assertEqual(special_act_banner("en", "sa-cit-law", "3"), "")
        self.assertEqual(special_act_banner("en", "sa-cit-law"), "")

    def test_figures(self):
        rates = re.findall(r"(?m)^(\d)\. .*: (\d+)%$", self.text["68"])
        self.assertEqual(rates, [("1", "5"), ("2", "15"), ("3", "20"), ("4", "5"), ("5", "5"), ("6", "15")])
        self.assertIn("25% × (أ - ب)", self.text["70"])
        self.assertEqual(re.findall(r"بالمئة \((\d+)%\)", self.text["76"]), ["1", "5", "10", "20", "25"])
        self.assertIn("(3) والتاريخ 5/1/1421هـ.", self.text["81"])

    def test_no_layout_debris(self):
        for key, text in self.text.items():
            with self.subTest(article=key):
                self.assertNotRegex(text, r"[ء-ي]0|\([^)]*\(|\)[^(]*\)|\.\)|الفصل (الثاني|الثالث|السادس|العاشر|الحادي|الرابع) ")
                self.assertNotRegex(text, r"[،:؛][^\s]")

    def test_transfer_pricing_resolution_number(self):
        for act_id in ("sa-tp-bylaws", "sa-zakat-ir", "sa-rett-ir"):
            body = "".join(a["body_ar"] + a["body_en"] for a in articles(act_id).values())
            self.assertNotIn("19-1-6", body, act_id)


if __name__ == "__main__":
    unittest.main()
