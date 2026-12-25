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

BOE_VIEWER_PREFIX = "https://laws.boe.gov.sa"
# Local archive of amendment PDFs + extracted pages fetched from boe-viewer
# PDF-links; populated by scripts/boe_amendments_scrape.py (NZML-050 Option B).
DECREES_RAW = ROOT / "data" / "raw" / "boe" / "amendments"


GROUPS = {
    "vat":             {"en": "Value Added Tax", "ar": "ضريبة القيمة المضافة"},
    "rett":            {"en": "Real Estate Transaction Tax", "ar": "ضريبة التصرفات العقارية"},
    "disputes":        {"en": "Tax Disputes", "ar": "المنازعات الضريبية"},
    "labor":           {"en": "Labor & Employment", "ar": "العمل"},
    "income-tax":      {"en": "Income Tax & Transfer Pricing", "ar": "ضريبة الدخل وتسعير المعاملات"},
    "excise":          {"en": "Excise Tax", "ar": "الضريبة الانتقائية"},
    "zakat":           {"en": "Zakat", "ar": "الزكاة"},
    "data-protection":  {"en": "Data Protection (PDPL)", "ar": "حماية البيانات الشخصية"},
    "arbitration":      {"en": "Arbitration", "ar": "التحكيم"},
    "bankruptcy":       {"en": "Bankruptcy", "ar": "الإفلاس"},
    "commercial-court": {"en": "Commercial Courts", "ar": "المحاكم التجارية"},
}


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


STYLE_CSS = """
/* NizamLex — dark-first, bilingual EN/AR legal reference.
   Design target: EUR-Lex / Cornell LII density, one accent, zero decorative panels. */
:root {
  --bg: #0f1419;
  --surface: #171b22;
  --surface-2: #1b202a;
  --line: #2a303b;
  --text: #e6e8eb;
  --muted: #9aa0ab;
  --accent: #6aa9ff;
  --warn: #f4b840;
  --font-en: Georgia, "Times New Roman", serif;
  --font-ui: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  --font-ar: "SST Arabic", "Segoe UI", "Tahoma", "Geeza Pro", sans-serif;
  --measure: 72ch;
}
[data-theme="light"] {
  --bg: #fdfcfa;
  --surface: #f5f3ee;
  --surface-2: #ecebe4;
  --line: #d5d1c7;
  --text: #1a1a1a;
  --muted: #6b6b6b;
  --accent: #1e5fbf;
  --warn: #a86a00;
}
* { box-sizing: border-box; }
html { color-scheme: dark light; scroll-behavior: smooth; scroll-padding-top: 72px; }
body {
  margin: 0; background: var(--bg); color: var(--text);
  font-family: var(--font-ui); line-height: 1.55; font-size: 16px;
}
html[lang="ar"] body { font-family: var(--font-ar); }
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }

.masthead { background: var(--surface); border-bottom: 1px solid var(--line); position: sticky; top: 0; z-index: 10; }
.masthead .in { max-width: 1240px; margin: 0 auto; padding: 12px 22px; display: flex; align-items: center; gap: 18px; }
.brand { font-weight: 700; font-size: 17px; color: var(--text); letter-spacing: -0.01em; }
.brand .dot { color: var(--accent); }
.nav { display: flex; gap: 16px; }
.nav a { color: var(--muted); font-size: 14px; }
.nav a:hover { color: var(--text); }
.spacer { flex: 1; }
.lang-switch { color: var(--muted); font-size: 14px; }
.lang-switch:hover { color: var(--text); }
.theme-btn {
  background: none; border: 1px solid var(--line); color: var(--muted);
  border-radius: 3px; padding: 3px 9px; cursor: pointer; font-size: 13px;
}
.theme-btn:hover { color: var(--text); border-color: var(--accent); }

.container { max-width: 1240px; margin: 0 auto; padding: 24px 22px; }
.disclaimer {
  font-size: 13px; color: var(--muted); border-left: 2px solid var(--line);
  padding: 2px 14px; margin: 0 0 18px;
}
.disclaimer b { color: var(--text); }
.disclaimer a { color: var(--muted); text-decoration: underline; }
.translation-badge {
  font-size: 12px; color: var(--muted);
  padding: 4px 0; margin: -10px 0 18px;
  letter-spacing: 0.01em;
}
.translation-badge::before { content: "●"; color: var(--warn); margin-right: 6px; }

.crumb { font-size: 13px; color: var(--muted); margin: 0 0 16px; }
.crumb a { color: var(--muted); }
.crumb a:hover { color: var(--accent); }
.crumb .sep { padding: 0 6px; color: var(--line); }

/* -------- Permalink article page -------- */
.article-page {
  max-width: var(--measure);
  margin: 0 auto;
}
.article-page .meta-line {
  font-size: 13px; color: var(--muted); margin: 0 0 24px;
  display: flex; flex-wrap: wrap; gap: 14px;
}
.article-page .meta-line .dot { color: var(--line); }

/* NZML-043 boe-ingested acts: status pills + amendment timeline */
.status-pill {
  display: inline-block; font-size: 11px; padding: 2px 8px;
  border-radius: 10px; margin: 0 6px; font-weight: 600;
  letter-spacing: 0.02em; text-transform: uppercase; vertical-align: middle;
}
.status-pill.amended { background: color-mix(in srgb, var(--accent) 20%, transparent); color: var(--accent); border: 1px solid var(--accent); }
.status-pill.revoked { background: color-mix(in srgb, #c00 20%, transparent); color: #c66; border: 1px solid #c66; }
.law-nav .nav-pill { color: var(--accent); font-weight: 700; margin: 0 4px; }
.law-nav .nav-pill.revoked { color: #c66; }
.am-timeline { margin: 14px 0 10px; border-left: 2px solid var(--accent); padding-left: 10px; background: color-mix(in srgb, var(--accent) 5%, transparent); border-radius: 0 4px 4px 0; }
[dir="rtl"] .am-timeline { border-left: none; border-right: 2px solid var(--accent); padding-left: 0; padding-right: 10px; border-radius: 4px 0 0 4px; }
.am-timeline > summary { cursor: pointer; font-size: 13px; color: var(--muted); padding: 6px 0; font-weight: 600; letter-spacing: 0.04em; text-transform: uppercase; }
.am-timeline > ul { list-style: none; padding: 0 0 6px 0; margin: 6px 0 0 0; }
.am-row { padding: 10px 0; border-top: 1px solid var(--line); }
.am-row:first-child { border-top: none; }
.am-meta { font-size: 12px; color: var(--muted); margin: 0 0 6px; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.am-meta .dot { color: var(--line); }
.am-decree { font-weight: 600; color: var(--accent); }
.am-pdf { text-decoration: none; }
.am-pdf:hover { text-decoration: underline; }
.am-text { font-family: var(--font-ar); font-size: 14px; line-height: 1.85; white-space: pre-wrap; margin: 0; padding: 4px 8px; }
.am-gregorian { color: var(--muted); font-size: 11px; }
/* NZML-050 point-in-time history */
.pit-history { margin: 24px 0 10px; padding: 16px 18px 14px; border: 1px solid var(--line); border-radius: 6px; background: color-mix(in srgb, var(--accent) 3%, transparent); }
.pit-history h3 { font-size: 13px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); margin: 0 0 12px; }
.pit-timeline { list-style: none; padding: 0; margin: 0 0 10px; position: relative; }
.pit-timeline:before { content: ""; position: absolute; left: 7px; top: 8px; bottom: 8px; width: 2px; background: var(--line); }
[dir="rtl"] .pit-timeline:before { left: auto; right: 7px; }
.tl-row { display: flex; gap: 10px; margin: 0 0 8px; position: relative; }
.tl-marker { align-self: flex-start; color: var(--accent); font-size: 14px; line-height: 1; z-index: 1; padding: 0 2px; background: var(--bg); min-width: 14px; text-align: center; }
.tl-current .tl-marker { color: var(--accent); font-size: 16px; }
.tl-body { flex: 1; font-size: 14px; }
.tl-head { font-weight: 500; }
.tl-date { display: block; color: var(--muted); font-size: 12px; margin-top: 2px; }
.pit-note { font-size: 12px; color: var(--muted); font-style: italic; margin: 10px 0 0; line-height: 1.5; }
/* NZML-090 date picker and earlier versions */
[hidden] { display: none !important; }
.asof { margin: 0 0 20px; padding: 14px 16px; border: 1px solid var(--line); border-radius: 4px; background: var(--surface); }
.asof-row { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.asof-row label { font-weight: 600; }
.asof-row input { font: inherit; font-size: 16px; color: var(--text); background: var(--bg); border: 1px solid var(--line); border-radius: 3px; padding: 5px 8px; color-scheme: dark; }
[data-theme="light"] .asof-row input { color-scheme: light; }
.asof-row .asof-reset { padding: 7px 12px; }
.asof-status { margin: 10px 0 0; }
.asof-status:empty { display: none; }
.asof-note { margin: 10px 0 0; font-size: 13px; color: var(--muted); }
.asof-row[hidden] ~ .asof-note { margin-top: 0; }
.earlier { margin: 14px 0 0; }
.earlier > summary { cursor: pointer; font-size: 14px; color: var(--muted); padding: 4px 0; }
.earlier > summary:hover { color: var(--text); }
.earlier p, .pit-history p { font-size: 14px; margin: 8px 0; }
.earlier.in-force { border-inline-start: 3px solid var(--warn); padding-inline-start: 14px; }
.earlier.in-force > summary { color: var(--text); font-weight: 600; }
.pit-history h4 { font-size: 15px; font-weight: 600; margin: 20px 0 6px; }
.pit-history .body-ar, .earlier .body-ar { font-family: var(--font-ar) !important; }
.vdiff ins { text-decoration: underline; text-underline-offset: 5px; background: color-mix(in srgb, var(--accent) 18%, transparent); }
.vdiff del { color: var(--muted); }
.act-list { list-style: none; padding: 0; margin: 20px 0 0; display: grid; gap: 12px; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); }
.act-list > li { margin: 0; padding: 14px 16px; border: 1px solid var(--line); border-radius: 6px; transition: border-color 0.15s; }
.act-list > li:hover { border-color: var(--accent); }
.act-list > li.disabled { opacity: 0.55; }
.act-list a { text-decoration: none; display: block; }
.act-list a:hover { text-decoration: none; }
.act-list .name { display: block; font-size: 15px; font-weight: 600; margin: 0 0 4px; color: var(--text); }
.act-list .name a { color: inherit; }
.act-list .count { display: block; font-size: 13px; color: var(--muted); line-height: 1.4; }
.act-list strong { display: block; font-size: 16px; font-weight: 600; }
.act-list .tile-meta { display: block; font-size: 12px; color: var(--muted); margin-top: 4px; }

.history-jump { display: inline-block; font-size: 12px; padding: 3px 10px; margin: 0 8px; vertical-align: middle; border-radius: 10px; background: color-mix(in srgb, var(--accent) 15%, transparent); color: var(--accent); text-decoration: none; }
.history-jump:hover { background: var(--accent); color: var(--bg); }

/* Homepage thematic sections */
.home-section { margin: 40px 0 0; }
.home-section h2 { font-size: 20px; font-weight: 600; margin: 0 0 6px; border-bottom: 2px solid var(--line); padding-bottom: 8px; }
.home-section .home-blurb { font-size: 14px; color: var(--muted); margin: 0 0 14px; }
.home-section:first-of-type { margin-top: 32px; }

/* NZML-050 Option B — Royal Decree gazette gallery pages */
.decree-meta { font-size: 13px; color: var(--muted); margin: 0 0 10px; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.decree-source { font-size: 12px; color: var(--muted); margin: 10px 0 16px; }
.decree-refs { margin: 18px 0 24px; padding: 14px 16px; border: 1px solid var(--line); border-radius: 6px; background: color-mix(in srgb, var(--accent) 3%, transparent); }
.decree-refs h3 { font-size: 13px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); margin: 0 0 10px; }
.decree-refs ul { list-style: none; padding: 0; margin: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 6px; }
.decree-refs li { padding: 4px 8px; }
.decree-refs a { text-decoration: none; }
.decree-refs a:hover { text-decoration: underline; }
.decree-gallery { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; margin: 20px 0 0; }
.decree-page { margin: 0; border: 1px solid var(--line); border-radius: 6px; overflow: hidden; background: #fafafa; }
.decree-page img { display: block; width: 100%; height: auto; }
.decree-page figcaption { padding: 6px 10px; font-size: 12px; color: var(--muted); text-align: center; background: var(--bg); border-top: 1px solid var(--line); }
.decree-disclaimer { font-size: 11px; color: var(--muted); font-style: italic; margin: 4px 0 20px; }
.decree-gallery-wrap { margin: 24px 0 0; padding: 0; border-top: 1px solid var(--line); }
.decree-gallery-wrap > summary { padding: 12px 0 10px; cursor: pointer; font-size: 13px; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); font-weight: 600; list-style: none; display: flex; align-items: center; gap: 8px; }
.decree-gallery-wrap > summary::before { content: "▸"; color: var(--accent); font-size: 14px; font-weight: 400; display: inline-block; transition: transform 0.15s; }
.decree-gallery-wrap[open] > summary::before { transform: rotate(90deg); }
.decree-gallery-wrap > summary::-webkit-details-marker { display: none; }
.decree-gallery-wrap[open] > summary { padding-bottom: 14px; }

/* NZML-040 source/version banner */
.source-banner {
  border: 1px solid var(--line);
  border-left: 3px solid var(--accent);
  padding: 12px 14px;
  margin: 10px 0 20px;
  border-radius: 4px;
  font-size: 14px;
}
.source-banner-head { margin: 0 0 6px; }
.source-banner-sub {
  margin: 0 0 10px; font-size: 13px; color: var(--muted);
  display: flex; flex-wrap: wrap; gap: 10px;
}
.source-banner-sub .dot { color: var(--line); }
.source-banner code { font-size: 11px; }
.source-banner .btn-source {
  display: inline-block; font-size: 13px; padding: 5px 11px;
  border: 1px solid var(--accent); border-radius: 3px;
  text-decoration: none; color: var(--accent);
}
.source-banner .btn-source:hover { background: var(--accent); color: var(--bg); }
[dir="rtl"] .source-banner { border-left: 1px solid var(--line); border-right: 3px solid var(--accent); }
.article-page .title-sup {
  font-size: 13px; color: var(--muted); margin: 0 0 4px;
  text-transform: uppercase; letter-spacing: 0.04em;
}
.article-page h1 { font-size: 26px; line-height: 1.25; margin: 0 0 6px; font-weight: 600; }
.article-page .chapter-line { font-size: 14px; color: var(--muted); margin: 0 0 24px; }
.article-page .body {
  font-family: var(--font-en); font-size: 17px; line-height: 1.7;
  white-space: pre-wrap;
}
html[lang="ar"] .article-page .body, .body-ar {
  font-family: var(--font-ar); font-size: 18px; line-height: 1.85;
  text-align: right; white-space: pre-wrap;
}
.ar-excerpt {
  margin-top: 32px; border-top: 1px solid var(--line); padding-top: 20px;
}
.ar-excerpt summary { cursor: pointer; font-size: 14px; color: var(--muted); user-select: none; padding: 4px 0; }
.ar-excerpt summary:hover { color: var(--text); }
.ar-excerpt[open] summary { margin-bottom: 14px; }
.ar-excerpt .body-ar { margin: 0; }
.ar-excerpt .source-note { font-size: 12px; color: var(--muted); margin-top: 14px; }

.prev-next {
  display: flex; justify-content: space-between; gap: 20px;
  margin: 40px 0 0; padding-top: 18px; border-top: 1px solid var(--line);
  font-size: 14px;
}
.prev-next a { color: var(--text); }
.prev-next a:hover { color: var(--accent); text-decoration: none; }
.prev-next .pn-label { font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; display: block; }
.prev-next .pn-next { text-align: right; margin-left: auto; }
html[lang="ar"] .prev-next .pn-next { text-align: left; margin-left: 0; margin-right: auto; }

.cite-block {
  margin: 32px 0 0; padding: 14px 0 0; border-top: 1px solid var(--line);
  font-size: 13px; color: var(--muted);
}
.cite-block h3 { font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; margin: 0 0 6px; color: var(--muted); }
.cite-block .cite-text { color: var(--text); font-size: 14px; line-height: 1.5; }

.related-decisions-inline, .related-articles-inline {
  margin: 16px 0 0; padding: 0; border-top: 1px solid var(--line);
}
.related-decisions-inline > summary, .related-articles-inline > summary {
  padding: 10px 0 10px 4px; cursor: pointer; font-size: 13px; text-transform: uppercase;
  letter-spacing: 0.04em; color: var(--muted); font-weight: 600; list-style: none;
  display: flex; align-items: center; gap: 8px;
}
.related-decisions-inline > summary::before, .related-articles-inline > summary::before {
  content: "▸"; color: var(--accent); font-size: 14px; font-weight: 400;
  display: inline-block; transition: transform 0.15s;
}
.related-decisions-inline[open] > summary::before, .related-articles-inline[open] > summary::before {
  transform: rotate(90deg);
}
.related-decisions-inline > summary::-webkit-details-marker, .related-articles-inline > summary::-webkit-details-marker { display: none; }
.related-decisions-inline[open] > summary, .related-articles-inline[open] > summary { padding-bottom: 6px; }
.rel-count { color: var(--muted); font-weight: 400; margin-left: 4px; }
[dir="rtl"] .rel-count { margin-left: 0; margin-right: 4px; }
.related-decisions-inline ul, .related-articles-inline ul { list-style: none; margin: 0 0 10px; padding: 0 0 0 6px; font-size: 14px; border-left: 2px solid var(--line); }
[dir="rtl"] .related-decisions-inline ul, [dir="rtl"] .related-articles-inline ul { padding: 0 6px 0 0; border-left: none; border-right: 2px solid var(--line); }
.related-decisions-inline li { padding: 4px 8px; display: flex; justify-content: space-between; gap: 12px; }
.related-decisions-inline li .date { color: var(--muted); font-size: 13px; }
.related-decisions-inline li .para, .related-articles-inline li .para { color: var(--muted); font-size: 12px; margin-left: 6px; }
.related-articles-inline li { padding: 4px 8px; }

/* NZML-037 verified decisions */
.tag-row { margin: 0 0 24px; display: flex; flex-wrap: wrap; gap: 6px; }
.tag-row .tag { display: inline-block; font-size: 12px; padding: 2px 10px; border: 1px solid var(--line); border-radius: 12px; color: var(--muted); }
.en-summary, .principle, .ar-verbatim, .en-full { margin: 28px 0 0; padding-top: 18px; border-top: 1px solid var(--line); }
.en-summary h2, .principle h2, .ar-verbatim h2, .en-full h2 { font-size: 15px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); margin: 0 0 12px; }
.en-full .body-en { font-family: var(--font-en); font-size: 16px; line-height: 1.75; white-space: pre-wrap; }
.principle blockquote { margin: 0; padding: 0 0 0 14px; border-left: 2px solid var(--accent); color: var(--text); font-family: var(--font-ar); font-size: 17px; line-height: 1.8; text-align: right; }
html[lang="ar"] .principle blockquote { border-left: none; border-right: 2px solid var(--accent); padding: 0 14px 0 0; }
.ar-verbatim .body-ar { font-family: var(--font-ar); font-size: 17px; line-height: 1.95; white-space: pre-wrap; }

/* -------- Long full-law page (ConsultantPlus pattern) -------- */
.law-layout { display: grid; grid-template-columns: 280px 1fr; gap: 40px; align-items: start; }
.law-nav {
  position: sticky; top: 72px; max-height: calc(100vh - 92px); overflow-y: auto;
  font-size: 14px; line-height: 1.4; padding-right: 10px;
}
html[lang="ar"] .law-nav { padding-right: 0; padding-left: 10px; }
.law-nav h2 { font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); margin: 0 0 10px; }
.law-nav details { margin: 0 0 6px; }
.law-nav summary { cursor: pointer; padding: 3px 0; color: var(--text); font-weight: 500; list-style: none; }
.law-nav summary::-webkit-details-marker { display: none; }
.law-nav summary::before { content: "▸"; color: var(--muted); margin-right: 6px; font-size: 10px; display: inline-block; width: 10px; }
.law-nav details[open] summary::before { content: "▾"; }
html[lang="ar"] .law-nav summary::before { margin-right: 0; margin-left: 6px; }
.law-nav ul { list-style: none; margin: 2px 0 8px 16px; padding: 0; }
html[lang="ar"] .law-nav ul { margin-left: 0; margin-right: 16px; }
.law-nav ul li a { display: block; padding: 2px 6px; color: var(--muted); border-left: 2px solid transparent; }
html[lang="ar"] .law-nav ul li a { border-left: none; border-right: 2px solid transparent; }
.law-nav ul li a:hover { color: var(--text); text-decoration: none; }
.law-nav ul li a.active { color: var(--accent); border-left-color: var(--accent); }
html[lang="ar"] .law-nav ul li a.active { border-right-color: var(--accent); border-left-color: transparent; }

.law-body { min-width: 0; max-width: var(--measure); }
.law-body > h1 { font-size: 26px; line-height: 1.25; margin: 0 0 6px; font-weight: 600; }
.law-body > .meta-line { font-size: 13px; color: var(--muted); margin: 0 0 30px; display: flex; flex-wrap: wrap; gap: 14px; }
.law-body > .meta-line .dot { color: var(--line); }

.chapter-section { margin: 48px 0 0; }
.chapter-section:first-of-type { margin-top: 20px; }
.chapter-section > h2 {
  font-size: 15px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em;
  color: var(--muted); margin: 0 0 4px; padding-bottom: 8px; border-bottom: 1px solid var(--line);
}
.chapter-section > .chapter-ar { font-size: 15px; color: var(--muted); margin: 0 0 20px; }
html[lang="ar"] .chapter-section > .chapter-ar { font-size: 17px; color: var(--text); }

.article-inline { margin: 36px 0 0; scroll-margin-top: 72px; }
.article-inline:first-of-type { margin-top: 24px; }
.article-inline h3 {
  font-size: 18px; margin: 0 0 10px; font-weight: 600;
  display: flex; align-items: baseline; gap: 10px;
}
.article-inline h3 a { color: var(--text); }
.article-inline h3 a:hover { color: var(--accent); text-decoration: none; }
.article-inline h3 .anchor {
  font-size: 13px; color: var(--muted); opacity: 0; transition: opacity 0.15s;
}
.article-inline:hover h3 .anchor { opacity: 1; }
.article-inline .body { font-family: var(--font-en); font-size: 16px; line-height: 1.7; white-space: pre-wrap; }
html[lang="ar"] .article-inline .body, .article-inline .body-ar {
  font-family: var(--font-ar); font-size: 17px; line-height: 1.85;
  text-align: right; white-space: pre-wrap;
}

/* -------- Home / group landings -------- */
.hero { padding: 36px 0 20px; max-width: var(--measure); }
.hero h1 { font-size: 30px; margin: 0 0 8px; letter-spacing: -0.01em; font-weight: 600; }
.hero p { color: var(--muted); font-size: 16px; margin: 0; }
.act-list { list-style: none; margin: 28px 0 0; padding: 0; max-width: var(--measure); }
.act-list li { padding: 16px 0; border-bottom: 1px solid var(--line); }
.act-list li.disabled { opacity: 0.45; }
.act-list .name { display: block; font-size: 17px; font-weight: 500; line-height: 1.3; }
.act-list .name a { color: var(--text); }
.act-list .name a:hover { color: var(--accent); text-decoration: none; }
.act-list .count { display: block; font-size: 13px; color: var(--muted); margin-top: 4px; }

footer { border-top: 1px solid var(--line); margin-top: 80px; padding: 20px 22px; text-align: center; font-size: 13px; color: var(--muted); }
footer a { color: var(--muted); }
footer a:hover { color: var(--text); }

@media (max-width: 900px) {
  .law-layout { grid-template-columns: 1fr; }
  .law-nav { position: static; max-height: none; order: 2; margin-top: 30px; padding-top: 20px; border-top: 1px solid var(--line); }
  .nav { display: none; }
}

@media print {
  :root {
    --bg: #ffffff; --surface: #ffffff; --surface-2: #f5f5f5;
    --line: #cccccc; --text: #000000; --muted: #444444; --accent: #0a4fb3;
  }
  html { scroll-behavior: auto; }
  body { font-size: 11pt; }
  .masthead, .nav, .theme-btn, .lang-switch, .law-nav, .prev-next, .cite-block, footer, .ar-excerpt summary { display: none !important; }
  .article-page, .law-body { max-width: 100%; }
  a { color: inherit !important; text-decoration: none; }
  a[href^="http"]::after { content: " (" attr(href) ")"; font-size: 9pt; color: #444; }
  .ar-excerpt { break-inside: avoid; }
  .ar-excerpt[open] summary { display: block !important; }
  .article-inline { break-inside: avoid; }
}
"""

APP_JS = """// NizamLex — theme toggle + scrollspy. No globals, no deps.
(function () {
  // Theme toggle
  var btn = document.querySelector('.theme-btn');
  if (btn) {
    btn.addEventListener('click', function () {
      var root = document.documentElement;
      var current = root.getAttribute('data-theme');
      var next = current === 'light' ? 'dark' : 'light';
      root.setAttribute('data-theme', next);
      try { localStorage.setItem('nizamlex-theme', next); } catch (e) {}
    });
  }

  // Law as of a date: every text is already in the page, this shows and hides it.
  var asof = document.querySelector('.asof');
  if (asof) {
    var input = asof.querySelector('input');
    var status = asof.querySelector('.asof-status');
    var lang = document.documentElement.lang;
    var other = document.querySelector('.lang-switch');
    var checked = asof.dataset.checked;
    var isDate = function (iso) {
      var d = /^\\d{4}-\\d{2}-\\d{2}$/.test(iso) ? new Date(iso + 'T00:00:00Z') : new Date(NaN);
      return !isNaN(d) && d.toISOString().slice(0, 10) === iso;
    };
    var name = function (iso) {
      return new Date(iso + 'T00:00:00Z').toLocaleDateString(lang === 'ar' ? 'ar-u-ca-gregory-nu-latn' : 'en-GB',
        { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
    };
    var show = function (iso) {
      var valid = isDate(iso);
      var past = valid && iso >= asof.dataset.start && iso <= checked;
      var changed = [];
      document.querySelectorAll('.article-inline').forEach(function (art) {
        var old = null;
        art.querySelectorAll('.earlier').forEach(function (d) {
          var hit = past && iso >= d.dataset.from && iso <= d.dataset.to;
          d.open = hit;
          d.classList.toggle('in-force', hit);
          var summary = d.querySelector('summary');
          d.dataset.earlier = d.dataset.earlier || summary.textContent;
          summary.textContent = hit ? d.dataset.label : d.dataset.earlier;
          if (hit) old = d;
        });
        var body = art.querySelector('.body');
        var added = art.querySelector('.not-yet');
        var absent = !!added && past && iso < added.dataset.from;
        if (added) added.hidden = !absent;
        if (body) body.hidden = !!old || absent;
        if (old || absent) changed.push(art);
      });
      status.textContent = iso ? asof.dataset.invalid : '';
      if (valid) {
        var key = iso > checked ? 'future' : iso < asof.dataset.start ? 'before' : changed.length ? 'past' : 'same';
        status.textContent = asof.dataset[key].replace('{d}', name(iso));
        changed.forEach(function (art, i) {
          if (i) status.append(lang === 'ar' ? '، ' : ', ');
          var a = document.createElement('a');
          a.href = '#' + art.id;
          var label = art.querySelector('h3 a').textContent;
          a.textContent = changed.length > 10 ? label.split(':')[0] : label;
          status.append(a);
        });
        if (changed.length) status.append('.');
      }
      var url = new URL(location.href);
      if (valid) url.searchParams.set('date', iso); else url.searchParams.delete('date');
      history.replaceState(null, '', url);
      var twin = new URL(other.href);
      twin.search = url.search;
      other.href = twin;
    };
    input.addEventListener('change', function () { show(input.value || (input.validity.badInput ? 'invalid' : '')); });
    // The text in force on the chosen day stays open: the current text is hidden then.
    document.querySelectorAll('.earlier > summary').forEach(function (s) {
      s.addEventListener('click', function (e) { if (s.parentNode.classList.contains('in-force')) e.preventDefault(); });
    });
    asof.querySelector('.asof-reset').addEventListener('click', function () { input.value = ''; show(''); status.textContent = asof.dataset.current; });
    asof.querySelector('.asof-row').hidden = false;
    var asked = new URLSearchParams(location.search).get('date');
    if (asked) { if (isDate(asked)) input.value = asked; show(asked); }
  }

  // Scrollspy for the full-law page nav
  var nav = document.querySelector('.law-nav');
  if (!nav || !('IntersectionObserver' in window)) return;
  var links = {};
  nav.querySelectorAll('a[href^="#article-"]').forEach(function (a) {
    var id = a.getAttribute('href').slice(1);
    links[id] = a;
  });
  var articles = document.querySelectorAll('.article-inline[id]');
  if (!articles.length) return;

  var active = null;
  function setActive(id) {
    if (active === id) return;
    if (active && links[active]) links[active].classList.remove('active');
    active = id;
    if (links[id]) {
      links[id].classList.add('active');
      // keep the active link in view inside the sticky nav
      var r = links[id].getBoundingClientRect();
      var nr = nav.getBoundingClientRect();
      if (r.top < nr.top || r.bottom > nr.bottom) {
        links[id].scrollIntoView({ block: 'nearest' });
      }
    }
  }

  var io = new IntersectionObserver(function (entries) {
    entries.forEach(function (e) {
      if (e.isIntersecting) setActive(e.target.id);
    });
  }, { rootMargin: '-80px 0px -60% 0px', threshold: 0 });

  articles.forEach(function (a) { io.observe(a); });

  // Open the AR excerpt <details> if the page loaded with #ar in the URL.
  if (location.hash === '#ar') {
    var d = document.getElementById('ar');
    if (d) d.open = true;
  }
})();
"""

# Pre-paint script — external (sync) so we avoid inline-script CSP constraints.
THEME_JS = """// NizamLex pre-paint theme; must load synchronously in <head>.
(function(){try{var t=localStorage.getItem('nizamlex-theme');if(t==='light'||t==='dark')document.documentElement.setAttribute('data-theme',t);}catch(e){}})();
"""


def _asset_hash(content: str) -> str:
    import hashlib
    return hashlib.sha256(content.encode()).hexdigest()[:8]


CSS_V = _asset_hash(STYLE_CSS)
JS_V = _asset_hash(APP_JS)
THEME_V = _asset_hash(THEME_JS)


def canonical_twin_urls(path: str) -> tuple[str, str]:
    """Return absolute (json_url, md_url) for the canonical EN-tree twin
    corresponding to an article or decision `path` (NZML-065 b.4).

    One canonical bilingual twin per logical article/decision; both EN
    and AR HTML pages point at the SAME EN-tree twin URL via
    <link rel="alternate">. Trailing slash is dropped and `.json` / `.md`
    appended. Caller must only invoke for paths where a twin exists —
    emitting `<link rel="alternate">` to a 404 target is exactly the
    class of bug build_sanity.py now blocks."""
    # Canonicalize to EN tree regardless of caller's lang.
    if path.startswith("/ar/"):
        en_path = "/en/" + path[4:]
    else:
        en_path = path
    base = en_path.rstrip("/")
    return (f"{BASE_URL}{base}.json", f"{BASE_URL}{base}.md")


def head(title: str, lang: str, path: str, description: str = "", noindex: bool = False, twins: bool = False) -> str:
    desc = esc(description or TAG)
    canonical = f"{BASE_URL}{path}"
    noindex_meta = '<meta name="robots" content="noindex,follow">\n' if noindex else ""
    if lang == "en":
        alt = path.replace("/en/", "/ar/", 1)
        hreflangs = (
            f'<link rel="alternate" hreflang="en" href="{BASE_URL}{path}">'
            f'<link rel="alternate" hreflang="ar" href="{BASE_URL}{alt}">'
            f'<link rel="alternate" hreflang="x-default" href="{BASE_URL}{path}">'
        )
    else:
        alt = path.replace("/ar/", "/en/", 1)
        hreflangs = (
            f'<link rel="alternate" hreflang="en" href="{BASE_URL}{alt}">'
            f'<link rel="alternate" hreflang="ar" href="{BASE_URL}{path}">'
            f'<link rel="alternate" hreflang="x-default" href="{BASE_URL}{alt}">'
        )
    if twins:
        twin_json, twin_md = canonical_twin_urls(path)
        hreflangs += (
            f'<link rel="alternate" type="application/json" href="{twin_json}">'
            f'<link rel="alternate" type="text/markdown" href="{twin_md}">'
        )
    dir_attr = "rtl" if lang == "ar" else "ltr"
    return (
        f'<!doctype html>\n<html lang="{lang}" dir="{dir_attr}">\n<head>\n'
        f'<meta charset="utf-8">\n'
        f'<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        f"<title>{esc(title)} · {BRAND}</title>\n"
        f'<meta name="description" content="{desc}">\n'
        f'{noindex_meta}'
        f'<link rel="canonical" href="{canonical}">\n'
        f"{hreflangs}\n"
        f'<link rel="icon" type="image/svg+xml" href="/static/favicon.svg">\n'
        f'<link rel="stylesheet" href="/static/style.css?v={CSS_V}">\n'
        f'<script src="/static/theme.js?v={THEME_V}"></script>\n'
        f'<script src="/static/app.js?v={JS_V}" defer></script>\n'
        f'<script type="module" src="https://static.cloudflareinsights.com/beacon.min.js" '
        f'data-cf-beacon=\'{{"token": "53d750ba97a44411b53c78697f8afdab"}}\'></script>\n'
    )


def masthead(lang: str, other_path: str) -> str:
    return (
        '<header class="masthead"><div class="in">'
        f'<a class="brand" href="/{lang}/">{BRAND}<span class="dot">.</span></a>'
        f'<nav class="nav">'
        f'<a href="/{lang}/">{t(lang, "Home", "الرئيسية")}</a>'
        f'<a href="/{lang}/about/">{t(lang, "About", "حول")}</a>'
        f'<a href="/{lang}/updates/">{t(lang, "Updates", "التحديثات")}</a>'
        "</nav>"
        '<span class="spacer"></span>'
        f'<a href="{other_path}" class="lang-switch" '
        f'lang="{"en" if lang == "ar" else "ar"}" '
        f'dir="{"ltr" if lang == "ar" else "rtl"}">'
        f'{t(lang, "العربية", "English")}</a>'
        '<button class="theme-btn" aria-label="Toggle theme">◐</button>'
        "</div></header>"
    )


def disclaimer(lang: str) -> str:
    msg = t(
        lang,
        "<b>Independent reference.</b> Not affiliated with ZATCA, GSTC, Bureau of Experts, or any Saudi authority. Reference only — not legal or tax advice.",
        "<b>مرجع مستقل.</b> غير مرتبط بـ ZATCA أو GSTC أو هيئة الخبراء أو أي جهة سعودية. للمرجعية فقط — ليست نصيحة قانونية أو ضريبية.",
    )
    link = t(lang, "Methodology", "المنهجية")
    return (
        f'<p class="disclaimer">{msg} '
        f'<a href="/{lang}/about/#methodology">{link}</a></p>'
    )


def translation_badge(lang: str, ar_url: str = "#ar") -> str:
    if lang != "en":
        return ""
    return (
        '<p class="translation-badge">'
        "English rendering below is an unofficial translation prepared by this site. "
        f'The <a href="{ar_url}">official Arabic text</a> prevails on any discrepancy.</p>'
    )


def footer_html(lang: str) -> str:
    about = t(lang, "About", "حول")
    sub = t(lang, TAG, "مرجع نظامي سعودي مستقل")
    return (
        f'<footer>© 2026 {BRAND} · {sub} · '
        f'<a href="/{lang}/about/">{about}</a></footer>'
    )


# ============================================================
# NZML-079 step 3: shared helpers used by all renderer modules
# ============================================================


def group_by_chapter(articles: list[dict]) -> list[dict]:
    """Return list of {ordinal_ar, title_ar, roman, title_en, articles:[...]}"""
    out: list[dict] = []
    seen: dict[str, dict] = {}
    for a in articles:
        key = a["chapter_ordinal_ar"]
        if key not in seen:
            roman, title_en = CHAPTERS_EN.get(key, (key, a["chapter_title_ar"]))
            seen[key] = {
                "ordinal_ar": key,
                "title_ar": a["chapter_title_ar"],
                "roman": roman,
                "title_en": title_en,
                "articles": [],
            }
            out.append(seen[key])
        seen[key]["articles"].append(a)
    return out


def get_source_info(act_id: str) -> dict:
    """Return the sources.json entry for act_id, or an empty dict."""
    return SOURCES_REGISTRY.get("acts", {}).get(act_id, {}) or {}


def _days_since(date_str: str) -> int | None:
    """Days between date_str (YYYY-MM-DD) and today. None if unparseable."""
    if not date_str:
        return None
    try:
        from datetime import date
        y, m, d = (int(x) for x in date_str.split("-"))
        delta = date.today() - date(y, m, d)
        return delta.days
    except Exception:
        return None


def history_jump_button(lang: str, target: str = "history") -> str:
    """Compact anchor link to #history for amended articles, emitted right next
    to the status pill so the reader can get to the Point-in-Time timeline
    without scrolling past the whole article body first.
    """
    return (
        f'<a class="history-jump" href="#{target}">'
        f'{t(lang, "View history", "عرض التسلسل")} ↓</a>'
    )


# Articles of the GCC VAT Agreement changed by the 2026 amendments (Royal Decree M/280,
# gazette issue 5162 of 5 June 2026), with what the new text says.
GCC_2026_AMENDMENTS = {
    "12": ("Paragraph 4 is replaced: how tax is settled or recovered between states when goods are later shown to "
           "have moved to another member state, including an option to tax them at that state's entry points and "
           "refund the tax paid in the state of supply.",
           "استُبدلت الفقرة 4: كيفية تسوية الضريبة أو استردادها بين الدول إذا ثبت لاحقًا انتقال السلع إلى دولة عضو أخرى، "
           "مع إمكان فرض الضريبة في منافذ الدخول لتلك الدولة ورد الضريبة المدفوعة في دولة التوريد."),
    "13": ("The article is replaced: the SAR 10,000 rule stays, and the Ministerial Committee may approve other "
           "settlement rules, including tax at the entry point with a refund of the tax paid in the state of supply.",
           "استُبدلت المادة: يبقى حد عشرة آلاف ريال، ويجوز للجنة الوزارية إقرار أحكام أخرى للتسوية، منها فرض الضريبة في "
           "منفذ الدخول مع رد الضريبة المدفوعة في دولة التوريد."),
    "25": ("Paragraph 1 is replaced: each member state applies the basic rate set by its own law, which may not be "
           "below 5%. The text below still shows a single 5% rate.",
           "استُبدلت الفقرة 1: تطبق كل دولة عضو النسبة الأساسية بحسب نظامها المحلي على ألا تقل عن 5%. ولا يزال النص أدناه "
           "يعرض نسبة موحدة قدرها 5%."),
    "64": ("The article is replaced: import tax is still paid at the first point of entry and passed on to the state "
           "of destination; the Ministerial Committee may approve other rules, including tax at the entry points of "
           "the other member state with a refund of the tax already paid. Deferral through the tax return stays.",
           "استُبدلت المادة: تظل ضريبة الاستيراد تُسدد في منفذ الدخول الأول وتُحوّل إلى دولة المقصد، ويجوز للجنة الوزارية إقرار "
           "أحكام أخرى، منها فرض الضريبة في منافذ دخول الدولة العضو الأخرى مع رد الضريبة المدفوعة. ويبقى تأجيل السداد عبر "
           "الإقرار الضريبي."),
    "71": ("Paragraph 4 is replaced: the tax authorities of the states between which the supplies took place may "
           "access information on them. The new text no longer limits this to supplies between registered taxable persons.",
           "استُبدلت الفقرة 4: للجهات الضريبية في الدول التي تمت بينها التوريدات البينية الوصول إلى المعلومات المتعلقة بها، "
           "ولم يعد النص الجديد يقصر ذلك على التوريدات بين خاضعين للضريبة مسجلين."),
}


def gcc_numbering_note(lang: str, article_key: str | None) -> str:
    """The gazette prints 78 articles of the GCC VAT Agreement, ZATCA 79: Article 76 is missing there (NZML-112)."""
    if article_key not in ("76", "77", "78", "79"):
        return ""
    issue_en, issue_ar = "Umm Al-Qura, issue 4667 of 21 April 2017", "أم القرى، العدد 4667 بتاريخ 21 أبريل 2017"
    if article_key == "76":
        return t(lang, f"The Agreement as printed in the official gazette ({issue_en}) does not contain this article. We follow "
                       "ZATCA's edition, which has 79 articles.",
                 f"لا ترد هذه المادة في نص الاتفاقية المنشور في الجريدة الرسمية ({issue_ar}). ونتبع هنا نسخة هيئة الزكاة والضريبة "
                 "والجمارك التي تضم 79 مادة.")
    printed = int(article_key) - 1
    return t(lang, f"In the official gazette ({issue_en}) this is Article {printed}, because the article on annexes, "
                   "number 76 in ZATCA's edition, is not printed there. We follow ZATCA's numbering.",
             f"رقم هذه المادة في الجريدة الرسمية ({issue_ar}) هو {printed}، لأن المادة الخاصة بالملاحق، ورقمها 76 في نسخة هيئة الزكاة "
             "والضريبة والجمارك، لم ترد فيها. ونتبع هنا ترقيم الهيئة.")


def special_act_banner(lang: str, act_id: str, article_key: str | None = None) -> str:
    """Notice for the GCC VAT Agreement: the text shown is the 2017 one, and Saudi
    Arabia approved amendments to five articles in 2026 (NZML-099). Under Article 78
    an amendment enters into force by the Article 79 procedure (deposit of the second
    ratification); no source found confirms that this has happened.
    """
    if (act_id, article_key) == ("sa-cit-law", "2"):
        return '<aside class="act-notice" role="note">' + t(
            lang,
            "<strong>Start date of paragraph (a).</strong> Royal Decree M/153 replaced this paragraph and sets no start date. "
            "We use the day it was published in the official gazette, 3 July 2020 (Umm Al-Qura, issue 4838): under Article 71 of "
            "the Basic Law of Governance a law takes effect on publication unless it states another date. We found no official "
            "statement on the first tax year the change covers.",
            "<strong>تاريخ نفاذ الفقرة (أ).</strong> استُبدلت هذه الفقرة بالمرسوم الملكي م/153 الذي لم يحدد تاريخًا لنفاذه. ونعتمد "
            "تاريخ نشره في الجريدة الرسمية، وهو 3 يوليو 2020 (أم القرى، العدد 4838)، إذ تنص المادة 71 من النظام الأساسي للحكم على "
            "نفاذ الأنظمة من تاريخ نشرها ما لم يُنص على تاريخ آخر. ولم نجد بيانًا رسميًا يحدد أول سنة ضريبية يشملها التعديل.",
        ) + "</aside>"
    if act_id != "gcc-vat-agreement":
        return ""
    status = t(
        lang,
        "Saudi Arabia approved the amendments by Royal Decree M/280 of 8/12/1447H (25 May 2026), published on 5 June "
        "2026. Under Article 78 of the Agreement an amendment needs the approval of all member states and takes effect by "
        "the procedure of Article 79, once a second state deposits its ratification. We found no confirmation of "
        "either as of 24 December 2026.",
        "وافقت المملكة على التعديلات بالمرسوم الملكي م/280 وتاريخ 8/12/1447هـ (25 مايو 2026)، ونُشرت في 5 يونيو 2026. "
        "ووفقًا للمادة 78 من الاتفاقية يتطلب التعديل موافقة جميع الدول الأعضاء، وينفذ بالإجراء الوارد في المادة 79 عند إيداع "
        "وثيقة تصديق الدولة الثانية. وحتى 24 ديسمبر 2026 لم نجد ما يؤكد أيًا من الأمرين.",
    )
    source = (
        '<a href="https://www.uqn.gov.sa/decisions-and-regulations/4001105" rel="noopener">'
        + t(lang, "Decision in the official gazette", "القرار في الجريدة الرسمية") + "</a>, "
        '<a href="https://arabic.decreesa.com/p/516204/" rel="noopener">'
        + t(lang, "Arabic text of the decree (unofficial copy)", "نص المرسوم (نسخة غير رسمية)") + "</a>"
    )
    if article_key in GCC_2026_AMENDMENTS:
        en, ar = GCC_2026_AMENDMENTS[article_key]
        body = (t(lang, "<strong>Amendments to this article were approved in 2026; the text below is the original.</strong> What changes: ",
                  "<strong>أُقرّت تعديلات على هذه المادة في عام 2026، والنص أدناه هو النص الأصلي.</strong> ما يتغير: ")
                + esc(t(lang, en, ar)) + " " + status + " " + source + ".")
    else:
        links = t(lang, ", ", "، ").join(
            f'<a href="/{lang}/sa/vat/gcc/article-{k}/">{k}</a>' for k in GCC_2026_AMENDMENTS)
        body = (t(lang,
                  "<strong>Treaty between six Gulf states, original text.</strong> The 2026 amendments to Articles "
                  f"{links} are not included in the text below. ",
                  "<strong>اتفاقية بين ست دول خليجية، بنصها الأصلي.</strong> لا يتضمن النص أدناه تعديلات عام 2026 على "
                  f"المواد {links}. ") + status + " " + source + ".")
    numbering = gcc_numbering_note(lang, article_key)
    if numbering:
        numbering = f'<aside class="act-notice" role="note"><strong>{t(lang, "Article number.", "رقم المادة.")}</strong> {numbering}</aside> '
    return f'{numbering}<aside class="act-notice" role="note">{body}</aside>'


def consolidation_banner(lang: str, act_id: str) -> str:
    """NZML-040: visible act-level banner with consolidation, snapshot date, primary-source button.

    Returns "" when sources.json has no entry for this act.
    """
    info = get_source_info(act_id)
    if not info:
        return ""
    snapshot = info.get("snapshot_date") or ""
    pdf_url = info.get("pdf_source_url") or ""
    sha = (info.get("pdf_sha256") or "")[:12]
    amendments = info.get("amendments") or []

    amd_line = ""
    if info.get("status_note"):
        amd_line = esc(info["status_note"][lang])
    elif amendments:
        parts = []
        for a in amendments:
            label = t(lang, a.get("decree") or "", a.get("decree_ar") or a.get("decree") or "")
            yr = a.get("year")
            note = t(lang, a.get("note") or "", a.get("note_ar") or a.get("note") or "")
            bit = f"{label}" + (f" ({yr})" if yr else "")
            if note:
                bit += f" — {esc(note)}"
            parts.append(bit)
        amd_text = t(lang, "; ", "؛ ").join(parts)
        amd_line = t(
            lang,
            f"Consolidated text reflecting amendments: {amd_text}.",
            f"نص موحَّد يعكس التعديلات: {amd_text}.",
        )
    else:
        amd_line = t(
            lang,
            "Consolidated text; the list of amendments is being verified.",
            "نص موحَّد؛ قائمة التعديلات قيد التحقق.",
        )

    snap_label = t(lang, "Source snapshot", "تاريخ النسخة من المصدر")
    pdf_mark = "" if "uqn.gov.sa/details" in pdf_url else " (PDF)"  # gazette pages are not PDF files
    btn_label = t(lang, "View primary source", "عرض المصدر الأولي") + pdf_mark

    pdf_link = f'<a class="btn-source" href="{esc(pdf_url)}" rel="noopener">{btn_label}</a>' if pdf_url else ""
    sha_html = f'<span class="dot">·</span><span>SHA256 <code>{esc(sha)}…</code></span>' if sha else ""

    return (
        f'<aside class="source-banner" aria-label="{t(lang, "Source and version", "المصدر والإصدار")}">'
        f'<p class="source-banner-head">{amd_line}</p>'
        f'<p class="source-banner-sub">'
        f'<span>{snap_label}: <strong>{esc(snapshot)}</strong></span>'
        f'{sha_html}'
        f'</p>'
        f'{pdf_link}'
        f'</aside>'
    )


def freshness_warnings() -> list[str]:
    """NZML-040: build-time check — list acts whose snapshot is older than FRESHNESS_WARN_DAYS."""
    warnings = []
    for act_id, info in SOURCES_REGISTRY.get("acts", {}).items():
        age = _days_since(info.get("snapshot_date") or "")
        if age is not None and age > FRESHNESS_WARN_DAYS:
            warnings.append(f"⚠️  act {act_id}: snapshot_date {info.get('snapshot_date')} is {age} days old (>{FRESHNESS_WARN_DAYS})")
    return warnings


def source_meta_line(lang: str, act_meta: dict, effective: str, decree: str = "", edition: dict | None = None) -> str:
    """One-line act meta: source link + optional decree ref + effective date.

    `decree` defaults to empty — pass "M/113" etc. where it's useful. Only Phase 1
    VAT Law needs the hardcoded decree reference; Phase 2A/2B acts leave this
    empty since the full consolidation_banner right above already carries the
    decree information.
    """
    official = esc(act_meta.get("official_source") or "https://zatca.gov.sa/")
    date_label = t(lang, "Consolidated", "آخر تحديث")
    source_label = t(lang, "Source", "المصدر")
    decree_bit = f'<span class="dot">·</span><span>{esc(t(lang, "Royal Decree", "مرسوم ملكي"))} {esc(decree)}</span>' if decree else ""
    return (
        f'<p class="meta-line">'
        f"<span>{source_label}: "
        f'<a href="{official}" rel="noopener">ZATCA</a></span>'
        f'{decree_bit}'
        f'<span class="dot">·</span>'
        f"<span>{esc(edition[lang]) if edition else f'{date_label}: {esc(effective)}'}</span>"
        "</p>"
    )


def cite_block(lang: str, n: int, version_label: dict) -> str:
    if lang == "ar":
        ar_cite = f'المادة ({n}) من نظام ضريبة القيمة المضافة الصادر بالمرسوم الملكي رقم م/113 بتاريخ 2 ذي القعدة 1438هـ ({version_label["ar"]})'
        return (
            f'<div class="cite-block"><h3>الاستشهاد</h3>'
            f'<div class="cite-text">{ar_cite}.</div></div>'
        )
    url = f"{BASE_URL}/en/sa/vat/law/article-{n}/"
    cite = (
        f"Value Added Tax Law (Royal Decree M/113), art. {n}, "
        f"Kingdom of Saudi Arabia ({version_label['en'][0].lower() + version_label['en'][1:]}). "
        f'NizamLex, {url}'
    )
    return (
        f'<div class="cite-block"><h3>Cite this article</h3>'
        f'<div class="cite-text">{cite}</div></div>'
    )


def prev_next(lang: str, n: int, total: int) -> str:
    base = f"/{lang}/sa/vat/law"
    parts: list[str] = []
    if n > 1:
        parts.append(
            f'<a href="{base}/article-{n-1}/">'
            f'<span class="pn-label">{t(lang, "Previous", "السابقة")}</span>'
            f'{t(lang, "Article", "المادة")} {n-1}</a>'
        )
    else:
        parts.append("<span></span>")
    if n < total:
        parts.append(
            f'<a class="pn-next" href="{base}/article-{n+1}/">'
            f'<span class="pn-label">{t(lang, "Next", "التالية")}</span>'
            f'{t(lang, "Article", "المادة")} {n+1}</a>'
        )
    else:
        parts.append('<span class="pn-next"></span>')
    return f'<nav class="prev-next">{"".join(parts)}</nav>'


def related_decisions_inline(decisions_ids: list[dict], all_decisions: dict, lang: str) -> str:
    """Related GSTC decisions block — collapsed <details> by default so it stays
    out of the article's visual flow on mobile and on single-page views.
    """
    if not decisions_ids:
        return ""
    lines = []
    for d in decisions_ids:
        did = d["id"]
        meta = all_decisions.get(did, {})
        date = esc(meta.get("date") or d.get("date") or "")
        href = f"/{lang}/sa/disputes/decisions/{did.lower()}/"
        para = d.get("paragraph")
        para_html = f'<span class="para">{t(lang, "para", "فقرة")} {esc(str(para))}</span>' if para else ""
        lines.append(
            f'<li><a href="{href}">{esc(did)}</a>'
            f'{para_html}'
            f'<span class="date">{date}</span></li>'
        )
    heading = t(lang, "Related GSTC decisions", "قرارات اللجان ذات الصلة")
    return (
        f'<details class="related-decisions-inline">'
        f'<summary>{heading} <span class="rel-count">({len(decisions_ids)})</span></summary>'
        f'<ul>{"".join(lines)}</ul>'
        f'</details>'
    )


def related_articles_inline(article_refs: list[dict], lang: str) -> str:
    """Render the "Cited laws / related articles" block on a decision page.

    article_refs = [{"act_id": ..., "article_key": ..., "paragraph": ...}, ...]
    """
    if not article_refs:
        return ""
    # Human-readable act labels (fallback = act_id itself)
    act_labels = {
        "sa-vat-law-m113": t(lang, "VAT Law M/113", "نظام ضريبة القيمة المضافة م/113"),
        "sa-vat-ir": t(lang, "VAT Implementing Regulations", "اللائحة التنفيذية لضريبة القيمة المضافة"),
        "gcc-vat-agreement": t(lang, "GCC VAT Agreement", "الاتفاقية الموحدة لضريبة القيمة المضافة"),
        "sa-einvoicing-reg": t(lang, "E-Invoicing Regulation", "لائحة الفوترة الإلكترونية"),
        "sa-einvoicing-res": t(lang, "E-Invoicing Resolution", "القرار الإداري للفوترة الإلكترونية"),
        "sa-rett-law": t(lang, "RETT Law", "نظام ضريبة التصرفات العقارية"),
        "sa-rett-ir": t(lang, "RETT Implementing Regulations", "اللائحة التنفيذية لضريبة التصرفات العقارية"),
        "sa-gstc-rules": t(lang, "Settlement Committees Rules", "قواعد عمل لجان تسوية الخلافات"),
        "sa-gstc-committee-rules": t(lang, "Zakat, Tax and Customs Committees Rules", "قواعد عمل اللجان الزكوية والضريبية والجمركية"),
        "sa-cit-law": t(lang, "Income Tax Law", "نظام ضريبة الدخل"),
        "sa-cit-ir": t(lang, "Income Tax Implementing Regulations", "اللائحة التنفيذية لضريبة الدخل"),
        "sa-tp-bylaws": t(lang, "Transfer Pricing Bylaws", "تعليمات تسعير المعاملات"),
        "sa-excise-law": t(lang, "Excise Tax Law", "نظام الضريبة الانتقائية"),
        "sa-excise-ir": t(lang, "Excise Tax Implementing Regulations", "اللائحة التنفيذية للضريبة الانتقائية"),
        "sa-zakat-decree-m40": t(lang, "Zakat Royal Decree M/40", "مرسوم ملكي م/40"),
        "sa-zakat-ir": t(lang, "Zakat Implementing Regulations", "اللائحة التنفيذية لجباية الزكاة"),
    }
    # Act group + slug mapping for URL (mirrors enrich_phase2a_act_page)
    group_slug = {
        "sa-vat-law-m113":          ("vat", "law"),
        "sa-vat-ir":                ("vat", "ir"),
        "gcc-vat-agreement":        ("vat", "gcc"),
        "sa-einvoicing-reg":        ("vat", "einvoicing-reg"),
        "sa-einvoicing-res":        ("vat", "einvoicing-res"),
        "sa-rett-law":              ("rett", "law"),
        "sa-rett-ir":               ("rett", "ir"),
        "sa-gstc-rules":            ("disputes", "gstc-rules"),
        "sa-gstc-committee-rules":  ("disputes", "gstc-committee-rules"),
        "sa-cit-law":               ("income-tax", "law"),
        "sa-cit-ir":                ("income-tax", "ir"),
        "sa-tp-bylaws":             ("income-tax", "tp"),
        "sa-excise-law":            ("excise", "law"),
        "sa-excise-ir":             ("excise", "ir"),
        "sa-zakat-decree-m40":      ("zakat", "decree"),
        "sa-zakat-ir":              ("zakat", "ir"),
    }
    lines = []
    for ref in article_refs:
        aid = ref.get("act_id", "")
        ak = ref.get("article_key", "")
        para = ref.get("paragraph")
        label = act_labels.get(aid, aid)
        gs = group_slug.get(aid)
        if not gs:
            continue
        group, slug = gs
        if aid == "sa-vat-law-m113":
            # Phase 1 VAT Law uses article-N style and lives at /sa/vat/law/article-N/
            href = f"/{lang}/sa/vat/law/article-{ak}/" if str(ak).isdigit() else f"/{lang}/sa/vat/law/#article-{ak}"
        else:
            # Phase 2A: /sa/{group}/{slug}/article-{N}/
            sub = f"article-{ak}" if str(ak).isdigit() else ak
            href = f"/{lang}/sa/{group}/{slug}/{sub}/"
        art_label = t(lang, f"Article {ak}", f"المادة {ak}")
        para_html = f'<span class="para">{t(lang, "para", "فقرة")} {esc(str(para))}</span>' if para else ""
        lines.append(
            f'<li><a href="{href}">{esc(label)} — {esc(art_label)}</a>{para_html}</li>'
        )
    heading = t(lang, "Cited laws & articles", "الأنظمة والمواد المستشهد بها")
    return (
        f'<details class="related-articles-inline" open>'
        f'<summary>{heading} <span class="rel-count">({len(article_refs)})</span></summary>'
        f'<ul>{"".join(lines)}</ul>'
        f'</details>'
    )


# ============================================================
# NZML-079 step 5a: site chrome pages (home / about / updates)
# ============================================================


def render_home(lang: str) -> str:
    path = f"/{lang}/"
    other_path = f'/{"ar" if lang == "en" else "en"}/'
    hero_h = t(lang, "Saudi Law Reference", "المرجع النظامي السعودي")
    hero_p = t(
        lang,
        "KSA statutes and GSTC decisions — Arabic originals with English translations, article-by-article, with per-article amendment history.",
        "الأنظمة السعودية وقرارات لجان GSTC — نصوص عربية رسمية مع ترجمات إنجليزية، مادة بمادة، مع تاريخ التعديلات لكل مادة.",
    )
    # Hierarchical IA — group tiles by thematic area, not by one long flat list.
    sections_en = [
        (
            "Tax Law",
            "KSA tax statutes and the General Secretariat of Tax Committees (GSTC) corpus.",
            [
                ("VAT", "/en/sa/vat/", True, "VAT Law M/113 + Implementing Regs + GCC + E-invoicing"),
                ("Income Tax & Transfer Pricing", "/en/sa/income-tax/", True, "Income Tax Law + IR + TP Bylaws"),
                ("Real Estate Transaction Tax", "/en/sa/rett/", True, "RETT Law + Implementing Regulations"),
                ("Zakat", "/en/sa/zakat/", True, "Royal Decree M/40 + Implementing Regulations"),
                ("Excise Tax", "/en/sa/excise/", True, "Excise Tax Law + Implementing Regulations"),
                ("Tax disputes", "/en/sa/disputes/", True, "GSTC rules and 543 verified decisions"),
            ],
        ),
        (
            "Employment & Commercial Law",
            "Non-tax statutes for foreign businesses operating in KSA. Growing coverage — more acts as they are ingested from the Bureau of Experts.",
            [
                ("Labor & Employment", "/en/sa/labor/", True, "Labor Law M/51 (consolidated through M/44 2024)"),
                ("Personal Data Protection (PDPL)", "/en/sa/data-protection/", True, "PDPL M/19 with per-article amendment history"),
                ("Arbitration Law", "/en/sa/arbitration/", True, "Arbitration Law M/34 (58 articles, re-scraped after 2026-12-23 incident)"),
                ("Bankruptcy Law", "/en/sa/bankruptcy/", True, "Bankruptcy Law M/50 (231 articles, re-scraped after 2026-12-23 incident)"),
                ("Commercial Courts Law", "/en/sa/commercial-court/", True, "Law of Commercial Courts M/93 (94 articles, 2020)"),
                ("Companies Law", "#", False, "Coming after Labor GSC gate"),
                ("Civil Transactions Law", "#", False, "Coming after Labor GSC gate"),
            ],
        ),
    ]
    sections_ar = [
        (
            "القانون الضريبي",
            "الأنظمة الضريبية السعودية وقرارات الأمانة العامة للجان الضريبية (GSTC).",
            [
                ("ضريبة القيمة المضافة", "/ar/sa/vat/", True, "النظام + اللائحة التنفيذية + الاتفاقية الخليجية + الفوترة الإلكترونية"),
                ("ضريبة الدخل وتسعير المعاملات", "/ar/sa/income-tax/", True, "نظام ضريبة الدخل + اللائحة التنفيذية + تعليمات تسعير المعاملات"),
                ("ضريبة التصرفات العقارية", "/ar/sa/rett/", True, "النظام + اللائحة التنفيذية"),
                ("الزكاة", "/ar/sa/zakat/", True, "المرسوم الملكي م/40 + اللائحة التنفيذية"),
                ("الضريبة الانتقائية", "/ar/sa/excise/", True, "النظام + اللائحة التنفيذية"),
                ("المنازعات الضريبية", "/ar/sa/disputes/", True, "قواعد GSTC و543 قرارًا موثّقًا"),
            ],
        ),
        (
            "قانون العمل والقانون التجاري",
            "الأنظمة غير الضريبية للأعمال الأجنبية العاملة في المملكة. التغطية تتوسّع تدريجيًا بإدراج أنظمة جديدة من هيئة الخبراء.",
            [
                ("العمل", "/ar/sa/labor/", True, "نظام العمل م/51 (موحَّد حتى م/44 2024)"),
                ("حماية البيانات الشخصية (PDPL)", "/ar/sa/data-protection/", True, "نظام م/19 مع تاريخ التعديلات لكل مادة"),
                ("نظام التحكيم", "/ar/sa/arbitration/", True, "نظام التحكيم م/34 (58 مادة، أُعيد إدراجه بعد حادثة 2026-12-23)"),
                ("نظام الإفلاس", "/ar/sa/bankruptcy/", True, "نظام الإفلاس م/50 (231 مادة، أُعيد إدراجه بعد حادثة 2026-12-23)"),
                ("نظام المحاكم التجارية", "/ar/sa/commercial-court/", True, "نظام المحاكم التجارية م/93 (94 مادة، 2020)"),
                ("الشركات", "#", False, "قريبًا"),
                ("المعاملات المدنية", "#", False, "قريبًا"),
            ],
        ),
    ]
    sections = sections_en if lang == "en" else sections_ar

    html = []
    for heading, blurb, tiles in sections:
        items = []
        for name, href, active, note in tiles:
            if active:
                items.append(
                    f"<li>"
                    f'<span class="name"><a href="{href}">{esc(name)}</a></span>'
                    f'<span class="count">{esc(note)}</span>'
                    "</li>"
                )
            else:
                items.append(
                    f'<li class="disabled">'
                    f'<span class="name">{esc(name)}</span>'
                    f'<span class="count">{esc(note)}</span>'
                    "</li>"
                )
        html.append(
            f'<section class="home-section">'
            f'<h2>{esc(heading)}</h2>'
            f'<p class="home-blurb">{esc(blurb)}</p>'
            f'<ul class="act-list">{"".join(items)}</ul>'
            f'</section>'
        )
    return (
        head(hero_h, lang, path)
        + "</head>\n<body>\n"
        + masthead(lang, other_path)
        + '<div class="container">'
        + disclaimer(lang)
        + '<section class="hero">'
        + f"<h1>{esc(hero_h)}</h1>"
        + f"<p>{esc(hero_p)}</p>"
        + "</section>"
        + "".join(html)
        + "</div>"
        + footer_html(lang)
        + "</body></html>\n"
    )


def render_about(lang: str) -> str:
    path = f"/{lang}/about/"
    other_path = f'/{"ar" if lang == "en" else "en"}/about/'
    if lang == "en":
        title = "About NizamLex"
        body = """
<h1>About NizamLex</h1>
<p><strong>NizamLex</strong> is an independent reference to Saudi tax law — laws, regulations, and decisions from the General Secretariat of Tax Committees (GSTC) — presented article-by-article in Arabic with English translations and cross-references to related committee decisions.</p>
<p>We are not affiliated with ZATCA, GSTC, the Bureau of Experts, or any Saudi government authority. This site is a reference work; nothing here is legal or tax advice.</p>

<h2 id="methodology">Methodology</h2>
<p><strong>Sources.</strong> Arabic texts are extracted from official ZATCA PDF publications. Each article page and the full-law page link to the original source document on zatca.gov.sa.</p>
<p><strong>Arabic extraction.</strong> Rather than parsing PDF text layers directly (which commonly reorder RTL content), we render each page as an image and transcribe it with vision models. Extracted articles are checked with automated BiDi linters and a numeric-diff validator against the PDF text layer where available; there is no human legal review.</p>
<p><strong>English translations.</strong> AI-assisted, not reviewed by a Saudi-licensed lawyer. The official Arabic version always prevails in case of discrepancy.</p>
<p><strong>GSTC decisions.</strong> We publish the full verbatim Arabic text of 543 GSTC VAT decisions under the KSA Copyright Law M/169 Article 4 &para;2 exclusion for "decisions and orders issued by administrative and quasi-judicial committees" (Royal Decree M/169 of 14/08/1447 AH, which replaced the repealed M/41 of 2003). Each page carries the compendium source link, SHA256 of the archived source, decision number, and date. Personal data is redacted upstream (PDPL). An unofficial machine-translated English version is being rolled out. 154 earlier decisions are retained as short-summary abstracts (older). Rollback rules are codified in the project policy.</p>
<p><strong>Updates.</strong> We track amendments to published acts on a best-effort basis; changes are logged on the <a href="/en/updates/">Updates</a> page. For the authoritative current text, always consult the primary source (ZATCA, Bureau of Experts, or boe.gov.sa).</p>

<h2 id="versioning">Versioning</h2>
<p>Each page carries a "<em>Consolidated as of</em>" date. That date is the last point at which the article's text was last checked against the official ZATCA source — not an edition number. If an amendment is published after that date, the page is updated on a best-effort basis with no guaranteed timeframe, and the <a href="/en/updates/">Updates</a> log records what changed, from which source, and on which date. The site does not reconstruct historical versions of superseded text; for that, consult the ZATCA archive or Umm Al-Qura Gazette directly.</p>

<h2>Disclaimers</h2>
<p><strong>Not legal or tax advice.</strong> Information here is for reference only. Always consult a KSA-licensed tax advisor or ZATCA directly for specific situations.</p>
<p><strong>Not current law.</strong> Although we track amendments, the official text at ZATCA or the Bureau of Experts is always authoritative.</p>
<p><strong>No affiliation.</strong> NizamLex has no affiliation with any government body, Big-4 firm, or law firm.</p>
"""
    else:
        title = "حول NizamLex"
        body = """
<h1>حول NizamLex</h1>
<p><strong>NizamLex</strong> هو مرجع مستقل للقانون الضريبي السعودي — الأنظمة واللوائح وقرارات الأمانة العامة للجان الضريبية (GSTC) — معروضة مادة بمادة بالعربية مع ترجمات إنجليزية، مع إحالات إلى قرارات اللجان ذات الصلة.</p>
<p>لا نرتبط بـ ZATCA أو GSTC أو هيئة الخبراء أو أي جهة حكومية سعودية. محتوانا مرجعي؛ لا شيء في هذا الموقع يشكل نصيحة قانونية أو ضريبية.</p>
<h2 id="methodology">المنهجية</h2>
<p><strong>المصادر.</strong> تستخرج النصوص العربية من منشورات ZATCA الرسمية بصيغة PDF. كل صفحة مادة والصفحة الكاملة للنظام تربط بوثيقة المصدر الأصلية على zatca.gov.sa.</p>
<p><strong>الاستخراج العربي.</strong> بدلاً من تحليل طبقات النص في PDF مباشرة (التي غالبًا ما تعيد ترتيب محتوى RTL)، نعرض كل صفحة كصورة ونحولها إلى نص باستخدام نماذج الرؤية. تُفحص المواد المستخرجة بمدققات BiDi آلية ومطابقة رقمية مقابل طبقة النص في PDF حيثما توفرت، دون مراجعة قانونية بشرية.</p>
<p><strong>الترجمات الإنجليزية.</strong> بمساعدة الذكاء الاصطناعي، وليست مراجعة من قبل محامٍ مرخص في المملكة العربية السعودية. النسخة العربية الرسمية تسود دائمًا في حالة التباين.</p>
<p><strong>قرارات GSTC.</strong> ننشر النص العربي الكامل حرفيًا لـ 543 قرارًا لـ GSTC في مادة ضريبة القيمة المضافة، استنادًا إلى استثناء المادة 4 ¶2 من نظام حقوق المؤلف السعودي الصادر بالمرسوم الملكي م/169 بتاريخ 14/08/1447هـ (وقد حلّ محلّ نظام حقوق المؤلف السابق م/41 لعام 1424هـ). تحمل كل صفحة رابط المجموعة الأصلية، وبصمة SHA256 للمصدر المؤرشف، ورقم القرار وتاريخه. تُعالج البيانات الشخصية عند المصدر وفق نظام حماية البيانات الشخصية (PDPL). تجري حاليًا إضافة ترجمة إنجليزية غير رسمية بالذكاء الاصطناعي. ويحتفظ الموقع بـ 154 قرارًا أقدم على هيئة ملخصات قصيرة (نسخ مختصرة، أقدم). محفزات التراجع موثقة في سياسة المشروع.</p>
<p><strong>التحديثات.</strong> نتابع التعديلات على الأنظمة المنشورة قدر الإمكان؛ تُسجَّل التغييرات في صفحة <a href="/ar/updates/">التحديثات</a>. للنص الرسمي النافذ، يُرجى دائمًا الرجوع إلى المصدر الأولي (هيئة الزكاة والضريبة والجمارك، هيئة الخبراء، أو boe.gov.sa).</p>
<h2 id="versioning">إصدارات النص</h2>
<p>تحمل كل صفحة تاريخ "<em>محدَّث حتى</em>". هذا التاريخ هو آخر نقطة جرى فيها التحقق من نص المادة مقابل المصدر الرسمي لـ ZATCA — وليس رقم إصدار. إذا صدر تعديل بعد هذا التاريخ، يتم تحديث الصفحة قدر الإمكان دون التزام بإطار زمني محدد، ويسجل سجل <a href="/ar/updates/">التحديثات</a> ما تغير ومن أي مصدر وفي أي تاريخ. لا يعيد الموقع بناء النسخ التاريخية للنصوص الملغاة؛ للرجوع إليها، انظر أرشيف ZATCA أو جريدة أم القرى مباشرة.</p>
<h2>إخلاءات المسؤولية</h2>
<p><strong>ليس نصيحة قانونية أو ضريبية.</strong> المعلومات هنا للمرجعية فقط. استشر دائمًا مستشارًا ضريبيًا مرخصًا في المملكة العربية السعودية أو ZATCA مباشرة.</p>
<p><strong>ليس النص الحالي للقانون.</strong> على الرغم من تتبعنا للتعديلات، النص الرسمي في ZATCA أو هيئة الخبراء هو المرجع المعتمد دائمًا.</p>
"""
    return (
        head(title, lang, path)
        + "</head>\n<body>\n"
        + masthead(lang, other_path)
        + '<div class="container">'
        + disclaimer(lang)
        + f'<article class="article-page">{body}</article>'
        + "</div>"
        + footer_html(lang)
        + "</body></html>\n"
    )


def render_updates(lang: str) -> str:
    path = f"/{lang}/updates/"
    other_path = f'/{"ar" if lang == "en" else "en"}/updates/'
    title = t(lang, "Updates & corrections", "التحديثات والتصحيحات")
    header_p = t(
        lang,
        "Public, reverse-chronological log of content updates and corrections. "
        "When we unpublish a page because its identity was wrong, or re-scrape "
        "an act, the entry lands here with specifics — no silent fixes.",
        "سجل عام بترتيب زمني عكسي لتحديثات المحتوى وتصحيحاته. "
        "عند سحب صفحة بسبب خطأ في الهوية أو إعادة سحب نص قانوني، "
        "نوثّق ذلك هنا بالتفاصيل — لا تصحيحات صامتة.",
    )
    entries = [
        (
            "2026-12-25",
            t(lang, "Income Tax Law, Article 2: note on the start date", "نظام ضريبة الدخل، المادة 2: ملاحظة عن تاريخ النفاذ"),
            t(
                lang,
                "Royal Decree M/153, which replaced Article 2(a), sets no start date. The page now explains why we use the date of "
                "publication, 3 July 2020, and says that the first tax year covered was not officially stated as far as we could find.",
                "لم يحدد المرسوم الملكي م/153، الذي استُبدلت به الفقرة (أ) من المادة 2، تاريخًا لنفاذه. وتوضح الصفحة الآن سبب اعتمادنا "
                "تاريخ النشر، وهو 3 يوليو 2020، وأننا لم نجد بيانًا رسميًا بأول سنة ضريبية يشملها التعديل.",
            ),
        ),
        (
            "2026-12-25",
            t(lang, "GCC VAT Agreement compared with the official gazette",
              "مقارنة الاتفاقية الموحدة لضريبة القيمة المضافة بالجريدة الرسمية"),
            t(
                lang,
                "We compared the Arabic text with Umm Al-Qura issue 4667 of 21 April 2017. The gazette prints 78 articles: "
                "Article 76 on annexes is missing, so Articles 77–79 are numbered 76–78 there. We keep the numbering of ZATCA's "
                "edition and added a note to these four articles.",
                "قارنّا النص العربي بالعدد 4667 من جريدة أم القرى الصادر في 21 أبريل 2017. وتضم النسخة المنشورة في الجريدة 78 مادة، إذ لم ترد "
                "فيها المادة 76 الخاصة بالملاحق، فجاءت المواد من 77 إلى 79 بالأرقام من 76 إلى 78. وأبقينا على ترقيم نسخة الهيئة "
                "وأضفنا ملاحظة إلى هذه المواد الأربع.",
            ),
        ),
        (
            "2026-12-25",
            t(lang, "Income Tax Law: Articles 2 and 66 brought up to date, whole text cleaned",
              "نظام ضريبة الدخل: تحديث المادتين 2 و66 وتنقيح النص كاملًا"),
            t(
                lang,
                "We compared all 69 articles with ZATCA's edition of October 2024. Two articles showed wording that had been replaced in 2020. Article 2(a) now carries the text of Royal Decree "
                "M/153, which excepts certain shares in listed resident companies, and Article 66(a) the text of Royal Decree M/52 on "
                "objections to the Authority's decisions. We also corrected the withholding rates list in Article 68, the formula "
                "in Article 70 and the date in Article 81, removed headings and footnotes that had slipped into Articles 19, 21, "
                "43, 67 and 81, and restored missing spaces. The page now states that Articles 44–55 were repealed. The number of the "
                "Transfer Pricing resolution, 6-1-19, was printed backwards in two acts.",
                "قارنّا المواد الـ69 جميعها بنسخة الهيئة الصادرة في أكتوبر 2024. وكانت مادتان تعرضان نصًا استُبدل في عام 2020. تعرض الفقرة (أ) من المادة 2 الآن نص المرسوم الملكي م/153 الذي يستثني "
                "حصصًا معينة في الشركات المقيمة المدرجة، والفقرة (أ) من المادة 66 نص المرسوم الملكي م/52 بشأن الاعتراض على قرارات "
                "الهيئة. وصححنا قائمة أسعار الاستقطاع في المادة 68 والمعادلة في المادة 70 والتاريخ في المادة 81، وحذفنا عناوين وحواشي "
                "تسربت إلى المواد 19 و21 و43 و67 و81، وأعدنا المسافات الناقصة. وتوضح الصفحة الآن أن المواد من 44 إلى 55 ملغاة. "
                "وكان رقم قرار تعليمات تسعير المعاملات (6-1-19) معكوسًا في نصين.",
            ),
        ),
        (
            "2026-12-25",
            t(lang, "Checked against the official gazette; VAT Law Article 49 corrected",
              "مراجعة على الجريدة الرسمية وتصحيح المادة 49 من نظام ضريبة القيمة المضافة"),
            t(
                lang,
                "We compared the first text of all 53 articles of the VAT Law with Umm Al-Qura issue 4681 of 28 July 2017. "
                "The earlier text of Article 49, in force until 9 January 2020, lacked one letter that is also missing on the "
                "Bureau of Experts page; it now follows the gazette. Article 10 of the VAT Implementing Regulations now mentions "
                "the period of up to 180 days given to tax groups registered before the 2025 changes.",
                "قارنّا النص الأول لمواد نظام ضريبة القيمة المضافة الـ53 بما نُشر في أم القرى، العدد 4681، بتاريخ 28 يوليو 2017. "
                "وكان النص السابق للمادة 49، النافذ حتى 9 يناير 2020، ينقصه حرف واحد سقط أيضًا من صفحة هيئة الخبراء، وأصبح الآن مطابقًا "
                "للجريدة الرسمية. وأضفنا إلى المادة 10 من اللائحة التنفيذية ملاحظة عن المهلة التي لا تتجاوز 180 يومًا والممنوحة "
                "للمجموعات الضريبية المسجلة قبل تعديلات 2025.",
            ),
        ),
        (
            "2026-12-25",
            t(lang, "VAT Implementing Regulations: every version since 2018",
              "اللائحة التنفيذية لضريبة القيمة المضافة: جميع النُّسخ منذ 2018"),
            t(
                lang,
                "You can now read the Regulations as of any date since 1 January 2018. We rebuilt the earlier texts of 46 "
                "articles from the before-and-after table in ZATCA's tenth edition and compared them with the text printed in Umm "
                "Al-Qura in 2017 and with the editions of June 2020, October 2020 and October 2021. Two changes were "
                "missing from ZATCA's table: Article 66(3)(b), changed in January 2018, and Article 15(1), rewritten in 2025. Earlier texts are in Arabic with a short English "
                "summary.",
                "يمكنكم الآن قراءة اللائحة كما كانت في أي تاريخ منذ 1 يناير 2018. أعدنا بناء النصوص السابقة لـ46 مادة من جدول "
                "«النص قبل التعديل وبعده» في النسخة العاشرة الصادرة عن الهيئة، وقارنّاها بالنص المنشور في أم القرى عام 2017 وبنُسخ "
                "يونيو 2020 وأكتوبر 2020 وأكتوبر 2021. ولم يرد في جدول "
                "الهيئة تعديلان: تعديل الفقرة 3(ب) من المادة 66 في يناير 2018، وتعديل الفقرة 1 من المادة 15 في عام 2025.",
            ),
        ),
        (
            "2026-12-25",
            t(lang, "E-Invoicing Resolution: two start dates corrected",
              "القرار الإداري للفوترة الإلكترونية: تصحيح تاريخي نفاذ"),
            t(
                lang,
                "The 2022 edition is in force from 1 July 2022 and the 2023 edition from 26 May 2023. We had shown "
                "24 June 2022 and 19 May 2023, the days of electronic publication. The new dates are those in the "
                "monthly reports of the Ministry of Justice. The text and the date of the 2021 edition, 28 May 2021, have "
                "not changed.",
                "نسخة 2022 نافذة منذ 1 يوليو 2022، ونسخة 2023 نافذة منذ 26 مايو 2023. وكنا نعرض تاريخي 24 يونيو 2022 و19 مايو "
                "2023، وهما تاريخا النشر الإلكتروني. والتاريخان الجديدان هما الواردان في التقارير الشهرية لوزارة العدل. ولم "
                "يتغير النص ولا تاريخ نسخة 2021، وهو 28 مايو 2021."),
        ),
        (
            "2026-12-24",
            t(lang, "Income tax, RETT, excise, zakat and committee rules: texts, names and dates corrected",
              "ضريبة الدخل والتصرفات العقارية والانتقائية والزكاة وقواعد اللجان: تصحيح النصوص والأسماء والتواريخ"),
            t(
                lang,
                "Income Tax Law, Article 77: the Arabic text of item (b)(1) had a negation in the wrong place, which "
                "reversed its meaning. It is fixed. RETT Law and Regulations: in force since 10 April 2025; our pages gave "
                "4 October 2020. In the RETT Law the list numbers 2 and 7 were missing. Excise Tax Law: Articles 25 and 27 "
                "now show their earlier texts, and the other 28 articles are dated 11 June 2017, when the Law took effect. "
                "Zakat Decree M/40: the date is 23 March 1985, not 1951. Two documents had the wrong names. They are the "
                "Working Rules of the Zakat, Tax and Customs Committees, in force since 27 October 2023, and the Rules of "
                "the Zakat, Tax and Customs Settlement Committees, in force since 24 May 2024. The Arabic text of the "
                "second one also had reading errors and lacked one definition in Article 1.",
                "نظام ضريبة الدخل، المادة 77: كان النفي في البند (ب/1) من النص العربي في غير موضعه مما عكس المعنى، وقد صُحّح. "
                "نظام ضريبة التصرفات العقارية ولائحته: نافذان منذ 10 أبريل 2025، وكانت صفحاتنا تذكر 4 أكتوبر 2020، وكان الرقمان 2 "
                "و7 ساقطين من ترقيم فقرات النظام. نظام الضريبة الانتقائية: تعرض المادتان 25 و27 الآن نصيهما السابقين، وتاريخ بقية "
                "المواد الـ28 هو 11 يونيو 2017، تاريخ نفاذ النظام. مرسوم الزكاة م/40: تاريخه 23 مارس 1985 وليس 1951. وكان اسما "
                "وثيقتين خاطئين، وهما: قواعد عمل اللجان الزكوية والضريبية والجمركية، النافذة منذ 27 أكتوبر 2023، وقواعد وإجراءات "
                "عمل لجان تسوية الخلافات والمنازعات الزكوية والضريبية والجمركية، النافذة منذ 24 مايو 2024. كما كانت في النص العربي "
                "للوثيقة الثانية أخطاء قراءة، وسقط منه تعريف في المادة 1."),
        ),
        (
            "2026-12-24",
            t(lang, "E-Invoicing Resolution: all three editions with dates",
              "القرار الإداري للفوترة الإلكترونية: النسخ الثلاث وتواريخها"),
            t(
                lang,
                "The Resolution page now lists the 2021, 2022 and 2023 editions and shows the text on any date. Clauses 1 "
                "and 3 and Annex 1 changed on 24 June 2022, Annex 2 changed on that day and on 19 May 2023; the other seven "
                "clauses have not changed since 28 May 2021. Correction: second lines of the headings of Clauses 3, 4 and 5 "
                "stood inside the text, and the English tables in Annexes 1 and 2 did not show clearly from which date each "
                "row applies. Both are fixed.",
                "تعرض صفحة القرار الآن نسخ 2021 و2022 و2023 والنص النافذ في أي تاريخ. تغيّر البندان 1 و3 والملحق 1 في 24 يونيو "
                "2022، وتغيّر الملحق 2 في اليوم نفسه وفي 19 مايو 2023، ولم تتغير البنود السبعة الأخرى منذ 28 مايو 2021. تصحيح: كانت "
                "بقية عناوين البنود 3 و4 و5 مدرجة داخل النص، ولم تكن جداول الملحقين بالإنجليزية توضح تاريخ تطبيق كل صف."),
        ),
        (
            "2026-12-24",
            t(lang, "VAT Law: read the text as of any date", "نظام ضريبة القيمة المضافة: عرض النص في أي تاريخ"),
            t(
                lang,
                "The full VAT Law page now has a date field. Pick a date and it shows the Law as it stood then. Only "
                "Articles 2 and 49 have changed since 1 January 2018; their pages now show the earlier Arabic text, "
                "an English summary and the dates.",
                "تتضمن صفحة النظام الكاملة الآن حقلًا للتاريخ يعرض النظام كما كان في اليوم المختار. لم تتغير منذ 1 يناير "
                "2018 إلا المادتان 2 و49، وتعرض صفحتاهما الآن النص السابق وتواريخ النفاذ."),
        ),
        (
            "2026-12-24",
            t(lang, "GCC VAT Agreement, VAT Law and e-invoicing: notices, dates and text corrected",
              "الاتفاقية الموحدة ونظام ضريبة القيمة المضافة والفوترة الإلكترونية: تصحيح التنبيهات والتواريخ والنصوص"),
            t(
                lang,
                "GCC VAT Agreement: Articles 12, 13, 25, 64 and 71 now say that Saudi Arabia approved amendments to "
                "them in 2026 (Royal Decree M/280). Our notice had said that amendment history did not apply. The "
                "text shown is still the original. VAT Law: every article page gave 1 July 2020 as its date. Only "
                "Article 2 changed then; Article 49 changed on 10 January 2020 and the other 51 articles have not "
                "changed since 1 January 2018. We compared all 53 Arabic texts with the Bureau of Experts and ZATCA "
                "texts and corrected wrong words in Articles 3, 15, 22 and 48, and removed chapter headings and "
                "footnote marks left at the end of some articles. E-Invoicing Resolution: the text is the May 2023 "
                "version; our pages gave other dates.",
                "الاتفاقية الموحدة: توضح صفحات المواد 12 و13 و25 و64 و71 الآن أن المملكة وافقت على تعديلها في عام 2026 "
                "(المرسوم الملكي م/280)، وكان تنبيهنا السابق يذكر أن سجل التعديلات لا ينطبق. ولا يزال النص المعروض هو النص "
                "الأصلي. نظام ضريبة القيمة المضافة: كانت جميع صفحات المواد تذكر تاريخ 1 يوليو 2020، بينما لم تتغير في ذلك "
                "التاريخ إلا المادة 2، وتغيرت المادة 49 في 10 يناير 2020، ولم تتغير المواد الـ51 الأخرى منذ 1 يناير 2018. وقارنا "
                "النصوص العربية للمواد الـ53 بنصي هيئة الخبراء وهيئة الزكاة والضريبة والجمارك، وصححنا كلمات خاطئة في المواد 3 "
                "و15 و22 و48، وحذفنا عناوين فصول وعلامات حواشٍ بقيت في نهاية بعض المواد. القرار الإداري للفوترة الإلكترونية: "
                "النص المعروض هو نسخة مايو 2023، وكانت صفحاتنا تذكر تواريخ أخرى."),
        ),
        (
            "2026-12-24",
            t(lang, "VAT Implementing Regulations: outdated text replaced",
              "اللائحة التنفيذية لنظام ضريبة القيمة المضافة: استبدال نص قديم"),
            t(
                lang,
                "Our pages said the text reflected the 2024 amendments, but about 40 of the 82 articles differed from the "
                "current text, mostly because they still showed the October 2021 version, and the Arabic text of "
                "Article 32 was missing. All 82 articles now follow the tenth edition "
                "published by ZATCA (April 2025), which includes the amendments up to Board Resolution No. 01-06-24 of "
                "19 November 2024 (published and generally effective 18 April 2025; "
                "Article 47(3) applies from 1 January 2026, and existing VAT groups had until 15 October 2025). The largest changes are in Articles 17, 32, 47, 53, 70 and 73. The "
                "English is a new machine translation of the current Arabic. If you relied on these pages before this "
                "date, please check the article again. The amendment extracts under the articles were hidden: they had "
                "no resolution numbers or dates and contained recognition errors. They will return once verified.",
                "ذكرت صفحاتنا أن النص يعكس تعديلات عام 2024، غير أن نحو 40 مادة من أصل 82 كانت تختلف عن النص الحالي، وأغلبها لأنها كانت تعرض نص أكتوبر 2021، وكان النص "
                "العربي للمادة 32 غير موجود. تعرض المواد الـ82 جميعها الآن نص النسخة العاشرة الصادرة عن هيئة الزكاة "
                "والضريبة والجمارك (أبريل 2025)، وهي تشمل التعديلات حتى قرار مجلس الإدارة رقم (01-06-24) بتاريخ 19 "
                "نوفمبر 2024 (نُشر وبدأ سريانه عمومًا في 18 أبريل 2025، وتسري الفقرة 3 من المادة 47 "
                "اعتبارًا من 1 يناير 2026، ومُنحت المجموعات الضريبية القائمة مهلة حتى 15 أكتوبر 2025). وأكبر التغييرات في المواد 17 و32 و47 و53 و70 و73. أما النص الإنجليزي فهو ترجمة "
                "آلية جديدة للنص العربي الحالي. إذا اعتمدت على هذه الصفحات قبل هذا التاريخ فيُرجى مراجعة المادة من جديد. "
                "وأخفينا مقتطفات التعديلات أسفل المواد لأنها كانت بلا أرقام قرارات أو تواريخ وتضمنت أخطاء في التعرف على "
                "النص، وستعود بعد التحقق منها."),
        ),
        (
            "2026-12-24",
            t(lang, "Amendment notices corrected on the VAT Law and other acts",
              "تصحيح بيانات التعديلات في نظام ضريبة القيمة المضافة وأنظمة أخرى"),
            t(
                lang,
                "The notice on VAT Law pages named Royal Decree M/26 (2024) as an amendment. We found no source for "
                "that and removed it. The consolidated ZATCA text and the Bureau of Experts list two amendments: "
                "Royal Decree M/52 (Article 49) and Royal Order A/638 (Article 2, standard rate from 5% to 15%). "
                "Separately, pages of 14 acts, including the Income Tax Law and the Excise Tax Law, said that no "
                "later amendments were known. That was wrong for at least those two laws, so the notice now says the "
                "list is being verified. The text of the articles has not changed.",
                "ذكر البيان الظاهر في صفحات نظام ضريبة القيمة المضافة المرسوم الملكي م/26 (2024) بوصفه تعديلًا للنظام. "
                "لم نجد مصدرًا يؤيد ذلك فحذفناه. ويبيّن النص الموحَّد لدى هيئة الزكاة والضريبة والجمارك وموقع هيئة الخبراء "
                "تعديلين: المرسوم الملكي م/52 (المادة 49) والأمر الملكي أ/638 (المادة 2، رفع النسبة الأساسية من 5% إلى 15%). "
                "كما ذكرت صفحات 14 وثيقة، منها نظام ضريبة الدخل ونظام الضريبة الانتقائية، أنه لا توجد تعديلات لاحقة معلومة، "
                "وهذا غير صحيح بالنسبة إلى هذين النظامين على الأقل، لذا يوضح البيان الآن أن القائمة قيد التحقق. "
                "لم يتغير نص المواد."),
        ),
        (
            "2026-12-23",
            t(lang, "Three commercial Laws restored after a Wave 2 mislabel incident",
              "استعادة ثلاثة أنظمة تجارية بعد حادثة خطأ في الهوية في الموجة الثانية"),
            t(
                lang,
                "On 2026-12-22 an automated scraper picked three wrong texts from the Bureau of Experts search "
                "because it trusted the first hit without checking identity: the Arbitration Implementing Regulation "
                "was served as the M/34 Law, the 1931 Ottoman-era Commercial Code was served as the M/93 Law, and "
                "the Bankruptcy Implementing Regulation was served as the M/50 Law. The error was identified on "
                "2026-12-23 while preparing the English translation layer for the Bankruptcy pages — the official "
                "English PDF had 231 articles while our rendering had 98, exposing the identity mismatch. "
                "All three paths were unpublished the same day. The real Laws were re-scraped from pinned BOE viewer "
                "GUIDs after a fresh search, validated through a new fail-closed ingest sanity gate, and republished: "
                "<a href=\"/en/sa/arbitration/law/\">Arbitration Law M/34</a> (58 articles), "
                "<a href=\"/en/sa/bankruptcy/law/\">Bankruptcy Law M/50</a> (231 articles), "
                "<a href=\"/en/sa/commercial-court/law/\">Law of Commercial Courts M/93</a> (94 articles). "
                "The 1931 Code stays unpublished until we build a separate historical/repealed status model.",
                "في 2026-12-22 اختار أداة سحب آلي ثلاثة نصوص خاطئة من بحث هيئة الخبراء لأنها اعتمدت على أول نتيجة "
                "دون التحقق من الهوية: نُشرت اللائحة التنفيذية لنظام التحكيم على أنها نظام م/34، ونظام المحكمة التجارية 1931 "
                "على أنه نظام م/93، واللائحة التنفيذية لنظام الإفلاس على أنها نظام م/50. تم اكتشاف الخطأ في 2026-12-23 "
                "أثناء إعداد طبقة الترجمة الإنجليزية لصفحات الإفلاس — كان ملف PDF الإنجليزي الرسمي يحتوي على 231 مادة "
                "بينما كان عرضنا يحتوي على 98. تم سحب الصفحات الثلاث في اليوم نفسه. "
                "أُعيد سحب النصوص الصحيحة من هيئة الخبراء بمعرفات عارض مثبّتة بعد بحث جديد، وتم التحقق منها عبر بوّابة "
                "سلامة الإدخال الجديدة، ثم أُعيد نشرها."),
        ),
        (
            "2026-12-23",
            t(lang, "Copyright-law citation updated to Royal Decree M/169 Art 4 ¶2",
              "تحديث الاستناد النظامي إلى المرسوم الملكي م/169 المادة الرابعة، الفقرة الثانية"),
            t(
                lang,
                "The GSTC decisions republication policy page previously cited the repealed M/41 (2003) copyright law "
                "as its legal basis, with the exclusion-clause article number unverified. The new governing instrument "
                "is Royal Decree M/169 of 14/08/1447 AH (in force since 12 Aug 2026). The operative clause is Article 4 "
                "Paragraph 2, which explicitly covers &quot;decisions and orders issued by administrative and "
                "quasi-judicial committees&quot; — this names GSTC rulings outright, stronger than the M/41 wording. "
                "The verbatim Arabic text is pinned by SHA-256 in our data registry so any change to the citation "
                "flows through a single file, not sitewide search-and-replace. "
                "<a href=\"https://www.uqn.gov.sa/details?p=28845\">Umm Al-Qura primary source</a>.",
                "كانت صفحة سياسة إعادة نشر قرارات اللجان الضريبية تستند إلى قانون حقوق المؤلف الملغى م/41 (2003)، "
                "دون التحقق من رقم المادة الاستثنائية. الأداة النظامية الحاكمة الآن هي المرسوم الملكي م/169 "
                "بتاريخ 1447/08/14هـ (نافذ منذ 12 أغسطس 2026). البند التشغيلي هو المادة الرابعة، الفقرة الثانية، "
                "والتي تغطي صراحةً &quot;القرارات والأوامر الصادرة من اللجان الإدارية وشبه القضائية&quot;."),
        ),
        (
            "2026-12-23",
            t(lang, "Ingest sanity gate shipped",
              "نشر بوّابة سلامة الإدخال"),
            t(
                lang,
                "A fail-closed validator now stands between any new Bureau-of-Experts-sourced act and publish. "
                "Every candidate must match a single-source-of-truth entry in <code>data/acts_registry.yaml</code>: "
                "royal decree number, Hijri year, Arabic name hints, expected article count ±tolerance, "
                "pinned viewer GUID, and inferred-type (Law / Implementing Regulation / historical). "
                "The gate blocked zero shipments so far — the three post-incident restorations passed it. "
                "No bypass flag, by design.",
                "تم إضافة أداة تحقق تعمل بمبدأ الفشل الآمن قبل نشر أي نظام جديد مصدره هيئة الخبراء. "
                "يجب أن يطابق كل نص مرشَّح إدخالاً واحداً مرجعياً في ملف السجل: رقم المرسوم الملكي، السنة الهجرية، "
                "علامات الاسم العربي، العدد المتوقع للمواد مع هامش التفاوت، معرّف العارض المثبَّت، والنوع المستنتَج."),
        ),
        (
            "2026-12-23",
            t(lang, "Personal Data Protection Law — English layer complete",
              "نظام حماية البيانات الشخصية — اكتمال الطبقة الإنجليزية"),
            t(
                lang,
                "All 43 PDPL (M/19) articles now carry the official Bureau of Experts / SDAIA English translation, "
                "pulled from the SDAIA &quot;Personal Data English V2 (reviewed April 2023)&quot; PDF with per-article "
                "provenance metadata. The machine-translation placeholder is removed.",
                "جميع مواد نظام حماية البيانات الشخصية (م/19) البالغ عددها 43 مادة تحمل الآن الترجمة الإنجليزية "
                "الرسمية الصادرة عن هيئة الخبراء / سدايا."),
        ),
        (
            "2026-12-22",
            t(lang, "Labor Law and nine additional acts added",
              "إضافة نظام العمل وتسعة أنظمة أخرى"),
            t(
                lang,
                "Labor Law M/51 (243 articles, consolidated through 2024) joined the corpus with per-article "
                "amendment history and 83 Royal Decree gazette-scan galleries. Phase 2B added eight further acts "
                "(VAT IR, CIT Law + IR, TP Bylaws, Excise Law + IR, Zakat Decree + IR; 481 articles total).",
                "انضم نظام العمل م/51 (243 مادة، موحَّدة حتى 2024) إلى المجموعة مع تاريخ تعديل لكل مادة. "
                "أضافت الموجة الثانية ب ثمانية أنظمة أخرى بإجمالي 481 مادة."),
        ),
        (
            "2026-12-21",
            t(lang, "GSTC decisions flipped to verbatim full-text",
              "تحويل قرارات اللجان الضريبية إلى النص الكامل الحرفي"),
            t(
                lang,
                "543 verified GSTC VAT decisions now carry the full verbatim Arabic text instead of short summaries, "
                "with a per-page machine-translated English layer, PDPL redaction at source, and SHA-256 tamper-evidence "
                "on the archived compendium PDF. 154 earlier decisions are retained in short-summary form.",
                "543 قراراً معتمداً للجان ضريبة القيمة المضافة تحمل الآن النص العربي الكامل الحرفي بدلاً من الملخصات، "
                "مع طبقة إنجليزية مترجمة آلياً لكل صفحة، ومعالجة بيانات شخصية عند المصدر، وتجزئة SHA-256 ضد العبث."),
        ),
        (
            "2026-12-20",
            t(lang, "Launch — VAT Law M/113 published",
              "الإطلاق — نشر نظام ضريبة القيمة المضافة م/113"),
            t(
                lang,
                "VAT Law (Royal Decree M/113) published — 53 articles with English translations, 213 related GSTC "
                "decision references. Arabic extracted from ZATCA official PDF via vision transcription; checked "
                "with automated BiDi linters and pdftotext numeric-diff.",
                "تم نشر نظام ضريبة القيمة المضافة (م/113) — 53 مادة مع الترجمات الإنجليزية، 213 إشارة إلى قرارات GSTC."),
        ),
    ]
    body = []
    for date, heading, entry in entries:
        body.append(
            f'<section class="update-entry">'
            f'<h2>{esc(date)} — {esc(heading)}</h2>'
            f'<p>{entry}</p>'
            f'</section>'
        )
    return (
        head(title, lang, path)
        + "</head>\n<body>\n"
        + masthead(lang, other_path)
        + '<div class="container">'
        + disclaimer(lang)
        + '<article class="article-page">'
        + f"<h1>{esc(title)}</h1>"
        + f"<p>{esc(header_p)}</p>"
        + "\n".join(body)
        + "</article></div>"
        + footer_html(lang)
        + "</body></html>\n"
    )




# ============================================================
# NZML-079 step 5b: Hijri calendar + unified amendment-history
# (shared by phase1_vat, phase2a, boe_consolidated renderers)
# ============================================================


def _article_history_html(article: dict, act: dict, lang: str) -> str:
    """NZML-050 point-in-time: a compact chronological timeline of every state
    the article has been in — from original enactment through each amendment
    to current — with Hijri + Gregorian dates and a note that the "current" text
    shown above is the latest consolidated state.

    W0.1 unified shape: each amendment carries a `source_kind` discriminator
    ("boe_popup" | "zatca_diff" | "manual_registry") and a `kind` ("amendment"
    | "repeal"). When absent we default to ("boe_popup", "amendment") so pre-W0
    data keeps rendering identically. The non-BOE kinds are dispatched to
    separate renderers below because their legal-evidence shape differs.
    """
    amendments = article.get("amendments") or []
    if not amendments:
        return ""
    # Split by source_kind; only "boe_popup" has the Royal-Decree timeline we
    # can anchor to Hijri dates. The other kinds render as flat "change-record"
    # lists with an explicit "not a Royal-Decree timeline" disclaimer.
    boe_pop = [a for a in amendments if (a.get("source_kind") or "boe_popup") == "boe_popup"]
    zatca_diff = [a for a in amendments if a.get("source_kind") == "zatca_diff"]
    manual = [a for a in amendments if a.get("source_kind") == "manual_registry"]
    blocks = []
    if boe_pop:
        blocks.append(_boe_popup_history_block(boe_pop, act, lang))
    if zatca_diff:
        blocks.append(_zatca_diff_history_block(zatca_diff, lang))
    if manual:
        blocks.append(_manual_registry_history_block(manual, lang))
    return "".join(blocks)


def _boe_popup_history_block(amendments: list[dict], act: dict, lang: str) -> str:
    """Original NZML-050 timeline — only valid for amendments sourced from the
    BOE popup (we have decree + Hijri date + text + viewer PDF)."""
    heading = t(lang, "Point-in-time history", "تسلسل حالات المادة")

    # Starting state: act's original enactment. The decree label is omitted
    # rather than defaulted when the caller didn't supply one (Phase 1/2A acts
    # may ship without a Royal-Decree reference at the render boundary).
    act_decree = act.get("royal_decree") or ""
    original_hijri = act.get("decree_date_hijri") or ""
    original_greg = hijri_to_gregorian(original_hijri)

    # Chronologically sort amendments by effective_date_hijri (fallback decree_date)
    def _sort_key(am):
        d = am.get("effective_date_hijri") or am.get("decree_date_hijri") or ""
        try:
            y, m, dd = (int(x) for x in d.split("/"))
            return (y, m, dd)
        except Exception:
            return (0, 0, 0)

    sorted_amends = sorted(amendments, key=_sort_key)

    rows = []
    # First row: original enactment
    if act_decree:
        orig_label = t(lang, f"Original text — {act_decree}", f"النص الأصلي — {esc(act_decree)}")
    else:
        orig_label = t(lang, "Original text", "النص الأصلي")
    orig_meta = ""
    if original_hijri:
        g = f" ({esc(original_greg)})" if original_greg else ""
        orig_meta = f'<span class="tl-date"><code>{esc(original_hijri)}H</code>{g}</span>'
    rows.append(
        f'<li class="tl-row tl-original">'
        f'<span class="tl-marker">●</span>'
        f'<div class="tl-body"><div class="tl-head">{orig_label}</div>{orig_meta}</div>'
        f'</li>'
    )

    # One row per amendment
    for i, am in enumerate(sorted_amends, 1):
        decree = esc(normalize_decree(am.get("decree") or "", lang))
        eff = am.get("effective_date_hijri")
        iss = am.get("decree_date_hijri")
        shown = eff or iss
        shown_greg = hijri_to_gregorian(shown) if shown else ""
        when_label = t(lang, "effective", "نافذ") if eff else t(lang, "issued", "صدر")
        meta_html = ""
        if shown:
            g = f" ({esc(shown_greg)})" if shown_greg else ""
            meta_html = f'<span class="tl-date">{when_label}: <code>{esc(shown)}H</code>{g}</span>'
        is_repeal = (am.get("kind") == "repeal")
        if is_repeal:
            label = t(lang, f"Repealed by {decree}", f"أُلغيت بـ {decree}")
            marker = "✕"
            row_cls = "tl-row tl-repealed"
        else:
            label = t(lang, f"Amended by {decree}", f"عُدِّلت بـ {decree}")
            marker = "◆"
            row_cls = "tl-row tl-amended"
        rows.append(
            f'<li class="{row_cls}">'
            f'<span class="tl-marker">{marker}</span>'
            f'<div class="tl-body"><div class="tl-head">{label}</div>{meta_html}</div>'
            f'</li>'
        )

    # Final row: current consolidated state
    # Neutral label — BOE's body_ar is empirically as-enacted on several
    # acts (Labor Art 75 pre-M/46, PDPL Art 5 pre-M/148) with amendments
    # represented only via popups. Promising "consolidated" is inaccurate
    # until the point-in-time pipeline lands per NZML-074 master plan.
    current_label = t(
        lang,
        "Text shown above + amendments listed above",
        "النص المعروض أعلاه + التعديلات المدرجة أعلاه",
    )
    rows.append(
        f'<li class="tl-row tl-current">'
        f'<span class="tl-marker">★</span>'
        f'<div class="tl-body"><div class="tl-head">{current_label}</div></div>'
        f'</li>'
    )

    note = t(
        lang,
        "Pre-amendment historical texts are archived in the original Royal Decrees (linked below in Amendments). Umm Al-Qura gazette is the primary source for any historical reconstruction.",
        "النصوص التاريخية قبل كل تعديل محفوظة في المراسيم الملكية الأصلية (روابطها في قسم التعديلات أدناه). الجريدة الرسمية «أم القرى» هي المصدر الأساسي لأي إعادة بناء للنص التاريخي.",
    )
    return (
        f'<section class="pit-history" id="history" aria-label="{heading}">'
        f'<h3>{heading}</h3>'
        f'<ul class="pit-timeline">{"".join(rows)}</ul>'
        f'<p class="pit-note">{note}</p>'
        f'</section>'
    )


def _zatca_diff_history_block(amendments: list[dict], lang: str) -> str:
    """Flat change-record list for ZATCA-consolidated-edition before/after diffs
    (VAT IR, 2017→2025 ZATCA republished editions).

    Fable+Neon round 2 converged: these entries do NOT have Royal-Decree
    identifiers or effective dates we can anchor in Hijri time, so we MUST
    NOT render them as a chronological timeline. Label them "edition
    comparison" / "change record", not "amendments", and disclaim the gap.
    """
    heading = t(lang, "Edition change records", "سجلات التغيير بين الإصدارات")
    note = t(
        lang,
        "Textual comparisons extracted from ZATCA's consolidated-edition PDFs. "
        "The issuing Board Resolution identifier and effective date are not "
        "yet verified against the primary source — these are edition-level "
        "diffs, not a Royal-Decree timeline.",
        "مقارنات نصية مستخرجة من إصدارات هيئة الزكاة والضريبة والجمارك "
        "الموحَّدة (PDF). لم يُتحقَّق بعد من رقم قرار مجلس الإدارة المُصدِر "
        "ولا من تاريخ النفاذ من المصدر الأساسي — هذه فروقات بين إصدارات، "
        "وليست تسلسلاً زمنياً للمراسيم الملكية.",
    )
    rows = []
    for i, am in enumerate(amendments, 1):
        page_start = am.get("page_start")
        page_end = am.get("page_end")
        page_meta = ""
        if page_start:
            prange = f"pp. {page_start}" + (f"–{page_end}" if page_end and page_end != page_start else "")
            page_meta = f'<span class="cr-page">{esc(prange)}</span>'
        decision_hint = esc(am.get("decision_id") or am.get("source_note") or "")
        before = esc(am.get("before_ar") or "")
        after = esc(am.get("after_ar") or am.get("text_ar") or "")
        before_html = (
            f'<div class="cr-before" lang="ar" dir="rtl" translate="no"><em>{t(lang, "Before", "قبل")}:</em> {before}</div>'
            if before else ""
        )
        after_html = (
            f'<div class="cr-after" lang="ar" dir="rtl" translate="no"><em>{t(lang, "After", "بعد")}:</em> {after}</div>'
            if after else ""
        )
        hint_html = f'<p class="cr-hint">{decision_hint}</p>' if decision_hint else ""
        rows.append(
            f'<li class="cr-row">'
            f'<div class="cr-head"><span class="cr-marker">⇆</span>'
            f'<span class="cr-label">{t(lang, f"Change {i}", f"تغيير {i}")}</span>'
            f"{page_meta}</div>"
            f"{before_html}{after_html}{hint_html}"
            "</li>"
        )
    return (
        f'<section class="pit-history edition-diffs" id="history" aria-label="{heading}">'
        f"<h3>{heading}</h3>"
        f'<ul class="change-records">{"".join(rows)}</ul>'
        f'<p class="pit-note">{note}</p>'
        "</section>"
    )


def _manual_registry_history_block(amendments: list[dict], lang: str) -> str:
    """Flat list from a hand-curated YAML registry (Wave 4 ZATCA-only acts:
    E-invoicing, TP Bylaws, GSTC Rules). Each record carries a decision ID,
    Hijri date, source URL and summary, but no popup Arabic text."""
    heading = t(lang, "Change records", "سجل التغييرات")
    note = t(
        lang,
        "Compiled from ZATCA / GSTC / MOJ decision indices. Each entry links "
        "to its issuing resolution.",
        "مجمَّع من فهارس قرارات هيئة الزكاة والضريبة والجمارك وهيئة فض "
        "المنازعات الضريبية ووزارة العدل. كل مدخل مرتبط بالقرار المُصدِر.",
    )
    rows = []
    for am in amendments:
        decision_id = esc(am.get("decision_id") or "")
        d_hijri = esc(am.get("date_hijri") or "")
        d_greg = esc(am.get("date_gregorian") or "")
        summary = esc(am.get("summary") or am.get("text_ar") or "")
        src = am.get("source_url") or ""
        link = f' <a class="cr-src" href="{esc(src)}" rel="noopener">{t(lang, "Source", "المصدر")}</a>' if src else ""
        meta_bits = []
        if decision_id:
            meta_bits.append(f'<code>{decision_id}</code>')
        if d_hijri:
            g = f" ({d_greg})" if d_greg else ""
            meta_bits.append(f'<span class="cr-date">{d_hijri}H{g}</span>')
        meta_line = (
            '<p class="cr-meta">' + '<span class="dot">·</span>'.join(meta_bits) + f"{link}</p>"
            if meta_bits else (f'<p class="cr-meta">{link}</p>' if link else "")
        )
        rows.append(
            f'<li class="cr-row">'
            f"{meta_line}"
            f'<p class="cr-summary">{summary}</p>'
            "</li>"
        )
    return (
        f'<section class="pit-history manual-registry" id="history" aria-label="{heading}">'
        f"<h3>{heading}</h3>"
        f'<ul class="change-records">{"".join(rows)}</ul>'
        f'<p class="pit-note">{note}</p>'
        "</section>"
    )


def hijri_to_gregorian(hijri_date: str) -> str:
    """Convert a Hijri date "YYYY/MM/DD" to Gregorian "YYYY-MM-DD" (approximation).

    Uses the standard Umm al-Qura linear approximation (±1-2 days). Good enough
    to help a non-Arabic reader place an amendment in Gregorian time; the Hijri
    original remains the authoritative representation.
    """
    try:
        y, m, d = (int(x) for x in hijri_date.split("/"))
    except Exception:
        return ""
    # Convert Hijri date to Julian day (Umm al-Qura linear formula)
    # jd = int((11 * y + 3) / 30) + 354 * y + 30 * m - int((m - 1) / 2) + d + 1948440 - 385
    try:
        jd = (
            int((11 * y + 3) / 30)
            + 354 * y
            + 30 * m
            - int((m - 1) / 2)
            + d
            + 1948440
            - 385
        )
        # Julian day → Gregorian
        l = jd + 68569
        n = (4 * l) // 146097
        l = l - (146097 * n + 3) // 4
        i = (4000 * (l + 1)) // 1461001
        l = l - (1461 * i) // 4 + 31
        j = (80 * l) // 2447
        gd = l - (2447 * j) // 80
        l = j // 11
        gm = j + 2 - 12 * l
        gy = 100 * (n - 49) + i + l
        return f"{gy:04d}-{gm:02d}-{gd:02d}"
    except Exception:
        return ""




# ============================================================
# NZML-079 step 5c: filesystem writers (write + twin writers)
# (shared across all renderers; main() orchestration uses these)
# ============================================================


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


# --- NZML-065 b.4: sibling .json/.md twins ----------------------------------
# One canonical bilingual twin pair per logical article/decision, stored
# under the EN tree. Both EN and AR HTML pages point to the SAME EN-tree
# twin URLs via <link rel="alternate">. Twin paths derive from the
# directory-style HTML path: `.../article-77/` → `.../article-77.json`
# and `.../article-77.md` (sibling to the directory, Fable+Neon converged
# on the sibling convention — `curl $URL.md` is the dominant AI-agent
# pattern). Content-Type is auto-served by Cloudflare Pages
# (application/json and text/markdown; charset=utf-8); verified with a
# probe deploy before b.4 implementation.
import hashlib as _hashlib
import unicodedata as _unicodedata


def _ar_body_sha256(body_ar: str) -> str:
    """Canonicalise Arabic body for hashing: NFC + strip whitespace.
    Recipe: `sha256(utf8(nfc(strip(body_ar))))`. Published in /llms.txt
    so agents can independently verify."""
    nfc = _unicodedata.normalize("NFC", body_ar or "").strip()
    return _hashlib.sha256(nfc.encode("utf-8")).hexdigest()


def _twin_disk_paths(en_lang_path: str) -> tuple[Path, Path]:
    """Convert an EN-tree HTML path (e.g. '/en/sa/labor/law/article-77/')
    into (json_file, md_file) under SITE."""
    rel = en_lang_path.strip("/")
    return SITE / f"{rel}.json", SITE / f"{rel}.md"


def version_md_lines(versions: list[dict]) -> list[str]:
    """Markdown for the `versions` list of a twin; the current text is not repeated."""
    lines = []
    for v in versions:
        period = f"since {v['in_force_from']}" if v["is_current"] else f"{v['in_force_from']} to {v['in_force_to']}"
        lines.append(f"- In force {period}: {'current text' if v['is_current'] else 'earlier text'}, {v['instrument_en']}")
    lines.append("")
    for v in versions:
        if v["is_current"]:
            continue
        lines += [f"**Arabic text in force {v['in_force_from']} to {v['in_force_to']}**", "", v["body_ar"], ""]
        lines += [text + "\n" for text in (v.get("summary_en"), v.get("note_en")) if text]
    return lines


def write_article_twins(
    *,
    en_lang_path: str,
    act_id: str,
    act_name_en: str,
    act_name_ar: str,
    royal_decree: str,
    decree_hijri: str,
    article_number,
    title_ar: str,
    title_en: str,
    body_ar: str,
    body_en: str,
    body_en_source: dict | None,
    amendments: list | None,
    snapshot_date: str,
    legislation_identifier: str,
    group: str,
    slug: str,
    edition: dict | None = None,
    text_status: str | None = None,
    versions: list[dict] | None = None,
) -> None:
    """Write `.json` + `.md` bilingual twins for one logical article."""
    json_path, md_path = _twin_disk_paths(en_lang_path)
    canonical_url = f"{BASE_URL}{en_lang_path}"
    primary = boe_viewer_url(act_id) or ""
    sha = _ar_body_sha256(body_ar)
    # Acts without a Royal Decree cite the enacting instrument when it is on record, or nothing (NZML-101).
    issued_by = f"Royal Decree No. {royal_decree} of {decree_hijri}H" if royal_decree else \
        versions[-1]["instrument_en"] if versions else ""
    citation = f"{act_name_en}{f' ({issued_by})' if issued_by else ''}, Art. {article_number} — {canonical_url}"
    if edition:  # issued by Board resolutions, not by Royal Decree; extracts stay hidden until verified
        citation = f"{act_name_en} ({edition['en']}), Art. {article_number} — {canonical_url}"
        primary = get_source_info(act_id).get("pdf_source_url") or ""
        amendments = None
    rec = {
        "schema_version": "1.0",
        "url": canonical_url,
        "legislation_identifier": legislation_identifier,
        "act_id": act_id,
        "act_name_en": act_name_en,
        "act_name_ar": act_name_ar,
        "royal_decree": royal_decree,
        "decree_date_hijri": decree_hijri,
        "article_number": article_number,
        "title_ar": title_ar or "",
        "title_en": title_en or "",
        "body_ar": body_ar or "",
        "body_en": body_en or "",
        "body_en_source": body_en_source or None,
        "amendments": amendments or [],
        **({"versions": versions} if versions else {}),
        "legal_force": "InForce",
        **({"text_status": text_status} if text_status else {}),
        "authoritative_language": "ar",
        "snapshot_date": snapshot_date,
        "provenance": {
            "primary_source_url": primary,
            "ar_body_sha256": sha,
            "hash_recipe": "sha256(utf8(nfc(strip(body_ar))))",
        },
        "canonical_citation": citation,
        "license_url": f"{BASE_URL}/en/about/#license",
        "license_notice": (
            "Not copyrightable per KSA Copyright Law M/169 Art 4 ¶2 "
            "(official texts of legislative, administrative and judicial "
            "nature, including administrative and quasi-judicial committee "
            "decisions). See /en/about/#license."
        ),
    }
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")

    # Markdown twin: short structured header block (not YAML — Fable's
    # position) + body sections + footer. First ~100 tokens carry
    # provenance (Neon's RAG-chunking concern).
    md_lines = [
        f"# {act_name_en} — Article {article_number}",
        "",
        *([f"> **Edition:** {edition['en']}"] if edition else
          [f"> **Royal Decree:** {royal_decree} of {decree_hijri}H"] if royal_decree else
          [f"> **Issued by:** {issued_by}"] if issued_by else []),
        f"> **Snapshot:** {snapshot_date} · **Authoritative language:** Arabic",
    ]
    if text_status:
        md_lines.append(f"> **Text status:** {text_status}")
    if primary:
        md_lines.append(f"> **Primary source:** <{primary}>")
    md_lines += [
        f"> **SHA-256 of AR body:** `{sha}` · Recipe: `sha256(utf8(nfc(strip(body_ar))))`",
        f"> **Citation:** {citation}",
        f"> **License:** Not copyrightable per KSA M/169 Art 4 ¶2 — see {BASE_URL}/en/about/#license",
        "",
    ]
    md_lines += [f"**Arabic — {act_name_ar} — المادة {article_number}**", ""]
    md_lines += [body_ar or "*(no body)*", "", "---", ""]
    if body_en:
        md_lines += [f"**English (unofficial translation)**", "", body_en, ""]
    if versions:
        md_lines += ["---", "", "**Versions of this article**", "", *version_md_lines(versions)]
    md_lines += [
        "---",
        "",
        "*NizamLex unofficial reference. Arabic original prevails on discrepancy.*",
    ]
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text("\n".join(md_lines), encoding="utf-8")


def write_decision_twins(
    *,
    en_lang_path: str,
    decision_id: str,
    title: str,
    date: str,
    body_ar: str,
    body_en: str,
    statutes_cited: list | None,
    source_url: str,
    source_sha256: str,
    snapshot_date: str,
) -> None:
    """Write `.json` + `.md` twins for one GSTC decision (DigitalDocument
    shape, NOT Legislation — decisions are tribunal rulings)."""
    json_path, md_path = _twin_disk_paths(en_lang_path)
    canonical_url = f"{BASE_URL}{en_lang_path}"
    ar_sha = _ar_body_sha256(body_ar)
    citation = (
        f"GSTC decision {decision_id} ({date or 'n.d.'}) — {canonical_url}"
    )
    rec = {
        "schema_version": "1.0",
        "type": "DigitalDocument",
        "url": canonical_url,
        "decision_id": decision_id,
        "title": title,
        "decision_date": date or None,
        "tribunal": "General Secretariat of Zakat, Tax and Customs Committees (GSTC)",
        "body_ar": body_ar or "",
        "body_en": body_en or "",
        "statutes_cited": statutes_cited or [],
        "snapshot_date": snapshot_date,
        "authoritative_language": "ar",
        "provenance": {
            "primary_source_url": source_url,
            "primary_source_sha256": source_sha256,
            "ar_body_sha256": ar_sha,
            "hash_recipe": "sha256(utf8(nfc(strip(body_ar))))",
        },
        "canonical_citation": citation,
        "license_url": f"{BASE_URL}/en/about/#license",
        "license_notice": (
            "Reproduced under KSA Copyright Law M/169 Art 4 ¶2 "
            "(decisions and orders of administrative and quasi-judicial "
            "committees). PDPL-redacted at source. See /en/about/#license."
        ),
    }
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")

    md_lines = [
        f"# GSTC decision {decision_id}",
        "",
        f"> **Date:** {date or 'n.d.'} · **Tribunal:** GSTC",
        f"> **Snapshot:** {snapshot_date} · **Authoritative language:** Arabic",
    ]
    if source_url:
        md_lines.append(f"> **Primary source:** <{source_url}>")
    if source_sha256:
        md_lines.append(f"> **Compendium SHA-256:** `{source_sha256}`")
    md_lines += [
        f"> **Citation:** {citation}",
        f"> **License:** Reproduced under KSA M/169 Art 4 ¶2. PDPL-redacted at source.",
        "",
    ]
    md_lines += ["**Arabic — النص الكامل**", "", body_ar or "*(no body)*", ""]
    if body_en:
        md_lines += ["---", "", "**English (unofficial translation)**", "", body_en, ""]
    md_lines += [
        "---",
        "",
        "*NizamLex unofficial reference. Arabic original prevails on discrepancy.*",
    ]
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text("\n".join(md_lines), encoding="utf-8")




# ============================================================
# NZML-079 step 5d: BOE amendment timeline + status pill
# (shared by phase1_vat, phase2a, boe_consolidated renderers)
# ============================================================


def _boe_amendment_timeline_html(amendments: list[dict], lang: str) -> str:
    """Render per-article amendment pills + inline historic-text block.

    Each amendment: decree M/X, Hijri decree date, Hijri effective date, text,
    and a link back to the Umm Al-Qura PDF snapshot hosted by boe."""
    if not amendments:
        return ""
    heading = t(lang, "Amendments", "التعديلات")
    rows = []
    for am in amendments:
        decree = esc(normalize_decree(am.get("decree") or "", lang))
        d_date = esc(am.get("decree_date_hijri") or "")
        e_date = esc(am.get("effective_date_hijri") or "")
        viewer = am.get("viewer_pdf_url") or ""
        viewer_abs = f"{BOE_VIEWER_PREFIX}{viewer}" if viewer.startswith("/") else viewer
        # Local gallery URL if we've archived this decree's JPG scans
        local_gallery = ""
        m = re.search(r"/Viewer/([a-f0-9-]+)", viewer)
        if m:
            local_gallery = _decree_viewer_url(m.group(1), lang)
        text_ar = esc(am.get("text_ar") or "")
        bits = []
        if decree:
            bits.append(f'<span class="am-decree">{decree}</span>')
        if d_date:
            greg = hijri_to_gregorian(d_date)
            greg_html = f' <span class="am-gregorian">({esc(greg)})</span>' if greg else ""
            bits.append(f'<span class="am-date">{t(lang, "issued", "صدر")}: <code>{d_date}H</code>{greg_html}</span>')
        if e_date:
            greg = hijri_to_gregorian(e_date)
            greg_html = f' <span class="am-gregorian">({esc(greg)})</span>' if greg else ""
            bits.append(f'<span class="am-date">{t(lang, "effective", "نافذ")}: <code>{e_date}H</code>{greg_html}</span>')
        if local_gallery:
            bits.append(f'<a class="am-pdf" href="{local_gallery}">{t(lang, "View gazette scan", "عرض المسح الرسمي")}</a>')
        elif viewer_abs:
            bits.append(f'<a class="am-pdf" href="{esc(viewer_abs)}" rel="noopener">{t(lang, "Source PDF", "ملف المصدر")}</a>')
        meta_line = (
            '<p class="am-meta">' + '<span class="dot">·</span>'.join(bits) + '</p>'
            if bits else ""
        )
        rows.append(
            f'<li class="am-row">'
            f'{meta_line}'
            f'<div class="am-text" lang="ar" dir="rtl" translate="no">{text_ar}</div>'
            f'</li>'
        )
    return (
        f'<details class="am-timeline" open>'
        f'<summary>{heading} ({len(amendments)})</summary>'
        f'<ul>{"".join(rows)}</ul>'
        f'</details>'
    )


def _boe_status_pill(status: str, lang: str) -> str:
    if status == "amended":
        return f'<span class="status-pill amended">{t(lang, "Amended", "مُعدَّلة")}</span>'
    if status == "revoked":
        return f'<span class="status-pill revoked">{t(lang, "Revoked", "ملغاة")}</span>'
    return ""




def _decree_slug(viewer_guid: str) -> str:
    """Short, URL-safe identifier for a Royal Decree gazette gallery."""
    return viewer_guid[:12]


def _decree_viewer_url(viewer_guid: str, lang: str) -> str:
    return f"/{lang}/sa/royal-decrees/{_decree_slug(viewer_guid)}/"
