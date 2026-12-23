"""Golden-set tests for the NZML-061 ingest sanity gate.

The 2026-12-23 incident retired the "trust boe search first hit" ingest path;
this test suite locks the replacement gate in place:

  - Labor + PDPL (live) MUST continue to pass.
  - The three quarantined files MUST continue to classify as ir / historical.
  - Synthesised failure modes (RD swap, title containing "اللائحة التنفيذية",
    article-count drift, Art 1 citing a different parent decree, archaic
    marker on a supposed Law) MUST all FAIL — i.e. a future regression that
    re-enables ingestion of a similar mislabel breaks these tests.
  - build.py BOE_ACTS MUST stay consistent with registry.in_force.

Run: python3 -m unittest discover tests -v
"""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from validate import ingest_sanity  # noqa: E402

# Pin the real extracted dir before any fixture monkey-patches
# ingest_sanity.EXTRACTED_DIR; synthesised-failure tests still need to read
# the authentic source JSONs to build their mutated copies.
REAL_EXTRACTED_DIR = pathlib.Path(ingest_sanity.EXTRACTED_DIR)
LIVE_REG = ingest_sanity.load_registry()


def _entry(section: str, act_id: str) -> dict:
    return (LIVE_REG.get(section) or {})[act_id]


def _load_extracted(section: str, act_id: str) -> dict:
    meta = _entry(section, act_id)
    return json.loads((REAL_EXTRACTED_DIR / meta["extracted_file"]).read_text())


class TestRegistryShape(unittest.TestCase):
    def test_schema_version(self):
        self.assertEqual(LIVE_REG["schema_version"], 1)

    def test_sections_present(self):
        for s in ("in_force", "quarantined", "planned"):
            self.assertIn(s, LIVE_REG, f"missing section: {s}")

    def test_no_duplicate_ids_across_sections(self):
        seen: dict[str, str] = {}
        for section in ("in_force", "quarantined", "planned"):
            for act_id in (LIVE_REG.get(section) or {}):
                self.assertNotIn(
                    act_id, seen,
                    f"duplicate act_id {act_id!r} in {seen.get(act_id)} and {section}",
                )
                seen[act_id] = section


class TestLiveActs(unittest.TestCase):
    """Labor + PDPL must continue to pass after any future change."""

    def test_labor_passes(self):
        chk = ingest_sanity.validate_entry(
            "sa-labor-law", _entry("in_force", "sa-labor-law"), "in_force"
        )
        self.assertTrue(chk.ok, f"labor failed: {chk.errors}")
        self.assertEqual(chk.inferred_type, "law")

    def test_pdpl_passes(self):
        chk = ingest_sanity.validate_entry(
            "sa-pdpl", _entry("in_force", "sa-pdpl"), "in_force"
        )
        self.assertTrue(chk.ok, f"pdpl failed: {chk.errors}")
        self.assertEqual(chk.inferred_type, "law")


class TestQuarantinedActs(unittest.TestCase):
    """The three P0 mislabels must keep classifying as the body types they
    actually contain, not the Laws the Wave 2 scraper claimed they were."""

    def test_arbitration_ir_still_classifies_as_ir(self):
        chk = ingest_sanity.validate_entry(
            "sa-arbitration-ir-quarantined",
            _entry("quarantined", "sa-arbitration-ir-quarantined"),
            "quarantined",
        )
        self.assertTrue(chk.ok, f"unexpected errors: {chk.errors}")
        self.assertEqual(chk.inferred_type, "ir")

    def test_bankruptcy_ir_still_classifies_as_ir(self):
        chk = ingest_sanity.validate_entry(
            "sa-bankruptcy-ir-quarantined",
            _entry("quarantined", "sa-bankruptcy-ir-quarantined"),
            "quarantined",
        )
        self.assertTrue(chk.ok, f"unexpected errors: {chk.errors}")
        self.assertEqual(chk.inferred_type, "ir")

    def test_1931_code_classifies_as_historical(self):
        chk = ingest_sanity.validate_entry(
            "sa-commercial-code-1931-quarantined",
            _entry("quarantined", "sa-commercial-code-1931-quarantined"),
            "quarantined",
        )
        self.assertTrue(chk.ok, f"unexpected errors: {chk.errors}")
        self.assertEqual(chk.inferred_type, "historical")


class _FixtureBase(unittest.TestCase):
    """Common fixture: write a modified extracted JSON into a temp dir and
    run validate_entry against it. We monkey-patch EXTRACTED_DIR for each test
    so the module-level constant doesn't leak between tests."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.tmpdir = pathlib.Path(self.tmp.name)
        self._patcher = mock.patch.object(ingest_sanity, "EXTRACTED_DIR", self.tmpdir)
        self._patcher.start()
        self.addCleanup(self._patcher.stop)

    def _mutate_and_write(self, section: str, act_id: str, mutate) -> str:
        """Load a live extracted JSON, run mutate(data), write to a fresh
        filename, and return that filename (to be stuffed into meta)."""
        data = _load_extracted(section, act_id)
        mutate(data)
        out = self.tmpdir / f"mutated-{act_id}.json"
        out.write_text(json.dumps(data, ensure_ascii=False))
        return out.name


class TestSynthesisedFailures(_FixtureBase):
    def test_royal_decree_mismatch_fails(self):
        def mutate(d):
            d["act"]["royal_decree"] = "M/999"
        fname = self._mutate_and_write("in_force", "sa-pdpl", mutate)
        meta = dict(_entry("in_force", "sa-pdpl"))
        meta["extracted_file"] = fname
        chk = ingest_sanity.validate_entry("sa-pdpl", meta, "in_force")
        self.assertFalse(chk.ok)
        self.assertTrue(any("royal_decree mismatch" in e for e in chk.errors), chk.errors)

    def test_forbidden_substring_in_title_fails(self):
        def mutate(d):
            d["act"]["title_ar"] = d["act"]["title_ar"] + " — اللائحة التنفيذية"
        fname = self._mutate_and_write("in_force", "sa-pdpl", mutate)
        meta = dict(_entry("in_force", "sa-pdpl"))
        meta["extracted_file"] = fname
        chk = ingest_sanity.validate_entry("sa-pdpl", meta, "in_force")
        self.assertFalse(chk.ok)
        self.assertTrue(any("forbidden substring" in e for e in chk.errors), chk.errors)

    def test_article_count_out_of_tolerance_fails(self):
        def mutate(d):
            d["articles"] = d["articles"][:5]  # 43 → 5, tolerance 0
        fname = self._mutate_and_write("in_force", "sa-pdpl", mutate)
        meta = dict(_entry("in_force", "sa-pdpl"))
        meta["extracted_file"] = fname
        chk = ingest_sanity.validate_entry("sa-pdpl", meta, "in_force")
        self.assertFalse(chk.ok)
        self.assertTrue(any("article count" in e for e in chk.errors), chk.errors)

    def test_art1_citing_different_parent_decree_fails(self):
        """A Law whose Article 1 cites a different royal decree is almost
        always the Implementing Regulation of that other decree mislabelled."""
        def mutate(d):
            d["articles"][0]["body_ar"] = (
                d["articles"][0]["body_ar"]
                + "\nصدر بموجب المرسوم الملكي رقم (م/50) وتاريخ 28 / 5 / 1439 هـ."
            )
        fname = self._mutate_and_write("in_force", "sa-pdpl", mutate)
        meta = dict(_entry("in_force", "sa-pdpl"))
        meta["extracted_file"] = fname
        chk = ingest_sanity.validate_entry("sa-pdpl", meta, "in_force")
        self.assertFalse(chk.ok)
        self.assertTrue(
            any("references royal-decree" in e for e in chk.errors),
            chk.errors,
        )

    def test_archaic_marker_breaks_law_classification(self):
        """If a supposedly-live Law contains the pre-1953 `نائبنا العام`
        closing clause, it classifies as historical and the gate fails."""
        def mutate(d):
            d["articles"][-1]["body_ar"] = "على نائبنا العام تنفيذ هذا النظام."
        fname = self._mutate_and_write("in_force", "sa-pdpl", mutate)
        meta = dict(_entry("in_force", "sa-pdpl"))
        meta["extracted_file"] = fname
        chk = ingest_sanity.validate_entry("sa-pdpl", meta, "in_force")
        self.assertFalse(chk.ok)
        self.assertEqual(chk.inferred_type, "historical")


class TestSequenceCompleteness(_FixtureBase):
    """W0.4 gate — would have caught Income Tax M/1 shipping Art 61 missing."""

    def test_skipped_unknown_over_max_fails(self):
        def mutate(d):
            d.setdefault("_parse_stats", {})["skipped_unknown_number"] = 3
        fname = self._mutate_and_write("in_force", "sa-pdpl", mutate)
        meta = dict(_entry("in_force", "sa-pdpl"))
        meta["extracted_file"] = fname
        meta["max_skipped_unknown"] = 0
        chk = ingest_sanity.validate_entry("sa-pdpl", meta, "in_force")
        self.assertFalse(chk.ok)
        self.assertTrue(any("parser skipped 3" in e for e in chk.errors), chk.errors)

    def test_skipped_within_override_passes(self):
        def mutate(d):
            d.setdefault("_parse_stats", {})["skipped_unknown_number"] = 2
        fname = self._mutate_and_write("in_force", "sa-pdpl", mutate)
        meta = dict(_entry("in_force", "sa-pdpl"))
        meta["extracted_file"] = fname
        meta["max_skipped_unknown"] = 2
        chk = ingest_sanity.validate_entry("sa-pdpl", meta, "in_force")
        self.assertTrue(chk.ok, f"unexpected failures: {chk.errors}")

    def test_sequence_gap_produces_warning(self):
        def mutate(d):
            # Drop one article so there's a numeric gap.
            d["articles"] = [a for a in d["articles"] if a["number"] != 10]
        fname = self._mutate_and_write("in_force", "sa-pdpl", mutate)
        meta = dict(_entry("in_force", "sa-pdpl"))
        meta["extracted_file"] = fname
        # Keep expected_article_count aligned to avoid tripping the count gate.
        meta["expected_article_count"] = 42
        meta["tolerance"] = 0
        chk = ingest_sanity.validate_entry("sa-pdpl", meta, "in_force")
        self.assertTrue(chk.ok, f"should still PASS (warning only): {chk.errors}")
        self.assertTrue(
            any("article-number gap" in w and "10" in w for w in chk.warnings),
            chk.warnings,
        )

    def test_allowed_number_gaps_silences_warning(self):
        def mutate(d):
            d["articles"] = [a for a in d["articles"] if a["number"] != 10]
        fname = self._mutate_and_write("in_force", "sa-pdpl", mutate)
        meta = dict(_entry("in_force", "sa-pdpl"))
        meta["extracted_file"] = fname
        meta["expected_article_count"] = 42
        meta["tolerance"] = 0
        meta["allowed_number_gaps"] = [[10, 10]]
        chk = ingest_sanity.validate_entry("sa-pdpl", meta, "in_force")
        self.assertTrue(chk.ok)
        self.assertFalse(
            any("article-number gap" in w for w in chk.warnings),
            chk.warnings,
        )

    def test_income_tax_boe_now_complete(self):
        """Regression fixture for W0.2: boe-income-tax-law.json must now parse
        all 81 articles 1..81 with no gaps."""
        path = REAL_EXTRACTED_DIR / "boe-income-tax-law.json"
        if not path.exists():
            self.skipTest("boe-income-tax-law.json not generated")
        data = json.loads(path.read_text())
        self.assertEqual(data["_parse_stats"]["skipped_unknown_number"], 0)
        nums = sorted(a["number"] for a in data["articles"])
        self.assertEqual(nums, list(range(1, 82)))
        self.assertEqual(data["act"]["royal_decree"], "M/1")
        self.assertIn("ضريبة الدخل", data["act"]["title_ar"])


class TestBuildCrossCheck(unittest.TestCase):
    def test_no_quarantined_or_planned_in_boe_acts(self):
        build_ids = ingest_sanity.discover_build_act_ids()
        for section in ("quarantined", "planned"):
            leaked = build_ids & set((LIVE_REG.get(section) or {}).keys())
            self.assertFalse(leaked, f"{section} act_ids leaked into BOE_ACTS: {leaked}")

    def test_all_boe_acts_covered_by_in_force(self):
        build_ids = ingest_sanity.discover_build_act_ids()
        in_force_ids = set((LIVE_REG.get("in_force") or {}).keys())
        missing = build_ids - in_force_ids
        self.assertFalse(missing, f"BOE_ACTS references unknown act_ids: {missing}")

    def test_main_exit_zero_on_live_state(self):
        rc = ingest_sanity.main()
        self.assertEqual(rc, 0, "main() must exit 0 on the current repo state")


if __name__ == "__main__":
    unittest.main(verbosity=2)
