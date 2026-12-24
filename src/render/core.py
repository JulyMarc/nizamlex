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
.article-page .meta-line span { white-space: nowrap; }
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
[dir="rtl"] .tl-row { flex-direction: row-reverse; }
.tl-marker { color: var(--accent); font-size: 14px; line-height: 1; z-index: 1; padding: 0 2px; background: var(--bg); min-width: 14px; text-align: center; }
.tl-current .tl-marker { color: var(--accent); font-size: 16px; }
.tl-body { flex: 1; font-size: 14px; }
.tl-head { font-weight: 500; }
.tl-date { display: block; color: var(--muted); font-size: 12px; margin-top: 2px; }
.pit-note { font-size: 12px; color: var(--muted); font-style: italic; margin: 10px 0 0; line-height: 1.5; }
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


def translation_badge(lang: str) -> str:
    if lang != "en":
        return ""
    return (
        '<p class="translation-badge">'
        "English rendering below is an unofficial translation prepared by this site. "
        'The <a href="#ar">official Arabic text</a> prevails on any discrepancy.</p>'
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


def history_jump_button(lang: str) -> str:
    """Compact anchor link to #history for amended articles, emitted right next
    to the status pill so the reader can get to the Point-in-Time timeline
    without scrolling past the whole article body first.
    """
    return (
        f'<a class="history-jump" href="#history">'
        f'{t(lang, "View history", "عرض التسلسل")} ↓</a>'
    )


def special_act_banner(lang: str, act_id: str) -> str:
    """Per-act notice banner for acts whose amendment-history model differs
    from the standard per-article timeline (NZML-068 audit).

    GCC VAT Framework Agreement (`gcc-vat-agreement`) is a multilateral
    treaty of six Gulf states. Amendments require a GCC Council decision,
    not a single state — per-article amendment timeline doesn't apply
    by design. Banner points readers at the GCC Secretariat as the
    authoritative version-history source.
    """
    if act_id == "gcc-vat-agreement":
        return (
            '<aside class="act-notice" role="note">'
            + t(
                lang,
                '<strong>Multilateral treaty.</strong> This is the GCC Unified VAT Agreement '
                '(2017), a treaty between six Gulf Cooperation Council states — Saudi Arabia, '
                'UAE, Bahrain, Kuwait, Oman, Qatar. Amendments require a GCC Council decision, '
                'not a single state; per-article amendment history as shown on other acts does '
                'not apply here by design. For the authoritative treaty version, consult the '
                '<a href="https://www.gcc-sg.org/" rel="noopener">GCC Secretariat General</a>.',
                '<strong>اتفاقية متعددة الأطراف.</strong> هذه الاتفاقية الموحدة لضريبة القيمة '
                'المضافة لدول مجلس التعاون الخليجي (2017)، وهي معاهدة بين ست دول خليجية — '
                'المملكة العربية السعودية والإمارات والبحرين والكويت وعمان وقطر. تتطلب تعديلاتها '
                'قراراً من المجلس الأعلى لمجلس التعاون الخليجي، لا من دولة منفردة؛ لذلك لا ينطبق '
                'عليها جدول التعديلات لكل مادة المعروض على الأنظمة الأخرى من حيث التصميم. للاطلاع '
                'على النص الرسمي للاتفاقية، راجع <a href="https://www.gcc-sg.org/" rel="noopener">'
                'الأمانة العامة لمجلس التعاون الخليجي</a>.',
            )
            + '</aside>'
        )
    return ""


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
    if amendments:
        parts = []
        for a in amendments:
            label = a.get("decree") or ""
            yr = a.get("year")
            note = a.get("note") or ""
            bit = f"{label}" + (f" ({yr})" if yr else "")
            if note:
                bit += f" — {esc(note)}"
            parts.append(bit)
        amd_text = "; ".join(parts)
        amd_line = t(
            lang,
            f"Consolidated text reflecting amendments: {amd_text}.",
            f"نص موحَّد يعكس التعديلات: {amd_text}.",
        )
    else:
        amd_line = t(
            lang,
            "Consolidated text; no post-enactment amendments known at snapshot time.",
            "نص موحَّد؛ لا توجد تعديلات لاحقة معلومة وقت أخذ النسخة.",
        )

    snap_label = t(lang, "Source snapshot", "تاريخ النسخة من المصدر")
    btn_label = t(lang, "View primary source (PDF)", "عرض المصدر الأولي (PDF)")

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


def source_meta_line(lang: str, act_meta: dict, effective: str, decree: str = "") -> str:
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
        f"<span>{date_label}: {esc(effective)}</span>"
        "</p>"
    )


def cite_block(lang: str, n: int, act_meta: dict) -> str:
    if lang == "ar":
        ar_cite = f'المادة ({n}) من نظام ضريبة القيمة المضافة الصادر بالمرسوم الملكي رقم م/113 بتاريخ 2 صفر 1438هـ'
        return (
            f'<div class="cite-block"><h3>الاستشهاد</h3>'
            f'<div class="cite-text">{ar_cite}.</div></div>'
        )
    url = f"{BASE_URL}/en/sa/vat/law/article-{n}/"
    cite = (
        f"Value Added Tax Law (Royal Decree M/113), art. {n}, "
        f"Kingdom of Saudi Arabia (consolidated as of {act_meta.get('version_date', '2020-07-01')}). "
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
        "sa-gstc-rules": t(lang, "GSTC Working Rules", "قواعد عمل الأمانة العامة"),
        "sa-gstc-committee-rules": t(lang, "GSTC Committee Rules", "قواعد عمل لجان الفصل"),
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
