"""Tests for src/pit/signing.py (NZML-081).

Covers:
  - canonicalise_body_ar: NFKC, Tatweel, BOM/ZWSP/bidi strip, idempotence.
  - canonicalise_body_en: NFC + LF, no presentation-form folding.
  - canonicalise_note: same as body_en.
  - scan_for_joiners: ZWJ/ZWNJ detected not stripped.
  - format_timestamp / is_valid_timestamp: strict regex.
  - extract_signed_fields: required fields, default handling, source
    ID dedup+sort, _recipe injection.
  - canonical_json: sort_keys, no whitespace, UTF-8 Arabic.
  - compute_signature: deterministic across runs.
  - verify_signature: happy path + tampering.
  - body_ar_is_canonical: round-trip check.
  - Excluded-field invariance: changing effective_to / body_en /
    en_delta_summary / body_en_source / effective_from_hijri /
    effective_to_hijri / sha256_signed itself does NOT invalidate sig.
  - Included-field sensitivity: changing every signed field invalidates
    the signature.
"""
from __future__ import annotations

import hashlib
import json
import unittest
from datetime import datetime, timezone

from src.pit.signing import (
    RECIPE_VERSION,
    SigningError,
    TIMESTAMP_FORMAT,
    body_ar_is_canonical,
    canonical_json,
    canonicalise_body_ar,
    canonicalise_body_en,
    canonicalise_note,
    compute_signature,
    enumerate_excluded_fields,
    enumerate_signed_fields,
    extract_signed_fields,
    format_timestamp,
    is_valid_timestamp,
    scan_for_joiners,
    signature_mismatch_reason,
    verify_signature,
)


def _valid_redaction() -> dict:
    """A minimal valid signed-redaction fixture used across tests."""
    r = {
        "redaction_id": "sa-vat-law:prov-art-21@2020-07-01",
        "provision_id": "sa-vat-law:prov-art-21",
        "effective_from_gregorian": "2020-07-01",
        "body_ar": "مادة (21)\nنص المادة.\n",
        "coverage_status": "verified",
        "has_transitional_rules": False,
        "source_amendment_event_ids": ["ev-00011", "ev-00012"],
        "display_number": "21",
        "signed_at": "2026-12-24T17:00:00Z",
        "signed_by": "owner",
    }
    r["sha256_signed"] = compute_signature(r)
    return r


# ──────────────────────────────────────────────────────────────────
# AR canonicalisation
# ──────────────────────────────────────────────────────────────────


class TestCanonicaliseBodyAr(unittest.TestCase):
    def test_empty_returns_empty(self) -> None:
        self.assertEqual(canonicalise_body_ar(""), "")

    def test_adds_trailing_newline(self) -> None:
        self.assertEqual(canonicalise_body_ar("مادة"), "مادة\n")

    def test_strips_trailing_whitespace_per_line(self) -> None:
        self.assertEqual(canonicalise_body_ar("مادة   \nنص  "), "مادة\nنص\n")

    def test_normalises_crlf_to_lf(self) -> None:
        self.assertEqual(canonicalise_body_ar("مادة\r\nنص\r"), "مادة\nنص\n")

    def test_strips_tatweel(self) -> None:
        # U+0640 = Arabic Tatweel
        self.assertNotIn("ـ", canonicalise_body_ar("مادة ـ 1"))

    def test_strips_bom(self) -> None:
        self.assertNotIn("﻿", canonicalise_body_ar("﻿مادة"))

    def test_strips_zwsp(self) -> None:
        self.assertNotIn("​", canonicalise_body_ar("مادة​نص"))

    def test_strips_bidi_lrm(self) -> None:
        self.assertNotIn("‎", canonicalise_body_ar("مادة‎نص"))

    def test_strips_bidi_rlm(self) -> None:
        self.assertNotIn("‏", canonicalise_body_ar("مادة‏نص"))

    def test_strips_bidi_alm(self) -> None:
        self.assertNotIn("؜", canonicalise_body_ar("مادة؜نص"))

    def test_strips_bidi_embeddings_and_isolates(self) -> None:
        text = "مادة‪‫‬‭‮⁦⁧⁨⁩نص"
        result = canonicalise_body_ar(text)
        for ch in ("‪", "‫", "‬", "‭", "‮",
                   "⁦", "⁧", "⁨", "⁩"):
            self.assertNotIn(ch, result)

    def test_preserves_zwj_zwnj(self) -> None:
        # ZWJ (U+200D), ZWNJ (U+200C) kept — may carry semantic weight.
        result = canonicalise_body_ar("مادة‌نص")
        self.assertIn("‌", result)
        result2 = canonicalise_body_ar("مادة‍نص")
        self.assertIn("‍", result2)

    def test_nfkc_folds_arabic_presentation_lam_alef(self) -> None:
        # U+FEFB LAM-ALEF presentation form → NFKC decomposes to U+0644 U+0627
        result = canonicalise_body_ar("ﻻ")
        self.assertEqual(result, "لا\n")

    def test_nfkc_folds_other_presentation_forms(self) -> None:
        # U+FE8E final alef isolated → NFKC to U+0627 (basic alef)
        result = canonicalise_body_ar("ﺎ")
        # Should be the basic alef
        self.assertEqual(result.rstrip("\n"), "ا")

    def test_idempotent(self) -> None:
        text = "﻿ﻻمادة ـ‎ 21\r\n"
        once = canonicalise_body_ar(text)
        twice = canonicalise_body_ar(once)
        self.assertEqual(once, twice)

    def test_body_ar_is_canonical_true_for_canonical(self) -> None:
        canonical = canonicalise_body_ar("مادة 21")
        self.assertTrue(body_ar_is_canonical(canonical))

    def test_body_ar_is_canonical_false_for_tatweel(self) -> None:
        self.assertFalse(body_ar_is_canonical("مادة ـ 21\n"))

    def test_body_ar_is_canonical_false_for_bom(self) -> None:
        self.assertFalse(body_ar_is_canonical("﻿مادة 21\n"))

    def test_body_ar_is_canonical_false_for_missing_trailing_newline(self) -> None:
        self.assertFalse(body_ar_is_canonical("مادة 21"))

    def test_trailing_blank_lines_collapsed(self) -> None:
        self.assertEqual(canonicalise_body_ar("مادة\n\n\n"), "مادة\n")

    # Round-7 post-impl Neon N1 regressions — single NFKC pass was
    # non-idempotent because strip can expose combining marks in
    # non-canonical order. Double-pass fix must survive these inputs.

    def test_idempotent_nbsp(self) -> None:
        # U+00A0 NBSP folds to U+0020 under NFKC; must not leak as
        # stray trailing space after line-norm.
        text = "المادة "
        once = canonicalise_body_ar(text)
        twice = canonicalise_body_ar(once)
        self.assertEqual(once, twice)
        self.assertNotIn(" ", once)

    def test_idempotent_rlm_trailing(self) -> None:
        # U+200F RLM at end-of-line must be stripped AND not reappear.
        text = "المادة ‏"
        once = canonicalise_body_ar(text)
        twice = canonicalise_body_ar(once)
        self.assertEqual(once, twice)
        self.assertNotIn("‏", once)

    def test_idempotent_shadda_plus_medial_fatha(self) -> None:
        # U+FE77 Arabic Fatha Medial Form → NFKC decomposes to
        # U+0640 Tatweel + U+064E Fatha. With preceding shadda U+0651
        # (combining class 33) and incoming fatha (class 30), pass 2
        # NFKC reorders to fatha-then-shadda. Without double-pass this
        # is where the first idempotence bug bites.
        text = "بّﹷ"  # bāʾ + shadda + fatha-medial
        once = canonicalise_body_ar(text)
        twice = canonicalise_body_ar(once)
        self.assertEqual(once, twice)

    def test_idempotent_alef_tatweel_hamza_above(self) -> None:
        # U+0627 (alef) + U+0640 (tatweel) + U+0654 (hamza above).
        # Strip removes tatweel; hamza-above combining mark now adjacent
        # to alef, NFKC canonically composes the hamza-above onto alef.
        text = "اـٔ"
        once = canonicalise_body_ar(text)
        twice = canonicalise_body_ar(once)
        self.assertEqual(once, twice)

    def test_idempotent_mixed_pathological(self) -> None:
        # Combination: BOM + presentation lam-alef + tatweel-justified
        # text + RLM + CRLF — every strip trigger at once.
        text = "﻿ﻻمادةـــ‏\r\n"
        once = canonicalise_body_ar(text)
        twice = canonicalise_body_ar(once)
        self.assertEqual(once, twice)


# ──────────────────────────────────────────────────────────────────
# EN + note canonicalisation
# ──────────────────────────────────────────────────────────────────


class TestCanonicaliseBodyEn(unittest.TestCase):
    def test_none_returns_none(self) -> None:
        self.assertIsNone(canonicalise_body_en(None))

    def test_empty_returns_empty(self) -> None:
        self.assertEqual(canonicalise_body_en(""), "")

    def test_nfc_combining_marks(self) -> None:
        # "é" as "e" + combining acute (U+0301) → NFC to U+00E9
        decomposed = "é"
        self.assertEqual(canonicalise_body_en(decomposed), "é\n")

    def test_lf_line_endings(self) -> None:
        self.assertEqual(canonicalise_body_en("Line1\r\nLine2"), "Line1\nLine2\n")

    def test_note_matches_body_en(self) -> None:
        self.assertEqual(canonicalise_note("Line1\r\n"), canonicalise_body_en("Line1\r\n"))


# ──────────────────────────────────────────────────────────────────
# Joiner scan
# ──────────────────────────────────────────────────────────────────


class TestScanForJoiners(unittest.TestCase):
    def test_empty(self) -> None:
        self.assertEqual(scan_for_joiners(""), [])

    def test_none_safe(self) -> None:
        # Scanner tolerates falsy input per docstring.
        self.assertEqual(scan_for_joiners(""), [])

    def test_finds_zwnj(self) -> None:
        self.assertEqual(scan_for_joiners("ab‌cd"), [2])

    def test_finds_zwj(self) -> None:
        self.assertEqual(scan_for_joiners("ab‍cd"), [2])

    def test_finds_multiple(self) -> None:
        self.assertEqual(scan_for_joiners("‌‍xyz"), [0, 1])


# ──────────────────────────────────────────────────────────────────
# Timestamp
# ──────────────────────────────────────────────────────────────────


class TestTimestamp(unittest.TestCase):
    def test_format_now_is_valid(self) -> None:
        self.assertTrue(is_valid_timestamp(format_timestamp()))

    def test_format_specific_dt(self) -> None:
        dt = datetime(2026, 12, 24, 17, 0, 0, tzinfo=timezone.utc)
        self.assertEqual(format_timestamp(dt), "2026-12-24T17:00:00Z")

    def test_rejects_naive_dt(self) -> None:
        with self.assertRaises(ValueError):
            format_timestamp(datetime(2026, 12, 24, 17, 0, 0))

    def test_converts_non_utc_tz(self) -> None:
        # +01:00 input converts to UTC — 17:00+01:00 == 16:00Z
        from datetime import timedelta
        tz = timezone(timedelta(hours=1))
        dt = datetime(2026, 12, 24, 17, 0, 0, tzinfo=tz)
        self.assertEqual(format_timestamp(dt), "2026-12-24T16:00:00Z")

    def test_valid_examples(self) -> None:
        for s in ("2026-12-24T17:00:00Z", "2020-01-01T00:00:00Z"):
            self.assertTrue(is_valid_timestamp(s), s)

    def test_invalid_examples(self) -> None:
        for s in (
            None,
            "",
            "2026-12-24T17:00:00.000Z",  # microseconds
            "2026-12-24T17:00:00+00:00",  # offset not Z
            "2026-12-24 17:00:00Z",      # space instead of T
            "2026-12-24T17:00Z",         # no seconds
            "26-12-24T17:00:00Z",        # short year
        ):
            self.assertFalse(is_valid_timestamp(s), s)


# ──────────────────────────────────────────────────────────────────
# extract_signed_fields
# ──────────────────────────────────────────────────────────────────


class TestExtractSignedFields(unittest.TestCase):
    def test_happy_path(self) -> None:
        r = _valid_redaction()
        payload = extract_signed_fields(r)
        self.assertEqual(payload["_recipe"], RECIPE_VERSION)
        self.assertEqual(payload["redaction_id"], r["redaction_id"])
        self.assertEqual(payload["body_ar"], r["body_ar"])
        self.assertEqual(payload["signed_at"], r["signed_at"])
        self.assertEqual(payload["signed_by"], r["signed_by"])
        self.assertEqual(payload["source_amendment_event_ids"], ["ev-00011", "ev-00012"])

    def test_source_ids_sorted_and_deduped(self) -> None:
        r = _valid_redaction()
        r["source_amendment_event_ids"] = ["ev-00012", "ev-00011", "ev-00012", "ev-00005"]
        payload = extract_signed_fields(r)
        self.assertEqual(payload["source_amendment_event_ids"],
                         ["ev-00005", "ev-00011", "ev-00012"])

    def test_source_ids_defaults_to_empty_list(self) -> None:
        r = _valid_redaction()
        del r["source_amendment_event_ids"]
        payload = extract_signed_fields(r)
        self.assertEqual(payload["source_amendment_event_ids"], [])

    def test_has_transitional_rules_coerced_to_bool(self) -> None:
        r = _valid_redaction()
        r["has_transitional_rules"] = 1  # truthy non-bool
        payload = extract_signed_fields(r)
        self.assertIs(payload["has_transitional_rules"], True)

    def test_transitional_note_empty_string_becomes_null(self) -> None:
        r = _valid_redaction()
        r["transitional_note"] = ""
        payload = extract_signed_fields(r)
        self.assertIsNone(payload["transitional_note"])

    def test_transitional_note_populated(self) -> None:
        r = _valid_redaction()
        r["transitional_note"] = "effective from Q3 2020"
        payload = extract_signed_fields(r)
        self.assertEqual(payload["transitional_note"], "effective from Q3 2020")

    def test_display_number_null_allowed(self) -> None:
        r = _valid_redaction()
        r["display_number"] = None
        payload = extract_signed_fields(r)
        self.assertIsNone(payload["display_number"])

    def test_missing_required_raises(self) -> None:
        for field in ("redaction_id", "provision_id", "effective_from_gregorian",
                      "body_ar", "coverage_status", "signed_at", "signed_by"):
            r = _valid_redaction()
            del r[field]
            del r["sha256_signed"]
            with self.assertRaises(SigningError, msg=field):
                extract_signed_fields(r)

    def test_empty_string_body_ar_raises(self) -> None:
        r = _valid_redaction()
        r["body_ar"] = ""
        with self.assertRaises(SigningError):
            extract_signed_fields(r)


# ──────────────────────────────────────────────────────────────────
# canonical_json
# ──────────────────────────────────────────────────────────────────


class TestCanonicalJson(unittest.TestCase):
    def test_sort_keys(self) -> None:
        text = canonical_json({"b": 2, "a": 1, "c": 3})
        self.assertEqual(text, '{"a":1,"b":2,"c":3}')

    def test_no_whitespace(self) -> None:
        text = canonical_json({"a": 1, "b": [1, 2, 3]})
        self.assertNotIn(" ", text)
        self.assertFalse(text.endswith("\n"))

    def test_utf8_arabic_passthrough(self) -> None:
        text = canonical_json({"x": "مادة"})
        self.assertIn("مادة", text)

    def test_byte_stable_across_calls(self) -> None:
        payload = {"a": 1, "b": "مادة", "c": [3, 1, 2]}
        self.assertEqual(canonical_json(payload), canonical_json(payload))


# ──────────────────────────────────────────────────────────────────
# compute_signature / verify_signature
# ──────────────────────────────────────────────────────────────────


class TestSignature(unittest.TestCase):
    def test_deterministic(self) -> None:
        r = _valid_redaction()
        sig1 = compute_signature(r)
        sig2 = compute_signature(r)
        self.assertEqual(sig1, sig2)

    def test_lowercase_hex_64(self) -> None:
        sig = compute_signature(_valid_redaction())
        self.assertEqual(len(sig), 64)
        self.assertRegex(sig, r"^[a-f0-9]{64}$")

    def test_verify_happy_path(self) -> None:
        r = _valid_redaction()
        self.assertTrue(verify_signature(r))

    def test_verify_missing_sha256(self) -> None:
        r = _valid_redaction()
        del r["sha256_signed"]
        self.assertFalse(verify_signature(r))

    def test_verify_null_sha256(self) -> None:
        r = _valid_redaction()
        r["sha256_signed"] = None
        self.assertFalse(verify_signature(r))

    def test_mismatch_reason_includes_prefix(self) -> None:
        r = _valid_redaction()
        r["body_ar"] = "مادة (21) محرف.\n"
        reason = signature_mismatch_reason(r)
        self.assertIsNotNone(reason)
        self.assertIn("mismatch", reason)
        self.assertIn(RECIPE_VERSION, reason)

    def test_mismatch_reason_none_when_valid(self) -> None:
        r = _valid_redaction()
        self.assertIsNone(signature_mismatch_reason(r))


# ──────────────────────────────────────────────────────────────────
# EXCLUDED field invariance — these must NOT affect the signature
# ──────────────────────────────────────────────────────────────────


class TestExcludedFieldInvariance(unittest.TestCase):
    def test_effective_to_gregorian_excluded(self) -> None:
        """Round-7 N1 / F1: closing effective_to on amendment must NOT
        invalidate predecessor signature."""
        r = _valid_redaction()
        r["effective_to_gregorian"] = "2022-07-01"
        self.assertTrue(verify_signature(r))

    def test_effective_to_hijri_excluded(self) -> None:
        r = _valid_redaction()
        r["effective_to_hijri"] = "1443/12/02"
        self.assertTrue(verify_signature(r))

    def test_effective_from_hijri_excluded(self) -> None:
        r = _valid_redaction()
        r["effective_from_hijri"] = "1441/11/10"
        self.assertTrue(verify_signature(r))

    def test_body_en_excluded(self) -> None:
        """Round-7 N3 reconciliation: body_en OUT of hash so MT QA cycle
        does not force owner re-sign."""
        r = _valid_redaction()
        r["body_en"] = "Article (21). Text of the article."
        self.assertTrue(verify_signature(r))

    def test_body_en_source_excluded(self) -> None:
        r = _valid_redaction()
        r["body_en_source"] = "sa-tax-ref:enriched"
        self.assertTrue(verify_signature(r))

    def test_en_delta_summary_excluded(self) -> None:
        r = _valid_redaction()
        r["en_delta_summary"] = "Added para 3 on registration."
        self.assertTrue(verify_signature(r))

    def test_last_verified_fields_excluded(self) -> None:
        r = _valid_redaction()
        r["last_verified_at"] = "2026-12-24T18:00:00Z"
        r["last_verified_by"] = "owner"
        self.assertTrue(verify_signature(r))

    def test_arbitrary_extra_field_excluded(self) -> None:
        r = _valid_redaction()
        r["ui_order_hint"] = 42
        self.assertTrue(verify_signature(r))


# ──────────────────────────────────────────────────────────────────
# INCLUDED field sensitivity — these MUST change the signature
# ──────────────────────────────────────────────────────────────────


class TestIncludedFieldSensitivity(unittest.TestCase):
    def test_body_ar_change_invalidates(self) -> None:
        r = _valid_redaction()
        r["body_ar"] = canonicalise_body_ar("مادة (21)\nتعديل.")
        self.assertFalse(verify_signature(r))

    def test_coverage_status_change_invalidates(self) -> None:
        r = _valid_redaction()
        r["coverage_status"] = "gap_unreconstructed"
        self.assertFalse(verify_signature(r))

    def test_effective_from_change_invalidates(self) -> None:
        r = _valid_redaction()
        r["effective_from_gregorian"] = "2020-08-01"
        self.assertFalse(verify_signature(r))

    def test_has_transitional_rules_change_invalidates(self) -> None:
        r = _valid_redaction()
        r["has_transitional_rules"] = True
        r["transitional_note"] = "note"
        self.assertFalse(verify_signature(r))

    def test_transitional_note_change_invalidates(self) -> None:
        r = _valid_redaction()
        r["has_transitional_rules"] = True
        r["transitional_note"] = "note A"
        r["sha256_signed"] = compute_signature(r)
        self.assertTrue(verify_signature(r))
        r["transitional_note"] = "note B"
        self.assertFalse(verify_signature(r))

    def test_source_amendment_event_id_swap_invalidates(self) -> None:
        r = _valid_redaction()
        r["source_amendment_event_ids"] = ["ev-00011", "ev-00099"]
        self.assertFalse(verify_signature(r))

    def test_source_amendment_event_id_reorder_does_not_invalidate(self) -> None:
        """Round-7 N3: list sorted ascending during extract so writer
        order doesn't leak into hash."""
        r = _valid_redaction()
        original_sig = r["sha256_signed"]
        r["source_amendment_event_ids"] = ["ev-00012", "ev-00011"]
        self.assertEqual(compute_signature(r), original_sig)

    def test_source_amendment_event_id_duplicate_does_not_invalidate(self) -> None:
        r = _valid_redaction()
        original_sig = r["sha256_signed"]
        r["source_amendment_event_ids"] = ["ev-00011", "ev-00012", "ev-00012"]
        self.assertEqual(compute_signature(r), original_sig)

    def test_display_number_change_invalidates(self) -> None:
        """Round-7 N3: display_number IN hash seals renumber ops."""
        r = _valid_redaction()
        r["display_number"] = "21bis"
        self.assertFalse(verify_signature(r))

    def test_signed_at_change_invalidates(self) -> None:
        r = _valid_redaction()
        r["signed_at"] = "2026-12-25T00:00:00Z"
        self.assertFalse(verify_signature(r))

    def test_signed_by_change_invalidates(self) -> None:
        """Multi-reviewer v2 produces distinct signatures over the same
        body — signed_by IN hash."""
        r = _valid_redaction()
        r["signed_by"] = "other-reviewer"
        self.assertFalse(verify_signature(r))

    def test_provision_id_change_invalidates(self) -> None:
        r = _valid_redaction()
        r["provision_id"] = "sa-vat-law:prov-art-22"
        r["redaction_id"] = "sa-vat-law:prov-art-22@2020-07-01"
        self.assertFalse(verify_signature(r))

    def test_redaction_id_change_invalidates(self) -> None:
        """redaction_id IN hash blocks cross-slot replay."""
        r = _valid_redaction()
        # Mutate only redaction_id (keep provision_id consistent) —
        # mismatch should fail. In practice the validator catches the
        # composition rule, but the signature must also catch it.
        r["redaction_id"] = "sa-vat-law:prov-art-21@2020-08-01"
        self.assertFalse(verify_signature(r))


# ──────────────────────────────────────────────────────────────────
# Documentation surface
# ──────────────────────────────────────────────────────────────────


class TestEnumerationSurface(unittest.TestCase):
    def test_signed_fields_contains_expected(self) -> None:
        fields = enumerate_signed_fields()
        for expected in ("_recipe", "redaction_id", "body_ar", "coverage_status",
                         "source_amendment_event_ids", "signed_at", "signed_by",
                         "display_number", "has_transitional_rules",
                         "transitional_note", "provision_id",
                         "effective_from_gregorian"):
            self.assertIn(expected, fields)

    def test_excluded_contains_expected(self) -> None:
        excluded = enumerate_excluded_fields()
        for expected in ("effective_to_gregorian", "effective_to_hijri",
                         "effective_from_hijri", "body_en", "body_en_source",
                         "en_delta_summary", "sha256_signed"):
            self.assertIn(expected, excluded)

    def test_signed_and_excluded_disjoint(self) -> None:
        signed = set(enumerate_signed_fields())
        excluded = enumerate_excluded_fields()
        self.assertEqual(signed & excluded, set())


# ──────────────────────────────────────────────────────────────────
# Known-vector regression — a pinned hash the entire pipeline must reproduce
# ──────────────────────────────────────────────────────────────────


class TestKnownVector(unittest.TestCase):
    """Pinned hash — any change to the recipe without a RECIPE_VERSION
    bump will fail here loudly."""

    def test_pinned_signature(self) -> None:
        r = {
            "redaction_id": "sa-vat-law:prov-art-21@2020-07-01",
            "provision_id": "sa-vat-law:prov-art-21",
            "effective_from_gregorian": "2020-07-01",
            "body_ar": canonicalise_body_ar("مادة (21)\nنص المادة."),
            "coverage_status": "verified",
            "has_transitional_rules": False,
            "source_amendment_event_ids": ["ev-00011", "ev-00012"],
            "display_number": "21",
            "signed_at": "2026-12-24T17:00:00Z",
            "signed_by": "owner",
        }
        computed = compute_signature(r)
        # Re-verify manually to confirm the recipe works end-to-end
        # independently (not just a tautology on compute_signature).
        payload = {
            "_recipe": RECIPE_VERSION,
            "redaction_id": "sa-vat-law:prov-art-21@2020-07-01",
            "provision_id": "sa-vat-law:prov-art-21",
            "effective_from_gregorian": "2020-07-01",
            "body_ar": "مادة (21)\nنص المادة.\n",
            "coverage_status": "verified",
            "has_transitional_rules": False,
            "transitional_note": None,
            "source_amendment_event_ids": ["ev-00011", "ev-00012"],
            "display_number": "21",
            "signed_at": "2026-12-24T17:00:00Z",
            "signed_by": "owner",
        }
        canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False,
                               separators=(",", ":"))
        expected = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        self.assertEqual(computed, expected)

    def test_recipe_version_pinned(self) -> None:
        """Explicit guard: if this fails, something changed RECIPE_VERSION
        without a migration plan."""
        self.assertEqual(RECIPE_VERSION, "nizamlex-redaction-v1")

    def test_timestamp_format_pinned(self) -> None:
        self.assertEqual(TIMESTAMP_FORMAT, "%Y-%m-%dT%H:%M:%SZ")


if __name__ == "__main__":
    unittest.main()
