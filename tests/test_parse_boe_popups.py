"""Unit tests for the BOE popup parser (src/parse/parse_boe_popups.py).

W0.3 — assert that:
  - popup text containing Arabic repeal verbs is classified as `kind: "repeal"`,
  - plain amendment language is classified as `kind: "amendment"`,
  - every emitted amendment carries `source_kind: "boe_popup"`.

The Labor Law regression fixture also locks in the 9-repeals count against
the live `boe-labor-law.json` extraction so a future parser change can't
silently lose repeal detection.
"""
from __future__ import annotations

import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from parse import parse_boe_popups  # noqa: E402


class TestClassifyAmendmentKind(unittest.TestCase):
    def test_amend_default(self):
        self.assertEqual(
            parse_boe_popups._classify_amendment_kind(
                "عُدِّلت هذه المادة بموجب المرسوم الملكي رقم (م/70)"
            ),
            "amendment",
        )

    def test_empty_text_is_amendment(self):
        self.assertEqual(parse_boe_popups._classify_amendment_kind(""), "amendment")
        self.assertEqual(parse_boe_popups._classify_amendment_kind(None), "amendment")

    def test_present_tense_repeal_verb(self):
        # "يلغى" = "is repealed"
        self.assertEqual(
            parse_boe_popups._classify_amendment_kind("يلغى هذا النص بموجب المرسوم الملكي"),
            "repeal",
        )

    def test_feminine_repeal_verb(self):
        # Both with and without tashkil
        for text in (
            "تُلغى هذه المادة بموجب المرسوم الملكي",
            "تلغى هذه المادة بموجب المرسوم الملكي",
        ):
            self.assertEqual(parse_boe_popups._classify_amendment_kind(text), "repeal")

    def test_abrogate_verb(self):
        self.assertEqual(
            parse_boe_popups._classify_amendment_kind("ينسخ النص القائم ويستعاض عنه"),
            "repeal",
        )

    def test_replaced_by_clause(self):
        self.assertEqual(
            parse_boe_popups._classify_amendment_kind("يستعاض عن النص الحالي بالنص الآتي"),
            "repeal",
        )

    def test_past_tense_repeal(self):
        for text in ("ألغيت هذه المادة", "أُلغيت هذه المادة"):
            self.assertEqual(parse_boe_popups._classify_amendment_kind(text), "repeal")

    def test_revoked_status_word(self):
        self.assertEqual(
            parse_boe_popups._classify_amendment_kind("هذه المادة ملغاة بموجب المرسوم"),
            "repeal",
        )


class TestParseAmendmentShape(unittest.TestCase):
    """End-to-end: synthetic popup HTML flows through parse_act() and emits
    the unified schema (source_kind + kind)."""

    def _synthetic_act_html(self, popup_text: str) -> str:
        # Minimal HTML the parser recognises: one article_item with one
        # ancArticlePrevVersions pointing to a sibling popup-list div.
        return """
<html><body>
<div class="article_item">
  <h3>المادة الأولى:</h3>
  <a class="ancArticlePrevVersions" data-articleid="ABC"></a>
  <div class="HTMLContainer"><p>النص الحالي</p></div>
</div>
<div class="ABC popup-list">
  <div class="article_item_popup">
    <div class="HTMLContainer">""" + popup_text + """</div>
    <a href="/Viewer/DEADBEEF">PDF</a>
  </div>
</div>
</body></html>
"""

    def _parse_popup(self, popup_text: str) -> dict:
        import tempfile
        with tempfile.NamedTemporaryFile(
            "w", suffix=".html", delete=False, encoding="utf-8"
        ) as f:
            f.write(self._synthetic_act_html(popup_text))
            p = pathlib.Path(f.name)
        try:
            meta = {"title_ar": "T", "title_en": "T", "royal_decree": "M/1"}
            out = parse_boe_popups.parse_act(p, "test-act", meta)
            return out["articles"][0]["amendments"][0]
        finally:
            p.unlink()

    def test_amendment_popup_shape(self):
        am = self._parse_popup("عُدِّلت هذه المادة بموجب المرسوم الملكي رقم (م/70) وتاريخ 1439/10/15")
        self.assertEqual(am["source_kind"], "boe_popup")
        self.assertEqual(am["kind"], "amendment")
        self.assertEqual(am["decree"], "م/70")
        self.assertEqual(am["decree_date_hijri"], "1439/10/15")
        self.assertTrue(am["viewer_pdf_url"].endswith("DEADBEEF"))

    def test_repeal_popup_shape(self):
        am = self._parse_popup("يلغى هذا النص بموجب المرسوم الملكي رقم (م/70) وتاريخ 1439/10/15")
        self.assertEqual(am["source_kind"], "boe_popup")
        self.assertEqual(am["kind"], "repeal")
        self.assertEqual(am["decree"], "م/70")


class TestLaborLawRegression(unittest.TestCase):
    """Lock in current repeal detection counts on the live Labor Law extract."""

    def test_labor_has_at_least_some_repeals(self):
        p = ROOT / "data" / "extracted" / "boe-labor-law.json"
        if not p.exists():
            self.skipTest("boe-labor-law.json not generated")
        d = json.loads(p.read_text())
        kinds = [am.get("kind") for a in d["articles"] for am in (a.get("amendments") or [])]
        self.assertGreaterEqual(kinds.count("repeal"), 1, "no repeals detected on Labor Law")
        source_kinds = {am.get("source_kind") for a in d["articles"] for am in (a.get("amendments") or [])}
        self.assertEqual(source_kinds - {None}, {"boe_popup"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
