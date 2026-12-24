"""Independent signature verifier (NZML-081 smoke scenario 4).

DO NOT import from src/pit/signing.py. The whole point of this module
is to reproduce the hash from the design-doc description alone, so a
recipe bug that passes signing.py's self-validation gets caught.

Design-doc §4 is the authoritative spec; this file is a faithful
hand-roll of it. If this verifier diverges from signing.py, at least
one side is wrong — and that's exactly what scenario 4 needs to flush
out.
"""
from __future__ import annotations

import hashlib
import json
import unicodedata
from typing import Any

RECIPE = "nizamlex-redaction-v1"

# Tatweel + invisible controls to strip at write time (design §4.1 step 3-4).
_STRIP_CHARS = (
    "ـ"   # Tatweel
    "﻿"   # BOM
    "​"   # ZWSP
    "‎"   # LRM
    "‏"   # RLM
    "؜"   # ALM
    "‪"   # LRE
    "‫"   # RLE
    "‬"   # PDF
    "‭"   # LRO
    "‮"   # RLO
    "⁦"   # LRI
    "⁧"   # RLI
    "⁨"   # FSI
    "⁩"   # PDI
    " "  # LINE SEPARATOR (cross-parser JSON drift)
    " "  # PARAGRAPH SEPARATOR
)
_STRIP = str.maketrans("", "", _STRIP_CHARS)


def _canon_ar(text: str) -> str:
    """Design §4.1 pipeline (post-round-7 Neon N1 fix), re-implemented
    from scratch WITHOUT importing signing.py. Same algorithm:
    NFKC → strip → NFKC → line-norm. The double NFKC is required for
    idempotence after presentation-form decomposition exposes combining
    marks that the strip pass can leave in non-canonical order.
    """
    if not text:
        return ""
    # Pass 1: fold presentation forms + NBSP.
    text = unicodedata.normalize("NFKC", text)
    # Strip Tatweel + invisible controls.
    text = text.translate(_STRIP)
    # Pass 2: re-sort combining marks after strip (idempotence).
    text = unicodedata.normalize("NFKC", text)
    # Line endings LAST.
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [ln.rstrip(" \t") for ln in text.split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    if not lines:
        return ""
    return "\n".join(lines) + "\n"


def _payload_for_hash(redaction: dict) -> dict:
    """Build the canonical payload per design §4.3.

    Keys that go into the hash (sorted alphabetically by the JSON
    serializer, documented here in design-doc order):
      _recipe, redaction_id, provision_id, effective_from_gregorian,
      body_ar, coverage_status, has_transitional_rules, transitional_note,
      source_amendment_event_ids, display_number, signed_at, signed_by.

    Note: body_ar is NOT re-normalised here. We hash the stored bytes
    (design §4.1 rationale: hash on disk, verify on disk).
    """
    def _req(key: str) -> Any:
        v = redaction.get(key)
        if v in (None, ""):
            raise ValueError(f"independent_verifier: missing required `{key}`")
        return v

    note = redaction.get("transitional_note")
    if note == "":
        note = None
    src_ids = sorted(set(redaction.get("source_amendment_event_ids") or []))
    payload = {
        "_recipe": RECIPE,
        "redaction_id": _req("redaction_id"),
        "provision_id": _req("provision_id"),
        "effective_from_gregorian": _req("effective_from_gregorian"),
        "body_ar": _req("body_ar"),
        "coverage_status": _req("coverage_status"),
        "has_transitional_rules": bool(redaction.get("has_transitional_rules", False)),
        "transitional_note": note,
        "source_amendment_event_ids": src_ids,
        "display_number": redaction.get("display_number"),
        "signed_at": _req("signed_at"),
        "signed_by": _req("signed_by"),
    }
    return payload


def independent_signature(redaction: dict) -> str:
    """Compute the sha256_signed hex digest WITHOUT importing signing.py."""
    payload = _payload_for_hash(redaction)
    # Canonical JSON per design §4.2.
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def verify(redaction: dict) -> tuple[bool, str]:
    """(ok, reason). reason is empty when ok."""
    recorded = redaction.get("sha256_signed") or ""
    if not recorded:
        return False, "no sha256_signed on record"
    try:
        expected = independent_signature(redaction)
    except ValueError as exc:
        return False, str(exc)
    if expected != recorded:
        return False, f"recorded={recorded[:16]}… expected={expected[:16]}… (recipe={RECIPE})"
    body_ar = redaction.get("body_ar") or ""
    if body_ar and _canon_ar(body_ar) != body_ar:
        return False, "body_ar is not in canonical form (independent recomputation would drift)"
    return True, ""
