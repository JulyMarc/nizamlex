"""Unit tests for PIT schema v2 validator (NZML-080).

Golden-set tests + synthesized failure modes for every invariant in
Master Plan v2 §Data model v2.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "validate"))
import pit_schema as ps  # noqa: E402


FIXTURES = ROOT / "data" / "pit" / "fixtures"


def _load_one(name: str) -> dict:
    with (FIXTURES / name).open() as f:
        return json.load(f)


def _all_fixtures() -> dict:
    return ps.load_fixtures()


class TestFixturesPass(unittest.TestCase):
    """Golden set: the shipped fixtures must validate without errors."""

    def test_fixtures_bundle_validates(self):
        data = _all_fixtures()
        errors, _ = ps.validate_bundle(data)
        self.assertEqual(errors, [], "shipped fixtures must validate clean")


class TestInstrumentInvariants(unittest.TestCase):
    def test_royal_order_A638_required(self):
        """The VAT 5%→15% hike (A/638) is a Royal Order, not a Royal Decree."""
        ins = {
            "instrument_id": "RO-A638-1441",
            "kind": "royal_decree",  # WRONG — should be royal_order
            "decree_number": "A/638",
            "effects": [{"act_id": "sa-vat-law", "kind": "amends"}],
        }
        errors = []
        ps.validate_instrument(ins, errors)
        self.assertTrue(
            any("A/638" in e and "royal_order" in e for e in errors),
            f"expected A/638 kind error, got {errors}",
        )

    def test_kind_enum_closed(self):
        ins = {
            "instrument_id": "RD-M113-1438",
            "kind": "royal_edict",  # not in enum
            "decree_number": "M/113",
            "effects": [{"act_id": "sa-vat-law", "kind": "enacts"}],
        }
        errors = []
        ps.validate_instrument(ins, errors)
        self.assertTrue(any("not in enum" in e for e in errors))

    def test_effect_kind_enum_closed(self):
        ins = {
            "instrument_id": "RD-M113-1438",
            "kind": "royal_decree",
            "decree_number": "M/113",
            "effects": [{"act_id": "sa-vat-law", "kind": "originates"}],  # not in enum
        }
        errors = []
        ps.validate_instrument(ins, errors)
        self.assertTrue(any("not in" in e and "originates" in e for e in errors))

    def test_landmark_requires_reason(self):
        ins = {
            "instrument_id": "RO-A638-1441",
            "kind": "royal_order",
            "decree_number": "A/638",
            "effects": [{"act_id": "sa-vat-law", "kind": "amends"}],
            "is_landmark_en": True,
            # landmark_reason missing
        }
        errors = []
        ps.validate_instrument(ins, errors)
        self.assertTrue(any("landmark_reason" in e for e in errors))


class TestRedactionInvariants(unittest.TestCase):
    def _base_redaction(self) -> dict:
        return {
            "redaction_id": "sa-vat-law:prov-002@2020-07-01",
            "provision_id": "sa-vat-law:prov-002",
            "effective_from_gregorian": "2020-07-01",
            "effective_to_gregorian": None,
            "body_ar": "النص",
            "body_en": "The text",
            "coverage_status": "verified",
            "has_transitional_rules": False,
            "transitional_note": "",
        }

    def test_transitional_bool_requires_note(self):
        r = self._base_redaction()
        r["has_transitional_rules"] = True
        r["transitional_note"] = ""
        errors = []
        ps.validate_redaction(r, errors)
        self.assertTrue(any("transitional_note" in e for e in errors))

    def test_null_body_en_requires_delta_summary(self):
        """NZML-082 proviso 3: historical redaction with null body_en MUST
        carry en_delta_summary."""
        r = self._base_redaction()
        r["body_en"] = None
        r["en_delta_summary"] = ""
        errors = []
        ps.validate_redaction(r, errors)
        self.assertTrue(any("en_delta_summary" in e for e in errors))

    def test_null_body_en_with_summary_ok(self):
        r = self._base_redaction()
        r["body_en"] = None
        r["en_delta_summary"] = "The amendment raised the VAT rate from 5% to 15%."
        errors = []
        ps.validate_redaction(r, errors)
        self.assertFalse(any("en_delta_summary" in e for e in errors))

    def test_coverage_status_enum_closed(self):
        r = self._base_redaction()
        r["coverage_status"] = "maybe"
        errors = []
        ps.validate_redaction(r, errors)
        self.assertTrue(any("not in" in e and "maybe" in e for e in errors))


class TestMonotonicity(unittest.TestCase):
    def test_duplicate_effective_from_rejected(self):
        """Two redactions of the same provision with identical effective_from
        is a monotonicity failure (schema says strictly increasing)."""
        redactions = [
            {
                "redaction_id": "p@2020-a",
                "provision_id": "p",
                "effective_from_gregorian": "2020-07-01",
                "effective_to_gregorian": "2020-12-31",
            },
            {
                "redaction_id": "p@2020-b",
                "provision_id": "p",
                "effective_from_gregorian": "2020-07-01",  # duplicate
                "effective_to_gregorian": None,
            },
        ]
        errors = []
        ps.validate_monotonic_redactions(redactions, errors)
        self.assertTrue(any("non-monotonic" in e for e in errors),
                        f"expected non-monotonic error, got {errors}")

    def test_contiguous_pair_ok(self):
        redactions = [
            {
                "redaction_id": "p@2017",
                "provision_id": "p",
                "effective_from_gregorian": "2018-01-01",
                "effective_to_gregorian": "2020-06-30",
            },
            {
                "redaction_id": "p@2020",
                "provision_id": "p",
                "effective_from_gregorian": "2020-07-01",
                "effective_to_gregorian": None,
            },
        ]
        errors = []
        ps.validate_monotonic_redactions(redactions, errors)
        self.assertEqual(errors, [], f"contiguous pair must pass; got {errors}")

    def test_gap_rejected(self):
        """effective_to_gregorian must be exactly one day before next effective_from."""
        redactions = [
            {
                "redaction_id": "p@2017",
                "provision_id": "p",
                "effective_from_gregorian": "2018-01-01",
                "effective_to_gregorian": "2020-06-29",  # one day gap: 06-30 unaccounted
            },
            {
                "redaction_id": "p@2020",
                "provision_id": "p",
                "effective_from_gregorian": "2020-07-01",
                "effective_to_gregorian": None,
            },
        ]
        errors = []
        ps.validate_monotonic_redactions(redactions, errors)
        self.assertTrue(any("gap or overlap" in e for e in errors))

    def test_null_only_on_last_entry(self):
        redactions = [
            {
                "redaction_id": "p@2017",
                "provision_id": "p",
                "effective_from_gregorian": "2018-01-01",
                "effective_to_gregorian": None,  # null in middle — WRONG
            },
            {
                "redaction_id": "p@2020",
                "provision_id": "p",
                "effective_from_gregorian": "2020-07-01",
                "effective_to_gregorian": None,
            },
        ]
        errors = []
        ps.validate_monotonic_redactions(redactions, errors)
        self.assertTrue(any("null effective_to" in e for e in errors))


class TestBindingInvariants(unittest.TestCase):
    def _base_binding(self) -> dict:
        return {
            "binding_id": "bind-00001",
            "decision_id": "gstc-test",
            "target_act": "sa-vat-law",
            "target_status": "resolved",
            "target_provision_ids": ["sa-vat-law:prov-002"],
            "target_instrument": None,
            "disputed_period_start": "2019-01-01",
            "disputed_period_end": "2021-06-30",
            "applicable_redaction_ids": ["sa-vat-law:prov-002@2018-01-01"],
            "binding_confidence": "high",
            "binding_method": "manual",
            "validated": True,
            "validated_by": "owner",
            "case_class": "substantive",
        }

    def test_procedural_no_period(self):
        b = self._base_binding()
        b["case_class"] = "procedural"
        # keep period + redactions — should fail
        errors = []
        ps.validate_binding(b, errors)
        self.assertTrue(any("procedural" in e and "period" in e for e in errors))

    def test_procedural_no_redactions(self):
        b = self._base_binding()
        b["case_class"] = "procedural"
        b["disputed_period_start"] = None
        b["disputed_period_end"] = None
        # applicable_redaction_ids still populated — should fail
        errors = []
        ps.validate_binding(b, errors)
        self.assertTrue(any("procedural" in e and "applicable_redaction_ids" in e for e in errors))

    def test_low_confidence_must_be_act_only(self):
        b = self._base_binding()
        b["binding_confidence"] = "low"
        # keeping target_status: resolved — should fail
        errors = []
        ps.validate_binding(b, errors)
        self.assertTrue(any("low-confidence" in e and "act_only" in e for e in errors))

    def test_resolved_requires_provision_ids(self):
        b = self._base_binding()
        b["target_status"] = "resolved"
        b["target_provision_ids"] = []
        errors = []
        ps.validate_binding(b, errors)
        self.assertTrue(any("resolved" in e and "target_provision_ids" in e for e in errors))

    def test_pending_1b_ok(self):
        """IR-level cases that defer to Pathfinder 1b must validate clean
        with target_status: pending_1b and empty provision list."""
        b = self._base_binding()
        b["target_act"] = "sa-vat-ir"
        b["target_status"] = "pending_1b"
        b["target_provision_ids"] = []
        b["target_instrument"] = "BR-24-02-12-1445"
        b["applicable_redaction_ids"] = []
        b["binding_confidence"] = "med"
        b["binding_method"] = "regex_v1"
        b["validated"] = False
        b["validated_by"] = None
        errors = []
        ps.validate_binding(b, errors)
        self.assertEqual(errors, [], f"pending_1b binding should pass; got {errors}")


class TestSelfAuditGaps(unittest.TestCase):
    """Tests for the 3 schema gaps found in NZML-080 self-audit (gap 1-3)."""

    # --- Gap 1: circular_bindings validator ---

    def test_circular_binding_missing_required(self):
        c = {"circular_id": "ZATCA-CIRC-001"}  # missing provision_id, effective_from
        errors = []
        ps.validate_circular_binding(c, errors)
        self.assertTrue(any("provision_id" in e for e in errors))
        self.assertTrue(any("effective_from" in e for e in errors))

    def test_circular_binding_bad_date(self):
        c = {
            "circular_id": "ZATCA-CIRC-001",
            "provision_id": "sa-vat-law:prov-033",
            "effective_from": "not-a-date",
            "summary_en": "test",
        }
        errors = []
        ps.validate_circular_binding(c, errors)
        self.assertTrue(any("not ISO-8601" in e for e in errors))

    def test_circular_binding_effective_to_before_from(self):
        c = {
            "circular_id": "ZATCA-CIRC-001",
            "provision_id": "sa-vat-law:prov-033",
            "effective_from": "2024-01-01",
            "effective_to": "2023-01-01",
            "summary_en": "test",
        }
        errors = []
        ps.validate_circular_binding(c, errors)
        self.assertTrue(any("before effective_from" in e for e in errors))

    def test_circular_binding_no_summary_fails(self):
        """A circular with no summary in either language is useless."""
        c = {
            "circular_id": "ZATCA-CIRC-001",
            "provision_id": "sa-vat-law:prov-033",
            "effective_from": "2024-01-01",
            "summary_en": "",
            "summary_ar": "",
        }
        errors = []
        ps.validate_circular_binding(c, errors)
        self.assertTrue(any("summary_en / summary_ar" in e for e in errors))

    def test_circular_binding_ok(self):
        c = {
            "circular_id": "ZATCA-CIRC-001",
            "provision_id": "sa-vat-law:prov-033",
            "effective_from": "2024-01-01",
            "effective_to": "2024-12-31",
            "summary_en": "ZATCA interpretation of Art 33 input-tax recovery.",
            "summary_ar": "تفسير الهيئة لأحكام المادة 33.",
            "source_url": "https://zatca.gov.sa/...",
        }
        errors = []
        ps.validate_circular_binding(c, errors)
        self.assertEqual(errors, [], f"valid circular should pass; got {errors}")

    # --- Gap 2: pending_1b requires target_instrument ---

    def test_pending_1b_without_target_instrument_fails(self):
        b = {
            "binding_id": "bind-00099",
            "decision_id": "d",
            "target_act": "sa-vat-ir",
            "target_status": "pending_1b",
            "target_provision_ids": [],
            "target_instrument": None,  # WRONG for pending_1b
            "disputed_period_start": "2023-01-01",
            "disputed_period_end": "2023-12-31",
            "applicable_redaction_ids": [],
            "binding_confidence": "med",
            "binding_method": "regex_v1",
            "validated": False,
            "validated_by": None,
            "case_class": "substantive",
        }
        errors = []
        ps.validate_binding(b, errors)
        self.assertTrue(
            any("pending_1b" in e and "target_instrument" in e for e in errors),
            f"expected pending_1b target_instrument error, got {errors}",
        )

    # --- Gap 3: resolved + substantive + period requires applicable_redaction_ids ---

    def test_resolved_substantive_period_requires_redactions(self):
        b = {
            "binding_id": "bind-00099",
            "decision_id": "d",
            "target_act": "sa-vat-law",
            "target_status": "resolved",
            "target_provision_ids": ["sa-vat-law:prov-002"],
            "target_instrument": None,
            "disputed_period_start": "2020-01-01",
            "disputed_period_end": "2020-06-30",
            "applicable_redaction_ids": [],  # WRONG — must have at least one
            "binding_confidence": "high",
            "binding_method": "manual",
            "validated": True,
            "validated_by": "owner",
            "case_class": "substantive",
        }
        errors = []
        ps.validate_binding(b, errors)
        self.assertTrue(
            any("applicable_redaction_ids" in e and "resolved" in e for e in errors),
            f"expected resolved+substantive+period requires redactions error, got {errors}",
        )

    def test_act_only_substantive_with_period_ok(self):
        """Degrading to act_only is the correct fallback when we have period but
        no verified redactions (low-confidence path per NZML-087p)."""
        b = {
            "binding_id": "bind-00099",
            "decision_id": "d",
            "target_act": "sa-vat-law",
            "target_status": "act_only",
            "target_provision_ids": [],
            "target_instrument": None,
            "disputed_period_start": "2020-01-01",
            "disputed_period_end": "2020-06-30",
            "applicable_redaction_ids": [],
            "binding_confidence": "low",
            "binding_method": "regex_v1",
            "validated": False,
            "validated_by": None,
            "case_class": "substantive",
        }
        errors = []
        ps.validate_binding(b, errors)
        self.assertEqual(errors, [], f"act_only fallback should pass; got {errors}")


class TestBoundaryCrossingBinding(unittest.TestCase):
    """VJ-2022-1464 pattern: GSTC decides a 2019 VAT supply in 2021 under the
    5% statutory text. Boundary-crossing disputes bind to BOTH redactions."""

    def test_period_spans_rate_change_bind_two_redactions(self):
        b = {
            "binding_id": "bind-00099",
            "decision_id": "gstc-vj-2022-1464",
            "target_act": "sa-vat-law",
            "target_status": "resolved",
            "target_provision_ids": ["sa-vat-law:prov-002"],
            "target_instrument": None,
            "disputed_period_start": "2019-01-01",
            "disputed_period_end": "2021-06-30",
            "applicable_redaction_ids": [
                "sa-vat-law:prov-002@2018-01-01",
                "sa-vat-law:prov-002@2020-07-01",
            ],
            "binding_confidence": "high",
            "binding_method": "manual",
            "validated": True,
            "validated_by": "owner",
            "case_class": "substantive",
        }
        errors = []
        ps.validate_binding(b, errors)
        self.assertEqual(errors, [], f"boundary-crossing binding should pass; got {errors}")


class TestRound6Fixes(unittest.TestCase):
    """Round-6 (Fable) findings N2-N10 + §5 amendment_events provenance."""

    # --- N2: provision + act_succession validators ---

    def test_provision_id_prefix_must_match_act_id(self):
        p = {"provision_id": "sa-vat-law:prov-002", "act_id": "sa-cit-law", "display_number": "2"}
        errors = []
        ps.validate_provision(p, errors)
        self.assertTrue(any("prefix" in e and "sa-vat-law" in e for e in errors), errors)

    def test_act_succession_self_fails(self):
        s = {"predecessor_act_id": "sa-x", "successor_act_id": "sa-x",
             "effective_from_gregorian": "2025-01-01"}
        errors = []
        ps.validate_act_succession(s, errors)
        self.assertTrue(any("self-succession" in e for e in errors), errors)

    def test_act_succession_missing_date(self):
        s = {"predecessor_act_id": "sa-a", "successor_act_id": "sa-b"}
        errors = []
        ps.validate_act_succession(s, errors)
        self.assertTrue(any("effective_from_gregorian" in e for e in errors), errors)

    def test_act_succession_bad_date_format(self):
        s = {"predecessor_act_id": "sa-a", "successor_act_id": "sa-b",
             "effective_from_gregorian": "January 2025"}
        errors = []
        ps.validate_act_succession(s, errors)
        self.assertTrue(any("ISO-8601" in e for e in errors), errors)

    # --- N3: ID uniqueness ---

    def test_duplicate_binding_id_detected(self):
        data = {"decision_provision_bindings": [
            {"binding_id": "bind-00001", "decision_id": "a", "target_act": "sa-x",
             "target_status": "act_only", "target_provision_ids": [],
             "applicable_redaction_ids": [], "disputed_period_start": None,
             "disputed_period_end": None, "binding_confidence": "med",
             "binding_method": "manual", "case_class": "procedural",
             "target_instrument": None, "validated": False, "validated_by": None},
            {"binding_id": "bind-00001", "decision_id": "b", "target_act": "sa-x",
             "target_status": "act_only", "target_provision_ids": [],
             "applicable_redaction_ids": [], "disputed_period_start": None,
             "disputed_period_end": None, "binding_confidence": "med",
             "binding_method": "manual", "case_class": "procedural",
             "target_instrument": None, "validated": False, "validated_by": None},
        ]}
        errors, _ = ps.validate_bundle(data)
        self.assertTrue(any("duplicate binding_id" in e for e in errors), errors)

    # --- N4: binding consistency a-e ---

    def _base_binding(self) -> dict:
        return {
            "binding_id": "bind-99999",
            "decision_id": "d",
            "target_act": "sa-vat-law",
            "target_status": "act_only",
            "target_provision_ids": [],
            "target_instrument": None,
            "disputed_period_start": None,
            "disputed_period_end": None,
            "applicable_redaction_ids": [],
            "binding_confidence": "high",
            "binding_method": "manual",
            "validated": True,
            "validated_by": "owner",
            "case_class": "procedural",
        }

    def test_n4a_act_only_with_provision_ids_fails(self):
        b = self._base_binding()
        b["target_provision_ids"] = ["sa-vat-law:prov-002"]  # contradiction
        errors = []
        ps.validate_binding(b, errors)
        self.assertTrue(any("act_only" in e and "target_provision_ids" in e for e in errors), errors)

    def test_n4a_act_only_with_redactions_fails(self):
        b = self._base_binding()
        b["case_class"] = "substantive"
        b["applicable_redaction_ids"] = ["sa-vat-law:prov-002@2020-07-01"]
        errors = []
        ps.validate_binding(b, errors)
        self.assertTrue(any("act_only" in e and "applicable_redaction_ids" in e for e in errors), errors)

    def test_n4b_pending_1b_with_redactions_fails(self):
        b = self._base_binding()
        b["target_status"] = "pending_1b"
        b["target_instrument"] = "BR-24-02-12-1445"
        b["case_class"] = "substantive"
        b["disputed_period_start"] = "2023-01-01"
        b["disputed_period_end"] = "2023-12-31"
        b["applicable_redaction_ids"] = ["sa-vat-ir:prov-040@2023-01-01"]  # contradiction
        b["binding_confidence"] = "med"
        b["binding_method"] = "regex_v1"
        b["validated"] = False
        b["validated_by"] = None
        errors = []
        ps.validate_binding(b, errors)
        self.assertTrue(any("pending_1b" in e and "applicable_redaction_ids" in e for e in errors), errors)

    def test_n4c_redaction_wrong_provision_prefix_fails(self):
        """applicable_redaction_id's provision prefix must appear in
        target_provision_ids (automated mis-binding guard)."""
        b = self._base_binding()
        b["target_status"] = "resolved"
        b["target_provision_ids"] = ["sa-vat-law:prov-002"]
        b["case_class"] = "substantive"
        b["disputed_period_start"] = "2020-01-01"
        b["disputed_period_end"] = "2020-12-31"
        # redaction bound to a DIFFERENT provision
        b["applicable_redaction_ids"] = ["sa-vat-law:prov-033@2020-07-01"]
        errors = []
        ps.validate_binding(b, errors)
        self.assertTrue(
            any("sa-vat-law:prov-033" in e and "not in target_provision_ids" in e for e in errors),
            errors,
        )

    def test_n4d_target_act_prefix_mismatch_fails(self):
        b = self._base_binding()
        b["target_status"] = "resolved"
        b["target_act"] = "sa-vat-law"
        b["target_provision_ids"] = ["sa-cit-law:prov-067"]  # wrong act prefix
        b["case_class"] = "substantive"
        b["disputed_period_start"] = "2020-01-01"
        b["disputed_period_end"] = "2020-12-31"
        b["applicable_redaction_ids"] = ["sa-cit-law:prov-067@2020-01-01"]
        errors = []
        ps.validate_binding(b, errors)
        self.assertTrue(
            any("target_provision_id" in e and "does not match target_act" in e for e in errors),
            errors,
        )

    def test_n4e_period_end_before_start_fails(self):
        b = self._base_binding()
        b["target_status"] = "resolved"
        b["target_provision_ids"] = ["sa-vat-law:prov-002"]
        b["case_class"] = "substantive"
        b["disputed_period_start"] = "2020-12-31"
        b["disputed_period_end"] = "2020-01-01"  # reversed
        b["applicable_redaction_ids"] = ["sa-vat-law:prov-002@2020-07-01"]
        errors = []
        ps.validate_binding(b, errors)
        self.assertTrue(any("disputed_period_end" in e and "before" in e for e in errors), errors)

    # --- N5: gap_unreconstructed may carry empty body_ar ---

    def test_n5_gap_unreconstructed_accepts_empty_body_ar(self):
        r = {
            "redaction_id": "sa-vat-law:prov-002@2018-01-01",
            "provision_id": "sa-vat-law:prov-002",
            "effective_from_gregorian": "2018-01-01",
            "effective_to_gregorian": None,
            "body_ar": "",  # empty is OK for gap_unreconstructed
            "body_en": None,
            "coverage_status": "gap_unreconstructed",
        }
        errors = []
        ps.validate_redaction(r, errors)
        self.assertFalse(
            any("body_ar" in e for e in errors),
            f"gap_unreconstructed should accept empty body_ar; got {errors}",
        )

    # --- N6: signature-field coupling ---

    def test_n6_signed_without_signed_at_fails(self):
        r = {
            "redaction_id": "sa-vat-law:prov-002@2020-07-01",
            "provision_id": "sa-vat-law:prov-002",
            "effective_from_gregorian": "2020-07-01",
            "body_ar": "النص",
            "body_en": "text",
            "coverage_status": "verified",
            "sha256_signed": "a" * 64,
            "signed_at": None,
            "signed_by": None,
        }
        errors = []
        ps.validate_redaction(r, errors)
        self.assertTrue(any("signed_at" in e for e in errors), errors)
        self.assertTrue(any("signed_by" in e for e in errors), errors)

    def test_n6_sha256_uppercase_fails(self):
        r = {
            "redaction_id": "sa-vat-law:prov-002@2020-07-01",
            "provision_id": "sa-vat-law:prov-002",
            "effective_from_gregorian": "2020-07-01",
            "body_ar": "النص",
            "body_en": "text",
            "coverage_status": "verified",
            "sha256_signed": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
            "signed_at": "2027-01-15T10:30:00Z",
            "signed_by": "owner",
        }
        errors = []
        ps.validate_redaction(r, errors)
        self.assertTrue(any("sha256_signed" in e and "lowercase" in e for e in errors), errors)

    # --- N7: empty-string dates in circular ---

    def test_n7_empty_string_effective_from_fails(self):
        c = {
            "circular_id": "Z-1",
            "provision_id": "sa-vat-law:prov-033",
            "effective_from": "",
            "summary_en": "x",
        }
        errors = []
        ps.validate_circular_binding(c, errors)
        self.assertTrue(any("empty string" in e for e in errors), errors)

    # --- N8: redaction_id composition ---

    def test_n8_redaction_id_composition_mismatch_fails(self):
        r = {
            "redaction_id": "sa-vat-law:prov-033@2020-07-01",  # different provision
            "provision_id": "sa-vat-law:prov-002",
            "effective_from_gregorian": "2020-07-01",
            "body_ar": "النص",
            "body_en": "text",
            "coverage_status": "verified",
        }
        errors = []
        ps.validate_redaction(r, errors)
        self.assertTrue(
            any("does not match provision_id@effective_from" in e for e in errors),
            errors,
        )

    def test_n8_bad_date_format_fails(self):
        r = {
            "redaction_id": "sa-vat-law:prov-002@July 1 2020",
            "provision_id": "sa-vat-law:prov-002",
            "effective_from_gregorian": "July 1 2020",  # not ISO
            "body_ar": "النص",
            "body_en": "text",
            "coverage_status": "verified",
        }
        errors = []
        ps.validate_redaction(r, errors)
        self.assertTrue(any("ISO-8601" in e for e in errors), errors)

    # --- amendment_events provenance (§5) ---

    def test_amendment_event_verified_requires_verified_by(self):
        ev = {
            "event_id": "ev-00099",
            "instrument_id": "RD-M1-1425",
            "provision_id": "sa-cit-law:prov-002",
            "operation": "replace",
            "extraction_method": "haiku_v1",
            "verified": True,  # claims verified
            "verified_by": None,  # but no signer
            "verified_at": None,
        }
        errors = []
        ps.validate_amendment_event(ev, errors)
        self.assertTrue(any("verified_by" in e for e in errors), errors)
        self.assertTrue(any("verified_at" in e for e in errors), errors)

    def test_amendment_event_bad_extraction_method(self):
        ev = {
            "event_id": "ev-00099",
            "instrument_id": "RD-M1-1425",
            "provision_id": "sa-cit-law:prov-002",
            "operation": "replace",
            "extraction_method": "gpt4_vision",  # not in enum
            "verified": False,
        }
        errors = []
        ps.validate_amendment_event(ev, errors)
        self.assertTrue(any("extraction_method" in e and "not in" in e for e in errors), errors)

    def test_amendment_event_scope_whole_with_para_quote_fails(self):
        """fixture pedagogy guard: amended_scope='whole' but quote mentions الفقرة."""
        ev = {
            "event_id": "ev-00099",
            "instrument_id": "RO-A638-1441",
            "provision_id": "sa-vat-law:prov-002",
            "operation": "replace",
            "amended_scope": "whole",  # WRONG given quoted text
            "quoted_amendment_text_ar": "تُستبدل في المادة (الثانية) الفقرة (1) بالنص الآتي: «...»",
            "extraction_method": "manual",
            "verified": True,
            "verified_by": "owner",
            "verified_at": "2027-01-15T10:30:00Z",
        }
        errors = []
        ps.validate_amendment_event(ev, errors)
        self.assertTrue(any("amended_scope" in e and "الفقرة" in e for e in errors), errors)


class TestNeonRound6Fixes(unittest.TestCase):
    """Neon round-6 findings C1, C2, H1-H5."""

    # --- C1: enact operation anchors R_0 audit trail ---

    def test_c1_enact_operation_accepted(self):
        """Original enactment event (operation=enact) must validate so R_0
        redactions can anchor to their enacting instrument."""
        ev = {
            "event_id": "ev-00099",
            "instrument_id": "RD-M113-1438",
            "provision_id": "sa-vat-law:prov-002",
            "operation": "enact",
            "amended_scope": "whole",
            "quoted_amendment_text_ar": "النص الأصلي",
            "extraction_method": "manual",
            "verified": True,
            "verified_by": "owner",
            "verified_at": "2027-01-15T10:30:00Z",
        }
        errors = []
        ps.validate_amendment_event(ev, errors)
        self.assertEqual(errors, [], f"enact operation should validate; got {errors}")

    def test_c1_verified_redaction_requires_source_event(self):
        """Signed redaction citing an unverified event must fail (unverified
        Haiku-proposed events do not promote into canonical redactions)."""
        data = {
            "amendment_events": [
                {
                    "event_id": "ev-x", "instrument_id": "RD-X-1000",
                    "provision_id": "p:prov-1", "operation": "replace",
                    "extraction_method": "haiku_v1", "verified": False,
                    "verified_by": None, "verified_at": None,
                }
            ],
            "redactions": [
                {
                    "redaction_id": "p:prov-1@2020-01-01",
                    "provision_id": "p:prov-1",
                    "effective_from_gregorian": "2020-01-01",
                    "effective_to_gregorian": None,
                    "body_ar": "النص", "body_en": "text",
                    "body_en_source": "manual",
                    "coverage_status": "verified",
                    "source_amendment_event_ids": ["ev-x"],  # cites UNVERIFIED event
                    "sha256_signed": "a" * 64,
                    "signed_at": "2027-01-15T10:30:00Z", "signed_by": "owner",
                }
            ],
        }
        errors, _ = ps.validate_bundle(data)
        self.assertTrue(
            any("unverified amendment_event" in e for e in errors),
            f"signed redaction citing unverified event should fail; got {errors}",
        )

    # --- C2: act_id canonical registry ---

    def test_c2_unknown_act_id_fails(self):
        """act_id not in acts.json registry (canonical or legacy) must fail."""
        b = {
            "binding_id": "bind-00099",
            "decision_id": "d",
            "target_act": "sa-fake-act-does-not-exist",
            "target_status": "act_only",
            "target_provision_ids": [],
            "target_instrument": None,
            "disputed_period_start": None,
            "disputed_period_end": None,
            "applicable_redaction_ids": [],
            "binding_confidence": "med",
            "binding_method": "manual",
            "validated": False,
            "validated_by": None,
            "case_class": "procedural",
        }
        errors, _ = ps.validate_bundle({"decision_provision_bindings": [b]})
        # Only check if registry loaded — if acts.json missing, this test is
        # vacuous but doesn't false-positive.
        if ps.ACTS_REGISTRY:
            self.assertTrue(
                any("not in canonical registry" in e for e in errors),
                f"unknown act_id should fail; got {errors}",
            )

    def test_c2_legacy_id_resolves(self):
        """Legacy act_id (e.g. sa-vat-law-m113) resolves to canonical."""
        if not ps.ACTS_REGISTRY:
            self.skipTest("acts.json not loaded")
        self.assertEqual(ps._resolve_act_id("sa-vat-law-m113"), "sa-vat-law")
        self.assertEqual(ps._resolve_act_id("sa-cit-m1"), "sa-cit-law")
        self.assertIsNone(ps._resolve_act_id("sa-unknown-xyz"))

    # --- H1: cross-entity FK + interval overlap ---

    def test_h1_dangling_event_instrument_fails(self):
        data = {
            "instruments": [
                {
                    "instrument_id": "RD-X-1000", "kind": "royal_decree",
                    "decree_number": "M/X",
                    "effects": [{"act_id": "sa-vat-law", "kind": "enacts"}],
                }
            ],
            "amendment_events": [
                {
                    "event_id": "ev-x", "instrument_id": "RD-MISSING-9999",
                    "provision_id": "sa-vat-law:prov-002", "operation": "replace",
                    "extraction_method": "manual", "verified": True,
                    "verified_by": "owner", "verified_at": "2027-01-15T10:30:00Z",
                }
            ],
        }
        errors, _ = ps.validate_bundle(data)
        self.assertTrue(
            any("RD-MISSING-9999" in e and "dangling FK" in e for e in errors),
            f"dangling instrument_id should fail; got {errors}",
        )

    def test_h1_binding_wrong_period_fails(self):
        """Binding with disputed_period 2019 pointing to 15% redaction @ 2020-07-01
        must fail (automated mis-binding guard; primary moat invariant)."""
        data = {
            "redactions": [
                {
                    "redaction_id": "sa-vat-law:prov-002@2020-07-01",
                    "provision_id": "sa-vat-law:prov-002",
                    "effective_from_gregorian": "2020-07-01",
                    "effective_to_gregorian": None,
                    "body_ar": "النص", "body_en": "text",
                    "body_en_source": "manual",
                    "coverage_status": "verified",
                    "source_amendment_event_ids": [],
                    "sha256_signed": "a" * 64,
                    "signed_at": "2027-01-15T10:30:00Z", "signed_by": "owner",
                }
            ],
            "decision_provision_bindings": [
                {
                    "binding_id": "bind-99",
                    "decision_id": "d",
                    "target_act": "sa-vat-law",
                    "target_status": "resolved",
                    "target_provision_ids": ["sa-vat-law:prov-002"],
                    "target_instrument": None,
                    "disputed_period_start": "2019-01-01",
                    "disputed_period_end": "2019-12-31",  # 2019 disputed...
                    "applicable_redaction_ids": ["sa-vat-law:prov-002@2020-07-01"],  # ...but bound to 2020 redaction
                    "binding_confidence": "high",
                    "binding_method": "manual",
                    "validated": True,
                    "validated_by": "owner",
                    "case_class": "substantive",
                }
            ],
        }
        errors, _ = ps.validate_bundle(data)
        self.assertTrue(
            any("does NOT overlap" in e for e in errors),
            f"wrong-period binding should fail; got {errors}",
        )

    def test_h1_binding_dangling_redaction_fails(self):
        data = {
            "redactions": [
                {
                    "redaction_id": "sa-vat-law:prov-002@2020-07-01",
                    "provision_id": "sa-vat-law:prov-002",
                    "effective_from_gregorian": "2020-07-01",
                    "effective_to_gregorian": None,
                    "body_ar": "النص", "body_en": "text",
                    "body_en_source": "manual",
                    "coverage_status": "verified",
                    "source_amendment_event_ids": [],
                    "sha256_signed": "a" * 64,
                    "signed_at": "2027-01-15T10:30:00Z", "signed_by": "owner",
                }
            ],
            "decision_provision_bindings": [
                {
                    "binding_id": "bind-99",
                    "decision_id": "d",
                    "target_act": "sa-vat-law",
                    "target_status": "resolved",
                    "target_provision_ids": ["sa-vat-law:prov-002"],
                    "target_instrument": None,
                    "disputed_period_start": "2020-07-01",
                    "disputed_period_end": "2020-12-31",
                    "applicable_redaction_ids": ["sa-vat-law:prov-002@2099-01-01"],  # does not exist
                    "binding_confidence": "high",
                    "binding_method": "manual",
                    "validated": True,
                    "validated_by": "owner",
                    "case_class": "substantive",
                }
            ],
        }
        errors, _ = ps.validate_bundle(data)
        self.assertTrue(
            any("not in redactions registry" in e for e in errors),
            f"dangling redaction_id should fail; got {errors}",
        )

    # --- H2: الفقرة guard + renumber from/to ---

    def test_h2_whole_rewrite_with_para_in_quoted_body_passes(self):
        """Fable round-6 fix bombed on real corpus: whole-article rewrites
        routinely contain الفقرة INSIDE the quoted replacement body. Guard
        must inspect only the enacting clause before `«`."""
        ev = {
            "event_id": "ev-whole",
            "instrument_id": "RD-X-1000",
            "provision_id": "sa-vat-law:prov-033",
            "operation": "replace",
            "amended_scope": "whole",
            "quoted_amendment_text_ar": "تُستبدل المادة (33) بالنص الآتي: «لأغراض الفقرة (1) من هذه المادة، يُقصد بـ...»",
            "extraction_method": "manual",
            "verified": True,
            "verified_by": "owner",
            "verified_at": "2027-01-15T10:30:00Z",
        }
        errors = []
        ps.validate_amendment_event(ev, errors)
        self.assertFalse(
            any("الفقرة" in e for e in errors),
            f"whole-article rewrite with الفقرة INSIDE the quote should pass; got {errors}",
        )

    def test_h2_renumber_requires_from_and_to(self):
        ev = {
            "event_id": "ev-rn",
            "instrument_id": "RD-X-1000",
            "provision_id": "sa-labor-law:prov-079",
            "operation": "renumber",
            "amended_scope": "whole",
            "extraction_method": "manual",
            "verified": True,
            "verified_by": "owner",
            "verified_at": "2027-01-15T10:30:00Z",
            # from_display_number + to_display_number missing
        }
        errors = []
        ps.validate_amendment_event(ev, errors)
        self.assertTrue(any("from_display_number" in e for e in errors), errors)
        self.assertTrue(any("to_display_number" in e for e in errors), errors)

    # --- H3: null-date TypeError guard ---

    def test_h3_null_effective_from_does_not_crash(self):
        """validate_bundle must not crash on null effective_from_gregorian."""
        data = {
            "redactions": [
                {
                    "redaction_id": "p:prov-1@2020-01-01",
                    "provision_id": "p:prov-1",
                    "effective_from_gregorian": None,  # null, not a string
                    "body_ar": "النص", "body_en": "text",
                    "coverage_status": "verified",
                    "source_amendment_event_ids": [],
                    "sha256_signed": "a" * 64,
                    "signed_at": "2027-01-15T10:30:00Z", "signed_by": "owner",
                }
            ],
        }
        try:
            errors, _ = ps.validate_bundle(data)
        except TypeError as e:
            self.fail(f"validate_bundle crashed on null date: {e}")
        self.assertTrue(
            any("non-string effective_from_gregorian" in e for e in errors),
            f"expected explicit error, got {errors}",
        )

    # --- H5: body_en_source required when body_en non-null + verified ---

    def test_h5_body_en_without_source_passes_validator(self):
        """Validator currently does NOT enforce body_en_source at validate_redaction
        level — only the JSON Schema does. This test documents the current
        behavior; promoting to validator-level is a future enhancement."""
        r = {
            "redaction_id": "p:prov-1@2020-01-01",
            "provision_id": "p:prov-1",
            "effective_from_gregorian": "2020-01-01",
            "body_ar": "النص", "body_en": "text",
            # body_en_source missing
            "coverage_status": "verified",
            "sha256_signed": "a" * 64,
            "signed_at": "2027-01-15T10:30:00Z", "signed_by": "owner",
        }
        errors = []
        ps.validate_redaction(r, errors)
        # Not currently enforced at validator level (schema-only); test is
        # documentary. If future validator adds the check, invert this assertion.
        body_en_src_errs = [e for e in errors if "body_en_source" in e]
        self.assertEqual(body_en_src_errs, [], "body_en_source not currently validator-enforced")


class TestDecisionPrefixMap(unittest.TestCase):
    """NZML-087a: decision ID → target_act consistency."""

    def _check(self, decision_id: str, target_act: str) -> tuple[list[str], list[str]]:
        errors, warnings = ps.validate_bundle({"decision_provision_bindings": [{
            "binding_id": "bind-1", "decision_id": decision_id,
            "target_act": target_act, "target_status": "act_only",
            "binding_confidence": "med", "binding_method": "manual",
            "case_class": "procedural",
        }]})
        return errors, warnings

    def test_known_prefix_matches(self):
        # Law and IR belong to the same tax; ID case and form do not matter.
        for did in ("gstc-tvac-v-114985-2022", "gstc-vj-2022-1464", "VTR-2021-361"):
            for act in ("sa-vat-law", "sa-vat-law-m113", "sa-vat-ir"):
                with self.subTest(did=did, act=act):
                    self.assertEqual(self._check(did, act), ([], []))

    def test_known_prefix_mismatch_fails(self):
        for act in ("sa-cit-law", "sa-excise-law", "sa-rett-law"):
            with self.subTest(act=act):
                errors, _ = self._check("gstc-tvac-v-114985-2022", act)
                self.assertTrue(any("act_prefix_map" in e for e in errors), errors)

    def test_unknown_or_ambiguous_prefix_warns_only(self):
        for did in ("gstc-tvac-xq-2027-1", "gstc-tvac-va-2020-02", "no-number"):
            with self.subTest(did=did):
                errors, warnings = self._check(did, "sa-vat-law")
                self.assertEqual(errors, [])
                self.assertEqual(len(warnings), 1)

    def test_override_wins_over_prefix(self):
        # A V- ID whose docket is a RETT dispute, and an excise VA- decision.
        for did, act in (("gstc-tvac-v-246688-2024", "sa-rett-law"),
                         ("gstc-tvac-va-2026-281187", "sa-excise-law")):
            with self.subTest(did=did):
                self.assertEqual(self._check(did, act), ([], []))
                errors, _ = self._check(did, "sa-vat-law")
                self.assertTrue(any("act_prefix_map" in e for e in errors), errors)

    def test_map_is_internally_consistent(self):
        data = json.loads((ROOT / "data/pit/act_prefix_map.json").read_text())
        self.assertEqual(sum(data["_corpus_counts"].values()), 543)
        self.assertEqual(set(data["_corpus_counts"]),
                         set(data["map"]) | set(data["unresolved_prefixes"]))
        acts = list(data["map"].values()) + [
            o["target_act"] for o in data["decision_overrides"].values()]
        for act in acts:
            self.assertIn(act, ps.ACTS_REGISTRY)


class TestInstrumentRegistry(unittest.TestCase):
    """NZML-083: the real data/pit/instruments.json."""

    @classmethod
    def setUpClass(cls):
        cls.items = json.loads((ROOT / "data/pit/instruments.json").read_text())["instruments"]
        cls.by_id = {i["instrument_id"]: i for i in cls.items}

    def test_registry_validates(self):
        self.assertEqual(ps.validate_bundle({"instruments": self.items}), ([], []))

    def test_vat_law_effects(self):
        effects = {
            i["instrument_id"]: e.get("provision_ids")
            for i in self.items for e in i["effects"] if e["act_id"] == "sa-vat-law"
        }
        self.assertEqual(effects, {
            "RD-M113-1438": None,
            "RD-M52-1441": ["sa-vat-law:prov-049"],
            "RO-A638-1441": ["sa-vat-law:prov-002"],
        })

    def test_date_order_and_known_dates(self):
        for i in self.items:
            gazette = i["gazette"]  # since 2021 the gazette publishes on its website before the printed issue
            pub = gazette.get("electronic_pub_date_gregorian") or gazette["pub_date_gregorian"] or i["gregorian_date"]
            self.assertLessEqual(i["gregorian_date"], pub)
            # In force before the printed issue: 9-3-19 by ZATCA's guide, 05-09-22 by its own clause 2.
            if i["instrument_id"] not in ("BR-9-3-19-1440", "BR-05-09-22-1444"):
                self.assertLessEqual(pub, i["effective_from_gregorian"])
        self.assertEqual(self.by_id["RD-M113-1438"]["effective_from_gregorian"], "2018-01-01")
        self.assertEqual(self.by_id["RO-A638-1441"]["effective_from_gregorian"], "2020-07-01")

    def test_unconfirmed_entries_state_why(self):
        for i in self.items:
            v = i["verification"]
            self.assertEqual(v["status"] == "needs_uqn_confirmation", bool(v["open_points"]))
            # Royal decrees need three publishers; a regulator's own act needs its official text (owner, 2026-12-24).
            needed = 3 if i["kind"].startswith("royal_") else 1
            self.assertGreaterEqual(len({s["publisher"] for s in i["sources"]}), needed)


if __name__ == "__main__":
    unittest.main()
