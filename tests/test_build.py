"""Build-pipeline and validation regression tests (NZML-013, NZML-018)."""
from __future__ import annotations

import json
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
DATA = ROOT / "data"

sys.path.insert(0, str(ROOT / "src" / "validate"))
import numeric_diff as nd  # noqa: E402


class TestSiteBuild(unittest.TestCase):
    def test_required_top_level_files_exist(self) -> None:
        for rel in (
            "index.html",
            "sitemap.xml",
            "robots.txt",
            "llms.txt",
            "_redirects",
            "static/style.css",
            "static/app.js",
            "static/theme.js",
            "static/favicon.svg",
        ):
            self.assertTrue((SITE / rel).is_file(), f"missing {rel}")

    def test_sitemap_urls_resolve_and_count(self) -> None:
        tree = ET.parse(SITE / "sitemap.xml")
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [el.text for el in tree.findall("sm:url/sm:loc", ns) if el.text]
        self.assertEqual(len(locs), len(set(locs)), "duplicate URLs in sitemap")
        self.assertGreaterEqual(len(locs), 270)
        for loc in locs:
            self.assertTrue(loc.startswith("https://nizamlex.com/"), loc)
            rel = loc.removeprefix("https://nizamlex.com/").lstrip("/")
            target = SITE / rel / "index.html" if rel.endswith("/") or rel == "" else SITE / rel
            self.assertTrue(target.is_file(), f"sitemap URL missing file: {loc} -> {target}")

    def test_canonical_and_no_placeholder_hrefs(self) -> None:
        html_files = list(SITE.rglob("*.html"))
        self.assertGreaterEqual(len(html_files), 270)
        canonical_re = re.compile(r'<link[^>]+rel="canonical"[^>]+href="https://nizamlex\.com/[^"]*"')
        bad_href_re = re.compile(r'href\s*=\s*["\'](?:#|javascript:void\(0\))["\']', re.I)
        for fp in html_files:
            text = fp.read_text(encoding="utf-8")
            self.assertRegex(text, canonical_re, f"missing/invalid canonical in {fp.relative_to(SITE)}")
            self.assertIsNone(bad_href_re.search(text), f"placeholder href in {fp.relative_to(SITE)}")

    def test_hreflang_on_mirrored_pages(self) -> None:
        mirrored = [
            SITE / "index.html",
            SITE / "en" / "index.html",
            SITE / "ar" / "index.html",
            SITE / "en" / "about" / "index.html",
            SITE / "ar" / "about" / "index.html",
            SITE / "en" / "sa" / "vat" / "law" / "index.html",
            SITE / "ar" / "sa" / "vat" / "law" / "index.html",
            SITE / "en" / "sa" / "vat" / "law" / "article-1" / "index.html",
            SITE / "ar" / "sa" / "vat" / "law" / "article-1" / "index.html",
        ]
        for fp in mirrored:
            text = fp.read_text(encoding="utf-8")
            self.assertIn('hreflang="en"', text, f"missing hreflang=en in {fp.relative_to(SITE)}")
            self.assertIn('hreflang="ar"', text, f"missing hreflang=ar in {fp.relative_to(SITE)}")

    def test_no_internal_codenames_in_public_site(self) -> None:
        forbidden = re.compile(r"\b(?:Fable|Neon)\b")
        for fp in list(SITE.rglob("*.html")) + [SITE / "llms.txt", SITE / "robots.txt"]:
            text = fp.read_text(encoding="utf-8")
            self.assertIsNone(
                forbidden.search(text),
                f"internal model codename leaked in {fp.relative_to(SITE)}",
            )

    def test_redirects_syntax_clean(self) -> None:
        lines = [
            ln.strip()
            for ln in (SITE / "_redirects").read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        for ln in lines:
            self.assertFalse(ln.startswith("/www."), f"malformed www redirect: {ln}")
            self.assertNotIn("naliev.com", ln, f"cross-domain naliev.com rule does not belong here: {ln}")

    def test_article_2_3_53_fidelity_regressions(self) -> None:
        art2 = (SITE / "ar" / "sa" / "vat" / "law" / "article-2" / "index.html").read_text(encoding="utf-8")
        self.assertIn("الفقرة (2) من هذه المادة", art2)
        self.assertNotIn("الفصل الثاني: التسجيل لأغراض الضريبة", art2)

        art3 = (SITE / "ar" / "sa" / "vat" / "law" / "article-3" / "index.html").read_text(encoding="utf-8")
        self.assertIn("شهادة تسجيل لكل شخص مسجل", art3)
        self.assertNotIn("إلغاء التسجيل", art3)

        enr = json.loads((DATA / "extracted" / "vat-law-m113.enriched.json").read_text(encoding="utf-8"))
        art53 = next(a for a in enr["articles"] if a["article_number"] == 53)
        self.assertIn("25711", str(art53.get("footnote", "")))
        self.assertIn("26040", str(art53.get("footnote", "")))
        self.assertNotIn("25771", str(art53.get("footnote", "")))
        self.assertNotIn("26540", str(art53.get("footnote", "")))


class TestNumericDiffValidator(unittest.TestCase):
    def test_normalize_number_arabic_thousands(self) -> None:
        self.assertEqual(nd.normalize_number("10٫000"), "10000")
        self.assertEqual(nd.normalize_number("100,000"), "100000")
        self.assertEqual(nd.normalize_number("15.00"), "15")
        self.assertEqual(nd.normalize_number("2.50"), "2.5")

    def test_vat_law_numeric_diff_all_53_clean(self) -> None:
        report = json.loads((DATA / "validated" / "vat-law-m113.numeric-diff.json").read_text(encoding="utf-8"))
        self.assertEqual(len(report), 53)
        flagged = [r["article"] for r in report if r["flagged"]]
        self.assertEqual(flagged, [], f"flagged articles: {flagged}")


if __name__ == "__main__":
    unittest.main()
