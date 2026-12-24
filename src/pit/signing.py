"""Canonical signing primitives for PIT redactions (NZML-081).

Single source of truth for the `sha256_signed` recipe. Imported by:
  - scripts/review_server.py  (writer — produces the signature)
  - src/validate/pit_schema.py (invariant — rejects malformed signatures)
  - src/render/pit_viewer.py   (build-time gate — verifies on every build)
  - scripts/revoke_adjudication.py (revocation CLI — clears signature)

Design doc: docs/nzml-081-g6-review-tool-design.md §4.

Recipe (v1):
  1. Normalise body_ar at WRITE time (NFKC + strip Tatweel/BOM/ZWSP/bidi).
  2. Hash the stored bytes verbatim — zero transformation at verify time.
  3. Canonical JSON: sort_keys=True, ensure_ascii=False, no whitespace.
  4. Exclude from hash: effective_to_*, effective_from_hijri, body_en*,
     en_delta_summary, sha256_signed itself. Rationale in design doc §4.4.
  5. Include `_recipe` field in payload for recipe versioning.
  6. Timestamp format strict: "%Y-%m-%dT%H:%M:%SZ" (UTC, seconds precision,
     literal Z).

Hard rules (Round-7 triangulation findings; do NOT change without re-review):
  - body_ar uses NFKC, not NFC — NFC does not fold Arabic Presentation
    Forms U+FB50-FDFF / U+FE70-FEFF (Neon round-7 N3).
  - body_en is OUT of this signature — translation layer, future additive
    sha256_en_signed (Neon round-7 N3 / Fable round-7 F3 reconciliation).
  - effective_to_gregorian is OUT — null→date closure by successor would
    otherwise invalidate predecessor signatures (Neon N1 / Fable F1).
  - ZWJ/ZWNJ (U+200C/U+200D) are flagged, NOT stripped — they can carry
    semantic weight in Arabic (e.g. preserving glyph joining intent).
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import datetime, timezone

# ──────────────────────────────────────────────────────────────────
# Recipe versioning
# ──────────────────────────────────────────────────────────────────

RECIPE_VERSION = "nizamlex-redaction-v1"
"""Stamped into every signed payload. Verifiers dispatch on this
so that a v2 recipe never forces mass re-sign of v1 redactions."""

TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
"""Strict — no microseconds, no offset. Enforced in validator too."""

# ──────────────────────────────────────────────────────────────────
# Unicode strip sets
# ──────────────────────────────────────────────────────────────────

_TATWEEL = "ـ"  # typographic justification, zero semantic value

_INVISIBLE_CONTROLS = (
    "﻿"  # BOM
    "​"  # ZWSP
    "‎"  # LRM
    "‏"  # RLM
    "؜"  # ALM (Arabic Letter Mark)
    "‪"  # LRE
    "‫"  # RLE
    "‬"  # PDF (pop directional formatting)
    "‭"  # LRO
    "‮"  # RLO
    "⁦"  # LRI
    "⁧"  # RLI
    "⁨"  # FSI
    "⁩"  # PDI
    # N10 fix: cross-parser JSON drift. Go's encoding/json unconditionally
    # escapes U+2028 / U+2029; Python json.dumps(ensure_ascii=False) emits
    # them raw. Strip at canonicalise time so Python signature matches
    # Go / Node JCS reference verifier.
    " "  # LINE SEPARATOR
    " "  # PARAGRAPH SEPARATOR
)

_STRIP_TRANSLATION = str.maketrans("", "", _TATWEEL + _INVISIBLE_CONTROLS)

_FLAGGED_JOINERS = frozenset(("‌", "‍"))  # ZWNJ, ZWJ
"""Not stripped — caller may log a warning if these appear in input."""

# Characters that signal a BOM-at-start corruption we should drop early.
_BOM_PREFIX = "﻿"


# ──────────────────────────────────────────────────────────────────
# Canonicalisation
# ──────────────────────────────────────────────────────────────────


def _normalise_line_endings(text: str) -> str:
    """CRLF/CR → LF; strip trailing whitespace per line; exactly one
    trailing newline. Returns empty string unchanged."""
    if not text:
        return text
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip(" \t") for line in text.split("\n")]
    # Trim trailing empty lines, then add exactly one.
    while lines and lines[-1] == "":
        lines.pop()
    if not lines:
        return ""
    return "\n".join(lines) + "\n"


def canonicalise_body_ar(text: str) -> str:
    """Normalise Arabic body text to its on-disk canonical form.

    Pipeline (design doc §4.1 + round-7-post-impl Neon N1 fix):
      1. NFKC pass 1 — folds Arabic Presentation Forms U+FB50-FDFF /
         U+FE70-FEFF (U+FE77 shadda+fatha medial decomposes to
         U+0640 Tatweel + U+064E Fatha) and NBSP U+00A0 → U+0020.
      2. Strip Tatweel U+0640 + invisible bidi/BOM/ZWSP controls.
      3. NFKC pass 2 — restores canonical combining-mark order AFTER
         strip exposes newly-adjacent marks. Required for idempotence:
         without this pass `canonicalise(canonicalise(x))` can swap
         shadda/fatha order (classes 33 vs 30) and break the signature
         on the second validator read.
      4. Line endings: CRLF/CR → LF; strip trailing WS per line; exactly
         one trailing \n.
      5. ZWJ U+200D / ZWNJ U+200C preserved (flag via scan_for_joiners).

    Deterministic + idempotent + commutative-with-line-norm:
    canonicalise_body_ar(canonicalise_body_ar(x)) == canonicalise_body_ar(x)
    for every input, including:
      - shadda+medial-form sequences (U+0651 + U+FE77)
      - NBSP (U+00A0)
      - RLM (U+200F) / LRM (U+200E) at any position
      - Alef variants with trailing Tatweel + combining mark
    """
    if not text:
        return ""
    # Pass 1: fold Arabic Presentation Forms + NBSP-like compatibility.
    text = unicodedata.normalize("NFKC", text)
    # Strip Tatweel + invisible controls. This can leave combining marks
    # adjacent in non-canonical order (shadda/fatha), fixed by pass 2.
    text = text.translate(_STRIP_TRANSLATION)
    # Pass 2: re-sort combining marks after strip. REQUIRED for idempotence.
    text = unicodedata.normalize("NFKC", text)
    # Line endings AFTER both NFKC passes so NFKC can't re-introduce
    # NBSP/compatibility whitespace that line-norm would have missed.
    text = _normalise_line_endings(text)
    return text


def canonicalise_body_en(text: str | None) -> str | None:
    """Normalise English body text. NFC + LF line endings; no folding
    of presentation forms (not needed for Latin script)."""
    if text is None:
        return None
    if not text:
        return ""
    text = unicodedata.normalize("NFC", text)
    text = _normalise_line_endings(text)
    return text


def canonicalise_note(text: str | None) -> str | None:
    """Normalise a short note field (transitional_note, landmark_reason,
    en_delta_summary). Same pipeline as body_en (NFC + LF)."""
    return canonicalise_body_en(text)


def scan_for_joiners(text: str) -> list[int]:
    """Return positions of ZWJ/ZWNJ in text. Callers (e.g. extractor,
    review server) may surface a warning so the owner can confirm the
    joiner's semantic intent. Not an error — joiners CAN be meaningful."""
    if not text:
        return []
    return [i for i, ch in enumerate(text) if ch in _FLAGGED_JOINERS]


def format_timestamp(dt: datetime | None = None) -> str:
    """Produce a `%Y-%m-%dT%H:%M:%SZ` UTC timestamp. Default: now.
    Raises on naive-local dt (must be UTC-aware or None)."""
    if dt is None:
        dt = datetime.now(timezone.utc)
    elif dt.tzinfo is None:
        raise ValueError("format_timestamp requires UTC-aware datetime or None")
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.strftime(TIMESTAMP_FORMAT)


def is_valid_timestamp(s: str | None) -> bool:
    """Strict check: matches %Y-%m-%dT%H:%M:%SZ exactly."""
    return bool(s and TIMESTAMP_RE.match(s))


# ──────────────────────────────────────────────────────────────────
# Signed payload construction + hashing
# ──────────────────────────────────────────────────────────────────

# Fields in the signed payload. Order here is DOCUMENTATION only;
# canonical_json sort_keys reorders alphabetically on serialisation.
_SIGNED_FIELDS = (
    "_recipe",
    "redaction_id",
    "provision_id",
    "effective_from_gregorian",
    "body_ar",
    "coverage_status",
    "has_transitional_rules",
    "transitional_note",
    "source_amendment_event_ids",
    "display_number",
    "signed_at",
    "signed_by",
)

# Fields explicitly excluded from the hash, for documentation + sanity
# check at extract time. See design doc §4.4.
_EXCLUDED_FIELDS = frozenset(
    (
        "effective_to_gregorian",
        "effective_to_hijri",
        "effective_from_hijri",
        "body_en",
        "body_en_source",
        "en_delta_summary",
        "sha256_signed",
        # Validator-informational fields that may live on the record:
        "last_verified_at",
        "last_verified_by",
        # H3 post-round-7: on-disk marker of which recipe signed this
        # record; NOT in the hash because bumping the recipe would then
        # invalidate every past signature.
        "sig_recipe",
    )
)


class SigningError(Exception):
    """Raised when the recipe cannot run (missing required fields,
    malformed input)."""


def extract_signed_fields(redaction: dict) -> dict:
    """Build the canonical payload that gets hashed.

    - Requires redaction_id, provision_id, effective_from_gregorian,
      body_ar, coverage_status, signed_at, signed_by.
    - Pulls display_number if present (required for renumber ops but
      not every redaction has it).
    - source_amendment_event_ids defaults to [] if absent.
    - has_transitional_rules defaults to False; transitional_note
      defaults to null (NOT empty string — see design doc §4.3).
    - _recipe is injected unconditionally from RECIPE_VERSION.

    Raises SigningError on missing required fields.
    """
    required = (
        "redaction_id",
        "provision_id",
        "effective_from_gregorian",
        "body_ar",
        "coverage_status",
        "signed_at",
        "signed_by",
    )
    missing = [f for f in required if redaction.get(f) in (None, "")]
    if missing:
        raise SigningError(
            f"extract_signed_fields: missing required {missing} "
            f"(redaction_id={redaction.get('redaction_id', '<?>')})"
        )

    payload: dict = {"_recipe": RECIPE_VERSION}
    for field in _SIGNED_FIELDS:
        if field == "_recipe":
            continue
        if field == "has_transitional_rules":
            payload[field] = bool(redaction.get(field, False))
        elif field == "transitional_note":
            note = redaction.get(field)
            # Treat empty string the same as null (null canonical form).
            payload[field] = note if (note is not None and note != "") else None
        elif field == "source_amendment_event_ids":
            ids = list(redaction.get(field) or [])
            # Sort ascending unique — deterministic regardless of
            # on-disk order.
            payload[field] = sorted(set(ids))
        elif field == "display_number":
            payload[field] = redaction.get(field)  # may be null
        else:
            payload[field] = redaction[field]
    return payload


def canonical_json(payload: dict) -> str:
    """JSON serialisation that is byte-stable across Python and
    cross-language verifiers.

    sort_keys=True: alphabetical key order.
    ensure_ascii=False: Arabic bytes stay UTF-8 (matches on-disk form).
    separators=(",", ":"): zero whitespace.
    No trailing newline.
    """
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def compute_signature(redaction: dict) -> str:
    """Compute the canonical sha256_signed hex digest for a redaction."""
    payload = extract_signed_fields(redaction)
    canonical = canonical_json(payload)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def verify_signature(redaction: dict) -> bool:
    """True iff the redaction carries a non-null sha256_signed that
    matches the recomputation for its declared sig_recipe.

    H3 fix (Neon round-7 post-impl N6): the hash recipe is versioned.
    v1 redactions carry `sig_recipe: "nizamlex-redaction-v1"` on disk;
    missing field falls back to v1 for back-compat with the test fixture
    that predates this field.
    """
    recorded = redaction.get("sha256_signed")
    if not recorded:
        return False
    recipe = redaction.get("sig_recipe", RECIPE_VERSION)
    # v1 is the only recipe implemented today; a v2 would dispatch here.
    if recipe != RECIPE_VERSION:
        return False
    try:
        expected = compute_signature(redaction)
    except SigningError:
        return False
    return expected == recorded


def signature_mismatch_reason(redaction: dict) -> str | None:
    """Explain WHY verify_signature returned False.
    Returns None if the signature is valid or if there is no signature.
    """
    recorded = redaction.get("sha256_signed")
    if not recorded:
        return None
    try:
        expected = compute_signature(redaction)
    except SigningError as exc:
        return f"signing error: {exc}"
    if expected == recorded:
        return None
    return (
        f"signature mismatch: recorded={recorded[:16]}... "
        f"expected={expected[:16]}... (recipe={RECIPE_VERSION})"
    )


# ──────────────────────────────────────────────────────────────────
# Self-check surface for validator integration
# ──────────────────────────────────────────────────────────────────


def body_ar_is_canonical(text: str) -> bool:
    """True iff canonicalise_body_ar(text) == text (idempotent form).

    Validator uses this on every stored body_ar so a non-canonical body
    can never be signed (its hash would depend on a transformation
    unknown to downstream verifiers)."""
    return canonicalise_body_ar(text) == text


def enumerate_excluded_fields() -> frozenset[str]:
    """Documentation surface: which fields are explicitly OUTSIDE the
    hash. Useful for validator + audit scripts."""
    return _EXCLUDED_FIELDS


def enumerate_signed_fields() -> tuple[str, ...]:
    """Documentation surface: which fields go INTO the hash."""
    return _SIGNED_FIELDS
