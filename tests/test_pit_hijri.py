"""Tests for src/pit/hijri.py (NZML-083a).

Covers lookup correctness, provenance retrieval, and the validator
gate: an instrument with effective_from_hijri must resolve against the
UQN table; a Gregorian override that disagrees with the table must
fail validation.
"""
from __future__ import annotations

import unittest

from src.pit import hijri
from src.validate.pit_schema import validate_instrument


class TestHijriLookup(unittest.TestCase):
    def setUp(self) -> None:
        hijri.reset_cache()

    def test_seeded_mapping_m113(self) -> None:
        self.assertEqual(hijri.lookup("1438/11/02"), "2017-07-29")

    def test_seeded_mapping_a638(self) -> None:
        self.assertEqual(hijri.lookup("1441/11/10"), "2020-07-01")

    def test_unknown_hijri_returns_none(self) -> None:
        self.assertIsNone(hijri.lookup("1999/01/01"))

    def test_provenance_carried(self) -> None:
        prov = hijri.provenance("1438/11/02")
        self.assertIsNotNone(prov)
        self.assertIn("note", prov or {})

    def test_known_dates_sorted(self) -> None:
        dates = hijri.known_dates()
        self.assertTrue(len(dates) >= 3)
        self.assertEqual(dates, sorted(dates))


class TestInstrumentValidatorGate(unittest.TestCase):
    def setUp(self) -> None:
        hijri.reset_cache()

    def _base_instrument(self) -> dict:
        return {
            "instrument_id": "RD-TEST-01",
            "kind": "royal_decree",
            "decree_number": "M/999",
            "effects": [{"act_id": "sa-vat-law", "kind": "amends"}],
        }

    def test_unknown_hijri_fails(self) -> None:
        ins = self._base_instrument()
        ins["effective_from_hijri"] = "1450/05/05"
        ins["effective_from_gregorian"] = "2028-09-27"
        errs: list[str] = []
        validate_instrument(ins, errs)
        self.assertTrue(any("not in" in e and "uqn_hijri_gregorian.json" in e for e in errs),
                        f"expected missing-calendar error: {errs}")

    def test_mismatched_gregorian_fails(self) -> None:
        ins = self._base_instrument()
        ins["effective_from_hijri"] = "1438/11/02"
        ins["effective_from_gregorian"] = "2017-07-25"  # wrong — table says 2017-07-29
        errs: list[str] = []
        validate_instrument(ins, errs)
        self.assertTrue(any("disagrees with" in e for e in errs),
                        f"expected disagreement error: {errs}")

    def test_matching_gregorian_passes(self) -> None:
        ins = self._base_instrument()
        ins["effective_from_hijri"] = "1438/11/02"
        ins["effective_from_gregorian"] = "2017-07-29"
        errs: list[str] = []
        validate_instrument(ins, errs)
        hijri_errors = [e for e in errs if "uqn_hijri_gregorian" in e or "disagrees" in e]
        self.assertEqual(hijri_errors, [])

    def test_missing_hijri_skips_check(self) -> None:
        """If the owner hasn't set a Hijri date, the gate doesn't fire."""
        ins = self._base_instrument()
        ins["effective_from_hijri"] = None
        ins["effective_from_gregorian"] = "2017-07-29"
        errs: list[str] = []
        validate_instrument(ins, errs)
        self.assertEqual([e for e in errs if "uqn_hijri" in e], [])


class TestEffectiveFromBasisEnum(unittest.TestCase):
    def test_retroactive_requires_is_retroactive_flag(self) -> None:
        ins = {
            "instrument_id": "RD-TEST-02",
            "kind": "royal_decree",
            "decree_number": "M/998",
            "effects": [{"act_id": "sa-vat-law", "kind": "amends"}],
            "effective_from_basis": "retroactive",
            "is_retroactive": False,
        }
        errs: list[str] = []
        validate_instrument(ins, errs)
        self.assertTrue(any("retroactive" in e and "is_retroactive" in e for e in errs),
                        f"expected retroactive flag check: {errs}")

    def test_unknown_basis_fails(self) -> None:
        ins = {
            "instrument_id": "RD-TEST-03",
            "kind": "royal_decree",
            "decree_number": "M/997",
            "effects": [{"act_id": "sa-vat-law", "kind": "amends"}],
            "effective_from_basis": "pub_plus_365_days",  # not in enum
        }
        errs: list[str] = []
        validate_instrument(ins, errs)
        self.assertTrue(any("effective_from_basis" in e for e in errs),
                        f"expected basis-enum error: {errs}")


if __name__ == "__main__":
    unittest.main()
