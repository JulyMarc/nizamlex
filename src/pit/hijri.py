"""Hijri → Gregorian lookup (NZML-083a).

CRITICAL: do NOT use a linear Hijri-Gregorian converter. The Umm Al-Qura
calendar is determined by new-moon observation and drifts ±2 days from
any linear algorithm. That drift propagates into `redaction_id`
(`<provision>@<gregorian>`) and therefore into `sha256_signed`, so a
live signing session using a linear converter would produce signatures
that a verifier (using a different converter, or the official UQN table)
could not reproduce.

Source of truth: `data/calendar/uqn_hijri_gregorian.json`. Every row
cites its official publication. If a lookup misses, we return None and
the caller must either (a) have the owner add a row with provenance,
or (b) refuse to proceed. There is no auto-fallback by design.
"""
from __future__ import annotations

import json
from pathlib import Path

_CALENDAR_PATH = Path(__file__).resolve().parents[2] / "data" / "calendar" / "uqn_hijri_gregorian.json"

_LOOKUP: dict[str, str] = {}
_PROVENANCE: dict[str, dict] = {}
_LOADED = False


def _ensure_loaded() -> None:
    global _LOADED
    if _LOADED:
        return
    try:
        with _CALENDAR_PATH.open() as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(
            f"Hijri calendar table unreadable at {_CALENDAR_PATH}: {exc}. "
            "This is a hard precondition for NZML-083 (ship the file first)."
        ) from exc
    for row in data.get("mappings") or []:
        h = row.get("hijri")
        g = row.get("gregorian")
        if isinstance(h, str) and isinstance(g, str):
            _LOOKUP[h] = g
            if row.get("provenance"):
                _PROVENANCE[h] = row["provenance"]
    _LOADED = True


def lookup(hijri_date: str) -> str | None:
    """Return Gregorian ISO date for a Hijri date (`YYYY/MM/DD`), or None."""
    _ensure_loaded()
    return _LOOKUP.get(hijri_date)


def provenance(hijri_date: str) -> dict | None:
    """Return the provenance entry for a Hijri date, or None."""
    _ensure_loaded()
    return _PROVENANCE.get(hijri_date)


def known_dates() -> list[str]:
    """All Hijri dates covered by the table (sorted). For validator reports."""
    _ensure_loaded()
    return sorted(_LOOKUP.keys())


def reset_cache() -> None:
    """Testing hook — drop the in-memory cache so a modified table can be
    re-read without a Python restart."""
    global _LOADED
    _LOOKUP.clear()
    _PROVENANCE.clear()
    _LOADED = False
