"""Shared primitives for nizamlex render pipeline (NZML-079 refactor step 1).

Extracted from build.py to enable PIT viewer module addition without
further monolith growth. Contains ONLY low-risk primitives:
  - path + brand constants
  - the acts registry loader + boe_viewer_url helper
  - CHAPTERS_EN dict (VAT M/113 chapter labels)
  - decree normalization + esc + bidi_safe + t (language dispatch)

Does NOT include CSS/JS assets, chrome (head/masthead/footer),
rendering functions, or main() orchestration — those stay in build.py
until subsequent refactor steps move them to their own modules
(decisions.py, phase1_vat.py, phase2a.py, boe_consolidated.py,
pit_viewer.py).
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENRICHED = ROOT / "data" / "extracted" / "vat-law-m113.enriched.json"
DECISIONS = ROOT / "data" / "extracted" / "vat-related-decisions.json"
SOURCES_REGISTRY_PATH = ROOT / "data" / "sources.json"
SITE = ROOT / "site"

BRAND = "NizamLex"
TAG = "Independent Saudi law reference"
BASE_URL = "https://nizamlex.com"

VAT_LAW_ACT_ID = "sa-vat-law-m113"
FRESHNESS_WARN_DAYS = 90  # NZML-040: warn if source_snapshot_date older than this

# NZML-065 b.3: load the acts registry once at build time so every JSON-LD
# block can bind `isBasedOn` to the pinned BOE viewer URL without
# rediscovering the mapping. Missing act_ids (not yet in registry) emit
# the block without `isBasedOn` rather than crashing — build warns.
_REGISTRY_PATH = ROOT / "data" / "acts_registry.yaml"
_ACTS_REGISTRY: dict[str, dict] = {}
try:
    import yaml as _yaml

    _reg_data = _yaml.safe_load(_REGISTRY_PATH.read_text())
    _ACTS_REGISTRY = (_reg_data or {}).get("in_force", {}) or {}
except Exception as _reg_exc:  # pragma: no cover - build-time guard
    print(f"[build warn] could not load acts registry: {_reg_exc}")


def boe_viewer_url(act_id: str) -> str:
    """Return the pinned BOE viewer URL for `act_id`, or empty string.

    Used as the `isBasedOn` value in schema.org/Legislation JSON-LD —
    BOE serves the consolidated post-amendment text that matches our
    extracted body SHA-256, so it is the honest provenance pointer.
    When the registry entry has no `boe_viewer_guid` yet (e.g. PDPL
    served via SDAIA OTD, or Phase 2A ZATCA-only acts) the function
    returns "" and the caller drops `isBasedOn` from the block."""
    meta = _ACTS_REGISTRY.get(act_id) or {}
    guid = (meta.get("boe_viewer_guid") or "").strip()
    if not guid:
        return ""
    return f"https://laws.boe.gov.sa/BoeLaws/Laws/LawDetails/{guid}/1"

# Loaded per-act source metadata (snapshot_date, pdf_sha256, amendments).
# Shape: {"acts": {"<id>": {snapshot_date, pdf_sha256, pdf_source_url, amendments: [...]}}}
SOURCES_REGISTRY: dict = {"acts": {}}
if SOURCES_REGISTRY_PATH.exists():
    SOURCES_REGISTRY = json.loads(SOURCES_REGISTRY_PATH.read_text(encoding="utf-8"))

CHAPTERS_EN: dict[str, tuple[str, str]] = {
    "الأول": ("I", "Preliminary provisions"),
    "الثاني": ("II", "Tax registration"),
    "الثالث": ("III", "Supplies of goods and services"),
    "الرابع": ("IV", "Place of supply"),
    "الخامس": ("V", "Taxable value"),
    "السادس": ("VI", "Importation"),
    "السابع": ("VII", "Tax calculation"),
    "الثامن": ("VIII", "Tax deduction"),
    "التاسع": ("IX", "Tax invoices"),
    "العاشر": ("X", "Tax return"),
    "الحادي عشر": ("XI", "Tax payment"),
    "الثاني عشر": ("XII", "Tax refund"),
    "الثالث عشر": ("XIII", "Confidentiality and exchange of information"),
    "الرابع عشر": ("XIV", "Record keeping and joint liability"),
    "الخامس عشر": ("XV", "Inspection and seizure"),
    "السادس عشر": ("XVI", "Tax evasion and penalties"),
    "السابع عشر": ("XVII", "Imposition of penalties and review of violations"),
    "الثامن عشر": ("XVIII", "Final provisions"),
}


def normalize_decree(d: str | None, lang: str = "en") -> str:
    """Normalize a Royal Decree number for display.

    boe amendment popups quote decrees as "م/134" (RTL in Arabic context). In
    English copy the same tokens get bidi-flipped to "134/م" which reads as
    garbage. Canonicalize to "M/134" in EN and leave the Arabic form intact
    for AR pages.
    """
    if not d:
        return ""
    s = d.strip()
    if lang == "en":
        import re as _re
        m = _re.match(r"^\s*م\s*/\s*(\d+)\s*$", s)
        if m:
            return f"M/{m.group(1)}"
        m = _re.match(r"^\s*(\d+)\s*/\s*م\s*$", s)
        if m:
            return f"M/{m.group(1)}"
    return s


def esc(s: str | None) -> str:
    return html.escape(s or "", quote=True)


def bidi_safe(s: str) -> str:
    return re.sub(r"[‪-‮⁦-⁩‎‏؜]", "", s or "")


def t(lang: str, en: str, ar: str) -> str:
    return ar if lang == "ar" else en
