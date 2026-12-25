"""PIT schema v2 validator (NZML-080).

Checks data/pit/* against the invariants in Master Plan v2 §Data model v2
without an external jsonschema dependency (keeps supply-chain surface
at zero). The JSON Schema files under data/pit/schema/ remain
authoritative documentation; this module enforces the subset the
production build cares about.

Invariants enforced at validator level:
  1. Required fields present per entity.
  2. Enum values valid (kind / operation / coverage_status /
     target_status / binding_confidence / binding_method / case_class).
  3. ID uniqueness per entity list (NZML-080 round-6 N3).
  4. Monotonic effective_from per provision_id (strictly increasing).
  5. No unintended overlap or gap between adjacent redactions.
  6. has_transitional_rules == true implies transitional_note non-empty.
  7. coverage_status == "verified" implies body_ar non-empty;
     gap_unreconstructed may carry empty body_ar (NZML-080 round-6 N5).
  8. When body_en is null and coverage_status == "verified",
     en_delta_summary must be non-empty (NZML-082 Option C proviso 3).
  9. Procedural decisions carry no tax period and no redaction binding.
  10. Low-confidence bindings must be target_status == "act_only".
  11. Royal Order A/638 (VAT 5%→15%) must have kind == "royal_order".
  12. target_status == "pending_1b" requires non-null target_instrument.
  13. resolved + substantive + period_defined requires non-empty
      applicable_redaction_ids.
  14. sha256_signed non-null implies signed_at + signed_by non-null
      (NZML-080 round-6 N6).
  15. redaction_id must compose as `<provision_id>@<effective_from>`
      (NZML-080 round-6 N8).
  16. Binding redaction/provision prefix consistency (NZML-080 round-6 N4c).
  17. target_act must be a prefix of target_provision_ids members
      (NZML-080 round-6 N4d).
  18. disputed_period_end >= disputed_period_start when both set
      (NZML-080 round-6 N4e).
  19. provision_id prefix must match act_id (NZML-080 round-6 N2).
  20. act_succession predecessor_act_id != successor_act_id (N2).
  21. is_landmark_en == true implies landmark_reason non-empty.
  22. Binding target_act must share the tax group of the act that
      `data/pit/act_prefix_map.json` assigns to the decision (per-decision
      override first, then prefix). Unknown or ambiguous prefixes such as
      VA- (VAT + excise + RETT appeals) warn only (NZML-087a).

Invariants enforced OUTSIDE validator level (git / CI / design):
  - Signed-redaction immutability is a git commit-hook concern, NOT
    this validator's job. A planned pre-commit hook or CI step must
    diff `sha256_signed` fields between HEAD and the pending commit and
    reject any change. Until that hook ships it is enforced by
    convention (see docs/pit-pivot-master-plan-v2-2026-12-23.md
    §Validation §G6).
  - Instrument-effects↔redaction cross-check ("every effect on act X
    has at least one redaction attributed to its instrument") is a
    WARN-level check deferred (NZML-080 round-6 gap 5) until real
    data accumulates — warns on empty data would be noise.

CI integration planned in scripts/release.py (NZML-090 landing).
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

# Allow direct execution (`python3 src/validate/pit_schema.py`).
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.pit.hijri import lookup as hijri_lookup
from src.pit.signing import (
    body_ar_is_canonical,
    is_valid_timestamp,
    signature_mismatch_reason,
    verify_signature,
)

ROOT = Path(__file__).resolve().parents[2]
PIT_DIR = ROOT / "data" / "pit"


INSTRUMENT_KINDS = {
    "royal_decree",
    "royal_order",
    "com_resolution",
    "ministerial_resolution",
    "board_resolution",
    "governor_decision",
    "circular",
}

EFFECT_KINDS = {"enacts", "amends", "repeals", "supersedes"}
# NZML-080 round-6 C1 fix: add "enact" operation so an original R_0 can
# anchor to its enacting instrument via a canonical amendment_event
# (closes the audit-trail gap on ~40 unamended original articles).
EVENT_OPERATIONS = {"enact", "replace", "insert", "delete", "renumber"}
COVERAGE_STATUSES = {"verified", "gap_unreconstructed", "not_yet_enacted", "repealed"}
TARGET_STATUSES = {"resolved", "pending_1b", "act_only"}
BINDING_CONFIDENCES = {"high", "med", "low"}
BINDING_METHODS = {"regex_v1", "llm_v1", "manual"}
CASE_CLASSES = {"substantive", "procedural"}


# NZML-080 round-6 C2 fix: canonical act_id registry.
# Loaded from data/pit/acts.json at module load. Every act_id used in
# any PIT entity must resolve to an entry here (canonical or legacy_ids).
# Guards against silent slug drift between production (`sa-vat-law-m113`)
# and PIT internal (`sa-vat-law`).
_ACTS_REGISTRY_PATH = PIT_DIR / "acts.json"
ACTS_REGISTRY: dict[str, dict] = {}
LEGACY_TO_CANONICAL: dict[str, str] = {}
try:
    with _ACTS_REGISTRY_PATH.open() as _f:
        _acts_data = json.load(_f)
    ACTS_REGISTRY = (_acts_data or {}).get("acts", {}) or {}
    for _canonical, _entry in ACTS_REGISTRY.items():
        for _legacy in _entry.get("legacy_ids", []) or []:
            LEGACY_TO_CANONICAL[_legacy] = _canonical
except (FileNotFoundError, OSError, json.JSONDecodeError) as _acts_exc:
    print(f"[pit_schema warn] could not load acts.json: {_acts_exc}")


def _resolve_act_id(act_id: str | None) -> str | None:
    """Return canonical form of `act_id`, or None if unknown.

    Accepts either canonical form (`sa-vat-law`) or legacy form
    (`sa-vat-law-m113` from pre-NZML-080 production JSON)."""
    if not act_id:
        return None
    if act_id in ACTS_REGISTRY:
        return act_id
    return LEGACY_TO_CANONICAL.get(act_id)


# NZML-087a: decision prefix → act map, hand-audited on the GSTC corpus.
_PREFIX_MAP_PATH = PIT_DIR / "act_prefix_map.json"
ACT_PREFIX_MAP: dict[str, str] = {}
DECISION_ACT_OVERRIDES: dict[str, dict] = {}
try:
    with _PREFIX_MAP_PATH.open() as _f:
        _prefix_data = json.load(_f)
    ACT_PREFIX_MAP = _prefix_data["map"]
    DECISION_ACT_OVERRIDES = _prefix_data["decision_overrides"]
except (OSError, json.JSONDecodeError, KeyError) as _prefix_exc:
    print(f"[pit_schema warn] could not load act_prefix_map.json: {_prefix_exc!r}")

# Matches `gstc-tvac-v-114985-2022`, `gstc-vj-2022-1464` and `V-114985-2022`.
_DECISION_ID_RE = re.compile(r"^(?:gstc-(?:[a-z]+-)?)?([a-z]+-)(\d[\d-]*)", re.IGNORECASE)


def _expected_act_for_decision(decision_id: str | None) -> str | None:
    """Return the act implied by a decision ID, or None if undetermined."""
    m = _DECISION_ID_RE.match(decision_id or "")
    if not m:
        return None
    prefix = m.group(1).upper()
    override = DECISION_ACT_OVERRIDES.get(prefix + m.group(2).rstrip("-"))
    return override["target_act"] if override else ACT_PREFIX_MAP.get(prefix)


def _act_group(act_id: str | None) -> str | None:
    return ACTS_REGISTRY.get(_resolve_act_id(act_id) or "", {}).get("group")


class PITValidationError(Exception):
    pass


def _check_required(obj: dict, fields: list[str], where: str, errors: list[str]) -> None:
    for f in fields:
        if f not in obj:
            errors.append(f"{where}: missing required field `{f}`")


INSTRUMENT_EFFECTIVE_BASES = {
    "explicit_date",
    "publication_date",
    "pub_plus_15_days",
    "pub_plus_30_days",
    "pub_plus_90_days",
    "pub_plus_180_days",
    "fiscal_year_start",
    "retroactive",
    "local_law_commencement",  # a treaty that applies once the state's own law is in force
}


def validate_instrument(ins: dict, errors: list[str]) -> None:
    where = f"instrument {ins.get('instrument_id', '<?>')}"
    _check_required(ins, ["instrument_id", "kind", "decree_number", "effects"], where, errors)
    kind = ins.get("kind")
    if kind not in INSTRUMENT_KINDS:
        errors.append(f"{where}: kind `{kind}` not in enum {sorted(INSTRUMENT_KINDS)}")
    # A/638 must be royal_order (NZML-083 G1 must include this; schema was
    # fail-closed in v1 refactor because v1's enum lacked royal_order).
    if ins.get("decree_number") == "A/638" and kind != "royal_order":
        errors.append(
            f"{where}: A/638 (VAT 5%→15%) must have kind == 'royal_order', got `{kind}`"
        )
    for i, eff in enumerate(ins.get("effects") or []):
        if "act_id" not in eff or "kind" not in eff:
            errors.append(f"{where}.effects[{i}]: missing act_id or kind")
            continue
        if eff["kind"] not in EFFECT_KINDS:
            errors.append(
                f"{where}.effects[{i}]: kind `{eff['kind']}` not in {sorted(EFFECT_KINDS)}"
            )
    if ins.get("is_landmark_en") and not ins.get("landmark_reason"):
        errors.append(f"{where}: is_landmark_en == true requires landmark_reason text")
    # NZML-083a: effective_from_basis enum + Hijri lookup precondition.
    basis = ins.get("effective_from_basis")
    if basis is not None and basis not in INSTRUMENT_EFFECTIVE_BASES:
        errors.append(
            f"{where}: effective_from_basis `{basis}` not in {sorted(INSTRUMENT_EFFECTIVE_BASES)}"
        )
    if basis == "retroactive" and not ins.get("is_retroactive"):
        errors.append(
            f"{where}: effective_from_basis='retroactive' requires is_retroactive=true"
        )
    # Hijri→Gregorian lookup gate: when effective_from_hijri is set, the
    # Gregorian equivalent must come from the pinned UQN calendar
    # (data/calendar/uqn_hijri_gregorian.json), not from a linear
    # converter. Drift corrupts redaction_id + sha256_signed.
    h = ins.get("effective_from_hijri")
    g = ins.get("effective_from_gregorian")
    if h:
        g_lookup = hijri_lookup(h)
        if g_lookup is None:
            errors.append(
                f"{where}: effective_from_hijri `{h}` not in "
                "data/calendar/uqn_hijri_gregorian.json — add the row with "
                "provenance (NZML-083a) before registering this instrument"
            )
        elif g and g != g_lookup:
            errors.append(
                f"{where}: effective_from_gregorian `{g}` disagrees with "
                f"official UQN table (`{g_lookup}` for Hijri `{h}`) — "
                "do not override a linear converter against the table"
            )


EXTRACTION_METHODS = {"haiku_v1", "sonnet_v1", "opus_v1", "manual", "pdftotext_v1"}


def validate_amendment_event(ev: dict, errors: list[str]) -> None:
    where = f"amendment_event {ev.get('event_id', '<?>')}"
    _check_required(
        ev,
        ["event_id", "instrument_id", "provision_id", "operation", "extraction_method", "verified"],
        where,
        errors,
    )
    if ev.get("operation") not in EVENT_OPERATIONS:
        errors.append(
            f"{where}: operation `{ev.get('operation')}` not in {sorted(EVENT_OPERATIONS)}"
        )
    em = ev.get("extraction_method")
    if em is not None and em not in EXTRACTION_METHODS:
        errors.append(f"{where}: extraction_method `{em}` not in {sorted(EXTRACTION_METHODS)}")
    # verified == true requires verified_by + verified_at (NZML-080 round-6 §5).
    if ev.get("verified"):
        if not ev.get("verified_by"):
            errors.append(f"{where}: verified == true requires verified_by non-null")
        if not ev.get("verified_at"):
            errors.append(f"{where}: verified == true requires verified_at non-null")
        # NZML-081 round-7 N3 / F13: strict timestamp format on verified_at.
        va = ev.get("verified_at")
        if va and not is_valid_timestamp(va):
            errors.append(
                f"{where}: verified_at `{va}` must match %Y-%m-%dT%H:%M:%SZ "
                "(UTC, seconds precision, literal Z)"
            )
    # Pedagogy / mis-training guard (NZML-080 round-6 H2 fix): ONLY inspect
    # the enacting clause *before* the opening quote `«`. Real whole-article
    # rewrites routinely reference `الفقرة` *inside* the replacement body.
    scope = ev.get("amended_scope") or "whole"
    quoted = ev.get("quoted_amendment_text_ar") or ""
    enacting_clause = quoted.split("«", 1)[0] if "«" in quoted else quoted
    if scope == "whole" and "الفقرة" in enacting_clause:
        errors.append(
            f"{where}: amended_scope == 'whole' but the enacting clause mentions الفقرة — "
            "scope must be `para:<N>` to agree with the enacting clause"
        )
    # NZML-080 round-6 H2: renumber requires from/to display numbers.
    op = ev.get("operation")
    if op == "renumber":
        if not ev.get("from_display_number"):
            errors.append(f"{where}: operation=renumber requires from_display_number")
        if not ev.get("to_display_number"):
            errors.append(f"{where}: operation=renumber requires to_display_number")


def validate_redaction(r: dict, errors: list[str]) -> None:
    where = f"redaction {r.get('redaction_id', '<?>')}"
    _check_required(
        r,
        ["redaction_id", "provision_id", "effective_from_gregorian", "body_ar", "coverage_status"],
        where,
        errors,
    )
    cov = r.get("coverage_status")
    if cov not in COVERAGE_STATUSES:
        errors.append(f"{where}: coverage_status `{cov}` not in {sorted(COVERAGE_STATUSES)}")
    # NZML-082 Option C proviso 3: null body_en + verified coverage ⇒
    # en_delta_summary must exist and be non-empty.
    if cov == "verified" and not r.get("body_en") and not (r.get("en_delta_summary") or "").strip():
        errors.append(
            f"{where}: body_en is null and coverage_status is `verified` — en_delta_summary required (NZML-082 proviso 3)"
        )
    # Invariant: has_transitional_rules == true ⇒ transitional_note non-empty.
    if r.get("has_transitional_rules") and not (r.get("transitional_note") or "").strip():
        errors.append(
            f"{where}: has_transitional_rules == true requires transitional_note text, not just the bool flag"
        )
    # body_ar non-empty is required only when coverage_status == verified
    # (NZML-080 round-6 N5: gap_unreconstructed may carry empty body_ar —
    # that is the whole point of the gap-banner abstention mode).
    if cov == "verified" and not (r.get("body_ar") or "").strip():
        errors.append(f"{where}: verified redaction requires non-empty body_ar")
    # Date format sanity (N8): effective_from_gregorian must be parseable.
    ef = r.get("effective_from_gregorian")
    if ef:
        try:
            date.fromisoformat(ef)
        except (ValueError, TypeError):
            errors.append(f"{where}: effective_from_gregorian `{ef}` is not ISO-8601 date")
    # redaction_id composition (N8): must equal `<provision_id>@<effective_from_gregorian>`.
    rid = r.get("redaction_id") or ""
    pid = r.get("provision_id") or ""
    if rid and pid and ef and rid != f"{pid}@{ef}":
        errors.append(
            f"{where}: redaction_id `{rid}` does not match provision_id@effective_from "
            f"(`{pid}@{ef}`) — the per-act derived-view path depends on this composition"
        )
    # Signature-field coupling (N6): sha256_signed non-null ⇒ signed_at + signed_by non-null.
    sig = r.get("sha256_signed")
    if sig:
        # Hash format (lowercase hex of length 64).
        if not re.match(r"^[a-f0-9]{64}$", sig):
            errors.append(
                f"{where}: sha256_signed `{sig[:16]}…` must be 64-char lowercase hex"
            )
        if not r.get("signed_at"):
            errors.append(f"{where}: sha256_signed present but signed_at is null/missing")
        if not r.get("signed_by"):
            errors.append(f"{where}: sha256_signed present but signed_by is null/missing")
        # NZML-081 round-7 N3 / F13: strict timestamp format on signed_at.
        sa = r.get("signed_at")
        if sa and not is_valid_timestamp(sa):
            errors.append(
                f"{where}: signed_at `{sa}` must match %Y-%m-%dT%H:%M:%SZ "
                "(UTC, seconds precision, literal Z)"
            )
        # NZML-081 round-7 F3 / Fable principle: body_ar must be stored in
        # its canonical form. If verifier re-normalises, the on-disk bytes
        # drift from what the hash covers.
        body_ar = r.get("body_ar") or ""
        if body_ar and not body_ar_is_canonical(body_ar):
            errors.append(
                f"{where}: signed redaction body_ar is not in canonical form "
                "(run canonicalise_body_ar before signing; see src/pit/signing.py)"
            )
        # NZML-081 round-7 N3: source_amendment_event_ids stored sorted + unique
        # so writer order never leaks into the hash.
        src_ids = r.get("source_amendment_event_ids") or []
        if list(src_ids) != sorted(set(src_ids)):
            errors.append(
                f"{where}: source_amendment_event_ids must be stored sorted "
                f"ascending and unique (got {src_ids})"
            )
        # NZML-081 round-7 N3: signed redaction must actually verify.
        # (Catches recipe drift + any direct body_ar mutation that slipped past
        # the canonical-form check, such as whitespace that happens to round-trip.)
        if not verify_signature(r):
            reason = signature_mismatch_reason(r) or "unknown"
            errors.append(f"{where}: signature verification failed — {reason}")


def validate_monotonic_redactions(redactions: list[dict], errors: list[str]) -> None:
    """Invariant: effective_from per provision_id strictly increasing,
    with no unintended overlap between adjacent redactions.

    'Unintended' = we treat redaction_i.effective_to == redaction_(i+1).effective_from - 1 day
    as the correct contiguous arrangement. Explicit `null` effective_to on the
    latest redaction is allowed.
    """
    by_prov: dict[str, list[dict]] = {}
    for r in redactions:
        pid = r.get("provision_id")
        if not pid:
            continue
        by_prov.setdefault(pid, []).append(r)
    for pid, items in by_prov.items():
        # NZML-080 round-6 H3 fix: pre-filter non-string / null effective_from_gregorian
        # rows and emit errors for them explicitly, rather than crashing sort().
        bad_items = [x for x in items if not isinstance(x.get("effective_from_gregorian"), str)]
        for bi in bad_items:
            errors.append(
                f"provision `{pid}`: redaction `{bi.get('redaction_id', '<?>')}` has "
                f"non-string effective_from_gregorian `{bi.get('effective_from_gregorian')!r}`"
            )
        items_valid = [x for x in items if isinstance(x.get("effective_from_gregorian"), str)]
        try:
            items_sorted = sorted(items_valid, key=lambda x: x["effective_from_gregorian"])
        except (KeyError, TypeError):
            errors.append(f"provision `{pid}`: sort failed on effective_from_gregorian")
            continue
        for i in range(len(items_sorted) - 1):
            cur = items_sorted[i]
            nxt = items_sorted[i + 1]
            cur_from = cur["effective_from_gregorian"]
            nxt_from = nxt["effective_from_gregorian"]
            if cur_from >= nxt_from:
                errors.append(
                    f"provision `{pid}`: non-monotonic effective_from — "
                    f"{cur['redaction_id']} ({cur_from}) >= {nxt['redaction_id']} ({nxt_from})"
                )
            # Overlap check: cur.effective_to_gregorian must equal
            # (nxt.effective_from_gregorian - 1 day), OR null (and null is only
            # valid on the LAST entry, not an intermediate).
            cur_to = cur.get("effective_to_gregorian")
            if cur_to is None and i < len(items_sorted) - 1:
                errors.append(
                    f"provision `{pid}`: intermediate redaction {cur['redaction_id']} "
                    "has null effective_to_gregorian but is not the last in sequence"
                )
            elif cur_to is not None:
                # NZML-080 round-6 N9 fix: split date parses so errors blame
                # the correct record rather than always citing cur.
                try:
                    cur_to_d = date.fromisoformat(cur_to)
                except ValueError:
                    errors.append(
                        f"provision `{pid}`: unparseable effective_to_gregorian "
                        f"`{cur_to}` in {cur['redaction_id']}"
                    )
                    continue
                try:
                    nxt_from_d = date.fromisoformat(nxt_from)
                except ValueError:
                    errors.append(
                        f"provision `{pid}`: unparseable effective_from_gregorian "
                        f"`{nxt_from}` in {nxt['redaction_id']}"
                    )
                    continue
                if (nxt_from_d - cur_to_d).days != 1:
                    errors.append(
                        f"provision `{pid}`: gap or overlap between "
                        f"{cur['redaction_id']} (…{cur_to}) and "
                        f"{nxt['redaction_id']} ({nxt_from}…) — expected contiguous"
                    )


def validate_provision(p: dict, errors: list[str]) -> None:
    """NZML-080 round-6 N2 fix: provisions were loaded but never validated."""
    where = f"provision {p.get('provision_id', '<?>')}"
    _check_required(p, ["provision_id", "act_id", "display_number"], where, errors)
    # Convention: provision_id = "<act_id>:prov-<N>" — prefix must match act_id.
    pid = p.get("provision_id") or ""
    aid = p.get("act_id") or ""
    if ":" in pid:
        prefix = pid.split(":", 1)[0]
        if aid and prefix != aid:
            errors.append(
                f"{where}: provision_id prefix `{prefix}` does not match act_id `{aid}`"
            )


def validate_act_succession(s: dict, errors: list[str]) -> None:
    """NZML-080 round-6 N2 fix: act_successions were loaded but never validated."""
    pred = s.get("predecessor_act_id") or ""
    succ = s.get("successor_act_id") or ""
    where = f"act_succession {pred}->{succ}"
    _check_required(
        s, ["predecessor_act_id", "successor_act_id", "effective_from_gregorian"], where, errors
    )
    if pred and succ and pred == succ:
        errors.append(f"{where}: predecessor_act_id == successor_act_id (self-succession is not valid)")
    ef = s.get("effective_from_gregorian")
    if ef:
        try:
            date.fromisoformat(ef)
        except (ValueError, TypeError):
            errors.append(f"{where}: effective_from_gregorian `{ef}` is not ISO-8601 date")
    # article_correspondence sanity — old != new per row
    for i, row in enumerate(s.get("article_correspondence") or []):
        old = row.get("old_provision_id")
        new = row.get("new_provision_id")
        if old and new and old == new:
            errors.append(f"{where}.article_correspondence[{i}]: old == new ({old})")


def _check_unique(items: list[dict], key: str, where_prefix: str, errors: list[str]) -> None:
    """NZML-080 round-6 N3 fix: generic uniqueness check per entity.

    Duplicate ids would allow an append-only ledger to be effectively
    rewritten (`ev-00042` with different content than before). The
    monotonic-redactions check already catches duplicate (provision_id,
    effective_from) pairs; this catches the rest.
    """
    seen: dict[str, int] = {}
    for i, item in enumerate(items):
        k = item.get(key)
        if not k:
            continue
        if k in seen:
            errors.append(
                f"{where_prefix}[{i}]: duplicate {key} `{k}` (also at index {seen[k]})"
            )
        else:
            seen[k] = i


def validate_circular_binding(c: dict, errors: list[str]) -> None:
    """NZML-080 self-audit gap 1 fix: validate circular_bindings entries.

    Keeps ZATCA circulars separate from redactions (so G2 convergence stays
    clean) only if the circular entries themselves have valid shape — checked
    here."""
    where = f"circular_binding {c.get('circular_id', '<?>')}"
    _check_required(c, ["circular_id", "provision_id", "effective_from"], where, errors)
    # effective_from format sanity — reject empty string explicitly (N7).
    ef = c.get("effective_from")
    if ef is not None:
        if not ef:
            errors.append(f"{where}: effective_from is an empty string")
        else:
            try:
                date.fromisoformat(ef)
            except (ValueError, TypeError):
                errors.append(f"{where}: effective_from `{ef}` is not ISO-8601 date")
    # effective_to, when set, must be >= effective_from.
    et = c.get("effective_to")
    if et is not None and et != "":
        try:
            if ef and date.fromisoformat(et) < date.fromisoformat(ef):
                errors.append(f"{where}: effective_to `{et}` before effective_from `{ef}`")
        except (ValueError, TypeError):
            errors.append(f"{where}: effective_to `{et}` is not ISO-8601 date")
    elif et == "":
        errors.append(f"{where}: effective_to is an empty string (use null or omit)")
    # A circular that explains nothing (no summary EN AND no summary AR) is
    # useless for downstream consumers (UI + AI-cite).
    if not (c.get("summary_en") or "").strip() and not (c.get("summary_ar") or "").strip():
        errors.append(f"{where}: at least one of summary_en / summary_ar must be non-empty")


def validate_binding(b: dict, errors: list[str], warnings: list[str] | None = None) -> None:
    where = f"binding {b.get('binding_id', '<?>')}"
    _check_required(
        b,
        [
            "binding_id",
            "decision_id",
            "target_act",
            "target_status",
            "binding_confidence",
            "binding_method",
            "case_class",
        ],
        where,
        errors,
    )
    if b.get("target_status") not in TARGET_STATUSES:
        errors.append(f"{where}: target_status `{b.get('target_status')}` not in {sorted(TARGET_STATUSES)}")
    if b.get("binding_confidence") not in BINDING_CONFIDENCES:
        errors.append(
            f"{where}: binding_confidence `{b.get('binding_confidence')}` not in {sorted(BINDING_CONFIDENCES)}"
        )
    if b.get("binding_method") not in BINDING_METHODS:
        errors.append(
            f"{where}: binding_method `{b.get('binding_method')}` not in {sorted(BINDING_METHODS)}"
        )
    if b.get("case_class") not in CASE_CLASSES:
        errors.append(f"{where}: case_class `{b.get('case_class')}` not in {sorted(CASE_CLASSES)}")
    # Procedural decisions have no tax period and no redaction binding.
    if b.get("case_class") == "procedural":
        if b.get("disputed_period_start") is not None or b.get("disputed_period_end") is not None:
            errors.append(f"{where}: procedural decisions must have null disputed_period_start/end")
        if b.get("applicable_redaction_ids"):
            errors.append(f"{where}: procedural decisions must have empty applicable_redaction_ids")
    # Low-confidence bindings must fall back to act_only.
    if b.get("binding_confidence") == "low" and b.get("target_status") != "act_only":
        errors.append(
            f"{where}: low-confidence binding must have target_status == 'act_only' "
            "(abstention default per NZML-087p)"
        )
    # If target_status is resolved, target_provision_ids must be populated.
    if b.get("target_status") == "resolved" and not b.get("target_provision_ids"):
        errors.append(f"{where}: target_status == 'resolved' requires non-empty target_provision_ids")
    # NZML-080 self-audit gap 2 fix: pending_1b implies we point at a specific
    # IR-level instrument (Board Decision / Ministerial Decision). Without
    # target_instrument the binding is semantically act_only + med-confidence,
    # not pending_1b.
    if b.get("target_status") == "pending_1b" and not b.get("target_instrument"):
        errors.append(
            f"{where}: target_status == 'pending_1b' requires non-null target_instrument "
            "(the IR-level Board/Ministerial decision the case cites). If the instrument "
            "is unknown, use target_status == 'act_only' with binding_confidence: med."
        )
    # NZML-080 self-audit gap 3 fix: resolved + substantive + non-null period
    # requires at least one applicable_redaction_id. A substantive binding with
    # a known provision and a known period but no redaction attribution is
    # contradictory — either we don't have redactions yet (pending_1b) or
    # confidence is too low (act_only).
    if (
        b.get("target_status") == "resolved"
        and b.get("case_class") == "substantive"
        and b.get("disputed_period_start") is not None
        and not (b.get("applicable_redaction_ids") or [])
    ):
        errors.append(
            f"{where}: resolved + substantive + period_defined requires non-empty "
            "applicable_redaction_ids. Downgrade to 'pending_1b' (missing IR redactions) "
            "or 'act_only' (low-confidence) if no redaction attribution is available."
        )
    # NZML-080 round-6 N4a: act_only means no provision/redaction binding —
    # the schema's own description says so. High-confidence act_only with
    # populated lists is contradictory.
    if b.get("target_status") == "act_only":
        if b.get("target_provision_ids"):
            errors.append(f"{where}: target_status == 'act_only' requires empty target_provision_ids")
        if b.get("applicable_redaction_ids"):
            errors.append(f"{where}: target_status == 'act_only' requires empty applicable_redaction_ids")
    # NZML-080 round-6 N4b: pending_1b means the IR redactions don't exist
    # yet — can't attribute to redactions we haven't built.
    if b.get("target_status") == "pending_1b" and b.get("applicable_redaction_ids"):
        errors.append(
            f"{where}: target_status == 'pending_1b' requires empty applicable_redaction_ids "
            "(IR redactions are not yet built in Phase 1b)"
        )
    # NZML-080 round-6 N4c: applicable_redaction_ids must bind only to
    # provisions listed in target_provision_ids. `redaction_id` composes as
    # `<provision_id>@<date>` (see README + validate_redaction); split on `@`
    # and verify prefix ∈ target_provision_ids. This is a direct automated-
    # misbinding guard, same risk-class as round-5 §Q6.2.
    tgt_provs = set(b.get("target_provision_ids") or [])
    for rid in b.get("applicable_redaction_ids") or []:
        if "@" not in rid:
            errors.append(
                f"{where}: applicable_redaction_id `{rid}` is not in composed form `<provision_id>@<date>`"
            )
            continue
        rid_prov = rid.split("@", 1)[0]
        if tgt_provs and rid_prov not in tgt_provs:
            errors.append(
                f"{where}: applicable_redaction_id `{rid}` binds provision `{rid_prov}` "
                f"not in target_provision_ids {sorted(tgt_provs)}"
            )
    # NZML-080 round-6 N4d: target_provision_ids prefix (before ':') must match
    # target_act. E.g. target_act == 'sa-vat-law' + provision `sa-cit-law:...`
    # is a misbinding.
    tgt_act = b.get("target_act") or ""
    for pid in b.get("target_provision_ids") or []:
        if ":" not in pid:
            continue
        prefix = pid.split(":", 1)[0]
        if tgt_act and prefix != tgt_act:
            errors.append(
                f"{where}: target_provision_id `{pid}` prefix does not match target_act `{tgt_act}`"
            )
    # NZML-087a: the decision ID, not the body text, determines the tax.
    # Compare groups so that VAT decisions may bind to the Law or the IR.
    expected_act = _expected_act_for_decision(b.get("decision_id"))
    if expected_act is None:
        if warnings is not None:
            warnings.append(
                f"{where}: decision_id `{b.get('decision_id')}` has an unknown or ambiguous "
                "prefix; target_act not checked (data/pit/act_prefix_map.json)"
            )
    elif _act_group(tgt_act) != _act_group(expected_act):
        errors.append(
            f"{where}: target_act `{tgt_act}` conflicts with `{expected_act}` expected for "
            f"decision_id `{b.get('decision_id')}` (data/pit/act_prefix_map.json)"
        )
    # NZML-080 round-6 N4e: disputed_period_end >= disputed_period_start.
    dps = b.get("disputed_period_start")
    dpe = b.get("disputed_period_end")
    if dps and dpe:
        try:
            if date.fromisoformat(dpe) < date.fromisoformat(dps):
                errors.append(
                    f"{where}: disputed_period_end `{dpe}` is before disputed_period_start `{dps}`"
                )
        except (ValueError, TypeError):
            errors.append(f"{where}: unparseable disputed_period dates (`{dps}` / `{dpe}`)")


def validate_bundle(data: dict) -> tuple[list[str], list[str]]:
    """Validate a merged view of all PIT entities. data keys expected:
    instruments, provisions, amendment_events, redactions, act_successions,
    circular_bindings, decision_provision_bindings. Missing keys are tolerated
    (not every validation run needs the full bundle).

    Returns (errors, warnings).
    """
    errors: list[str] = []
    warnings: list[str] = []

    instruments = data.get("instruments") or []
    for ins in instruments:
        validate_instrument(ins, errors)
    _check_unique(instruments, "instrument_id", "instruments", errors)

    events = data.get("amendment_events") or []
    for ev in events:
        validate_amendment_event(ev, errors)
    _check_unique(events, "event_id", "amendment_events", errors)

    provisions = data.get("provisions") or []
    for p in provisions:
        validate_provision(p, errors)
    _check_unique(provisions, "provision_id", "provisions", errors)

    redactions = data.get("redactions") or []
    for r in redactions:
        validate_redaction(r, errors)
    _check_unique(redactions, "redaction_id", "redactions", errors)
    validate_monotonic_redactions(redactions, errors)

    successions = data.get("act_successions") or []
    for s in successions:
        validate_act_succession(s, errors)

    circulars = data.get("circular_bindings") or []
    for c in circulars:
        validate_circular_binding(c, errors)
    _check_unique(circulars, "circular_id", "circular_bindings", errors)

    bindings = data.get("decision_provision_bindings") or []
    for b in bindings:
        validate_binding(b, errors, warnings)
    _check_unique(bindings, "binding_id", "decision_provision_bindings", errors)

    # ========================================================================
    # NZML-080 round-6 H1 fix: cross-entity foreign-key + overlap checks.
    # ========================================================================
    all_prov_ids = {p.get("provision_id") for p in provisions if p.get("provision_id")}
    all_instrument_ids = {ins.get("instrument_id") for ins in instruments if ins.get("instrument_id")}
    all_event_ids = {ev.get("event_id") for ev in events if ev.get("event_id")}
    verified_event_ids = {ev.get("event_id") for ev in events if ev.get("verified") and ev.get("event_id")}
    all_redaction_ids = {r.get("redaction_id") for r in redactions if r.get("redaction_id")}
    redaction_by_id = {r.get("redaction_id"): r for r in redactions if r.get("redaction_id")}

    # --- Act registry validation (C2) ---
    def _check_act(aid: str | None, ref: str) -> None:
        if not aid:
            return
        if ACTS_REGISTRY and _resolve_act_id(aid) is None:
            errors.append(
                f"{ref}: act_id `{aid}` not in canonical registry (data/pit/acts.json). "
                "Add it there or use a canonical / legacy form that resolves."
            )

    for ins in instruments:
        for eff in ins.get("effects") or []:
            _check_act(eff.get("act_id"), f"instrument {ins.get('instrument_id')}.effects[].act_id")
            for epid in eff.get("provision_ids") or []:
                if all_prov_ids and epid not in all_prov_ids:
                    warnings.append(
                        f"instrument {ins.get('instrument_id')}.effects[].provision_ids: "
                        f"`{epid}` not in provisions registry"
                    )
    for p in provisions:
        _check_act(p.get("act_id"), f"provision {p.get('provision_id')}.act_id")
    for s in successions:
        _check_act(s.get("predecessor_act_id"), f"act_succession.predecessor_act_id")
        _check_act(s.get("successor_act_id"), f"act_succession.successor_act_id")
    for b in bindings:
        _check_act(b.get("target_act"), f"binding {b.get('binding_id')}.target_act")

    # --- FK: amendment_events.instrument_id → instruments ---
    for ev in events:
        iid = ev.get("instrument_id")
        if iid and all_instrument_ids and iid not in all_instrument_ids:
            errors.append(
                f"amendment_event {ev.get('event_id')}: instrument_id `{iid}` "
                "not in instruments registry (dangling FK)"
            )
        epid = ev.get("provision_id")
        if epid and all_prov_ids and epid not in all_prov_ids:
            warnings.append(
                f"amendment_event {ev.get('event_id')}: provision_id `{epid}` "
                "not in provisions registry"
            )

    # --- FK: redactions.source_amendment_event_ids → events + verified=true ---
    for r in redactions:
        src_evs = r.get("source_amendment_event_ids") or []
        for eid in src_evs:
            if all_event_ids and eid not in all_event_ids:
                errors.append(
                    f"redaction {r.get('redaction_id')}: source_amendment_event_id "
                    f"`{eid}` not in amendment_events (dangling FK)"
                )
            # For a verified+signed redaction, every source event must itself
            # be verified (Haiku-proposed events do not promote into canonical).
            if r.get("sha256_signed") and eid in all_event_ids and eid not in verified_event_ids:
                errors.append(
                    f"redaction {r.get('redaction_id')}: signed but cites unverified "
                    f"amendment_event `{eid}`. Promote the event to verified=true before "
                    "signing the redaction."
                )
        # Provision-level consistency: provision in redactions registry.
        pid = r.get("provision_id")
        if pid and all_prov_ids and pid not in all_prov_ids:
            warnings.append(
                f"redaction {r.get('redaction_id')}: provision_id `{pid}` not in provisions registry"
            )

    # --- FK: circular_bindings.provision_id → provisions ---
    for c in circulars:
        cpid = c.get("provision_id")
        if cpid and all_prov_ids and cpid not in all_prov_ids:
            warnings.append(
                f"circular_binding {c.get('circular_id')}: provision_id `{cpid}` not in provisions registry"
            )

    # --- FK + interval overlap: binding.applicable_redaction_ids → redactions ---
    # This is the moat-trust check: a binding on 2019 period must bind to
    # redactions whose [effective_from, effective_to] overlaps 2019.
    for b in bindings:
        dps = b.get("disputed_period_start")
        dpe = b.get("disputed_period_end")
        try:
            disp_from = date.fromisoformat(dps) if dps else None
            disp_to = date.fromisoformat(dpe) if dpe else None
        except (ValueError, TypeError):
            disp_from = disp_to = None
        for rid in b.get("applicable_redaction_ids") or []:
            if all_redaction_ids and rid not in all_redaction_ids:
                errors.append(
                    f"binding {b.get('binding_id')}: applicable_redaction_id `{rid}` "
                    "not in redactions registry (dangling FK)"
                )
                continue
            # Interval-overlap check when both the binding period and the
            # redaction interval are known.
            r = redaction_by_id.get(rid)
            if not r or not (disp_from and disp_to):
                continue
            try:
                r_from = date.fromisoformat(r.get("effective_from_gregorian") or "")
            except (ValueError, TypeError):
                continue
            r_to_raw = r.get("effective_to_gregorian")
            r_to = None
            if r_to_raw:
                try:
                    r_to = date.fromisoformat(r_to_raw)
                except (ValueError, TypeError):
                    continue
            # Overlap if r_from <= disp_to AND (r_to is None or r_to >= disp_from)
            if r_from > disp_to or (r_to is not None and r_to < disp_from):
                errors.append(
                    f"binding {b.get('binding_id')}: redaction `{rid}` "
                    f"[{r_from}..{r_to or 'current'}] does NOT overlap "
                    f"disputed_period [{disp_from}..{disp_to}] — probable mis-binding"
                )

    # --- Uniqueness on act_successions ---
    _check_unique(
        [{"key": f"{s.get('predecessor_act_id')}→{s.get('successor_act_id')}"} for s in successions],
        "key",
        "act_successions",
        errors,
    )

    return errors, warnings


def load_fixtures() -> dict[str, Any]:
    """Convenience loader for fixtures/ — flattens to a single dict."""
    out: dict[str, Any] = {}
    fx_dir = PIT_DIR / "fixtures"
    if not fx_dir.exists():
        return out
    for p in sorted(fx_dir.glob("*.example.json")):
        with p.open() as f:
            data = json.load(f)
        for k, v in data.items():
            # NZML-080 round-6 N11 fix: skip documentation keys ("_comment"
            # etc.) that fixture authors use to annotate pedagogy.
            if k.startswith("_"):
                continue
            out.setdefault(k, []).extend(v if isinstance(v, list) else [v])
    return out


def main() -> int:
    data = load_fixtures()
    if not data:
        print(f"[pit_schema] no fixtures in {PIT_DIR / 'fixtures'} — nothing to validate")
    errors, warnings = validate_bundle(data)
    # The real registry reuses fixture IDs, so validate it as its own bundle.
    registry = json.loads((PIT_DIR / "instruments.json").read_text())
    reg_errors, reg_warnings = validate_bundle({"instruments": registry["instruments"]})
    errors += [f"instruments.json: {e}" for e in reg_errors]
    warnings += [f"instruments.json: {w}" for w in reg_warnings]
    for w in warnings:
        print(f"[warn]  {w}")
    for e in errors:
        print(f"[FAIL]  {e}")
    if errors:
        print(f"\npit_schema: {len(errors)} error(s), {len(warnings)} warning(s). FAIL.")
        return 1
    print(f"\npit_schema: {len(warnings)} warning(s). GATE CLEAR.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
