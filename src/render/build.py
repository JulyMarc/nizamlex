"""Build nizamlex Phase 1 static site from enriched data.

Generates:
  site/en/sa/vat/law/index.html          — full law on one page (ConsultantPlus-style)
  site/en/sa/vat/law/article-N/index.html — permalink view per article (53 pages)
  site/ar/… mirror
  site/en/sa/vat/decisions/<slug>/       — 154 decision cards
  site/en/ (home, about, updates, group landing)
  site/static/{style.css, app.js}
  site/sitemap.xml  site/robots.txt  site/_redirects

Design rules:
  - no card-box overuse; borders only where they aid reading
  - one accent color; no gradients
  - EN pages carry a translation-status badge (AR authoritative)
  - full-law page has a sticky left ToC (chapters → articles) + scrollspy
  - each article heading inside the long page is a link to its permalink
  - permalink pages have prev/next, cite block, slim source line
"""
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


# ============================================================
# Article permalink page (one article, clean focused view)
# ============================================================

def render_article_page(
    art: dict,
    lang: str,
    total: int,
    all_decisions: dict,
    act_meta: dict,
) -> str:
    n = int(art["article_number"])
    path = f"/{lang}/sa/vat/law/article-{n}/"
    other_path = f'/{"ar" if lang == "en" else "en"}/sa/vat/law/article-{n}/'
    body = bidi_safe(art["body_en"] if lang == "en" else art["body_ar"])
    title_short = f"Article {n}" if lang == "en" else f"المادة {n}"
    chapter_roman, chapter_en = CHAPTERS_EN.get(
        art["chapter_ordinal_ar"], ("", art["chapter_title_ar"])
    )
    chapter_line_en = f"Chapter {chapter_roman} — {chapter_en}"
    chapter_line_ar = f'الفصل {art["chapter_ordinal_ar"]}: {art["chapter_title_ar"]}'
    chapter_line = t(lang, chapter_line_en, chapter_line_ar)
    desc = body[:160].replace("\n", " ")
    act_crumb = t(lang, "VAT Law (M/113)", "نظام ضريبة القيمة المضافة (م/113)")
    tax_crumb = t(lang, "VAT", "ضريبة القيمة المضافة")
    home_crumb = t(lang, "Home", "الرئيسية")

    ar_excerpt = ""
    if lang == "en" and art.get("body_ar"):
        ar_body = esc(bidi_safe(art["body_ar"]))
        ar_full = other_path
        ar_excerpt = (
            '<details class="ar-excerpt" id="ar">'
            '<summary><span lang="ar" dir="rtl">النص العربي الرسمي</span> '
            "(Official Arabic text)</summary>"
            f'<div class="body body-ar" lang="ar" dir="rtl" translate="no">{ar_body}</div>'
            f'<p class="source-note">Source: ZATCA PDF via vision extraction. '
            f'Full AR page: <a href="{ar_full}">here</a>.</p>'
            "</details>"
        )

    translate_attr = ' translate="no"' if lang == "ar" else ""
    dir_attr = "rtl" if lang == "ar" else "ltr"

    schema = {
        "@context": "https://schema.org",
        "@type": "Legislation",
        "@id": f"{BASE_URL}{path}",
        "legislationIdentifier": f"SA:RD:M/113-1438H:Art-{n}",
        "name": f"Article {n}",
        "inLanguage": lang,
        "legislationJurisdiction": {"@type": "Country", "name": "Saudi Arabia", "identifier": "SA"},
        "legislationLegalForce": "https://schema.org/InForce",
        "url": f"{BASE_URL}{path}",
        "legislationType": "Article",
        "legislationDateVersion": art.get("effective_date"),
        **({"isBasedOn": boe_viewer_url(VAT_LAW_ACT_ID)} if boe_viewer_url(VAT_LAW_ACT_ID) else {}),
        "isPartOf": {
            "@type": "Legislation",
            "name": "Value Added Tax Law (Royal Decree M/113)",
            "legislationIdentifier": "SA:RD:M/113-1438H",
            "url": f"{BASE_URL}/{lang}/sa/vat/law/",
        },
        "legislationPassedBy": {
            "@type": "GovernmentOrganization",
            "name": "Kingdom of Saudi Arabia",
        },
        "legislationResponsible": {
            "@type": "GovernmentOrganization",
            "name": "Zakat, Tax and Customs Authority (ZATCA)",
        },
        "sdPublisher": {"@type": "Organization", "name": BRAND, "url": BASE_URL},
    }

    return (
        head(title_short, lang, path, desc, twins=True)
        + f'<script type="application/ld+json">{json.dumps(schema, ensure_ascii=False)}</script>\n'
        + "</head>\n<body>\n"
        + masthead(lang, other_path)
        + '<div class="container">'
        + disclaimer(lang)
        + '<p class="crumb">'
        + f'<a href="/{lang}/">{home_crumb}</a> <span class="sep">›</span> '
        + f'<a href="/{lang}/sa/vat/">{tax_crumb}</a> <span class="sep">›</span> '
        + f'<a href="/{lang}/sa/vat/law/">{act_crumb}</a> <span class="sep">›</span> '
        + f"<span>{esc(title_short)}</span>"
        + "</p>"
        + '<article class="article-page">'
        + f'<p class="title-sup">{esc(act_crumb)}</p>'
        + f"<h1>{esc(title_short)}</h1>"
        + f'<p class="chapter-line">{esc(chapter_line)}</p>'
        + consolidation_banner(lang, VAT_LAW_ACT_ID)
        + source_meta_line(lang, act_meta, art.get("effective_date", ""), "M/113")
        + translation_badge(lang)
        + f'<div class="body" lang="{lang}" dir="{dir_attr}"{translate_attr}>{esc(body)}</div>'
        + ar_excerpt
        # W0.1: unified history block — no-op today (VAT Phase 1 articles ship
        # without amendments[]), but wired so a future Wave 3 BOE re-ingest of
        # VAT Law M/113 can show the per-article timeline without a render-site
        # change. Act context passes M/113 so the "Original text — M/113" row
        # renders correctly.
        + _article_history_html(
            art,
            {"royal_decree": "M/113", "decree_date_hijri": act_meta.get("decree_date_hijri", "")},
            lang,
        )
        + _boe_amendment_timeline_html(art.get("amendments") or [], lang)
        + related_decisions_inline(art.get("related_decisions", []), all_decisions, lang)
        + cite_block(lang, n, act_meta)
        + prev_next(lang, n, total)
        + "</article></div>"
        + footer_html(lang)
        + "</body></html>\n"
    )


# ============================================================
# Full-law single-page view (ConsultantPlus pattern)
# ============================================================

def render_law_page(articles: list[dict], lang: str, act_meta: dict, all_decisions: dict) -> str:
    path = f"/{lang}/sa/vat/law/"
    other_path = f'/{"ar" if lang == "en" else "en"}/sa/vat/law/'
    title = t(
        lang, "VAT Law (Royal Decree M/113)", "نظام ضريبة القيمة المضافة (م/113)"
    )
    desc = t(
        lang,
        "Saudi VAT Law (Royal Decree M/113) — full text, 53 articles grouped by chapter, with English translations and related GSTC decisions.",
        "نظام ضريبة القيمة المضافة السعودي (م/113) — النص الكامل، 53 مادة مجمعة حسب الفصول، مع الترجمة الإنجليزية وقرارات اللجان ذات الصلة.",
    )
    tax_crumb = t(lang, "VAT", "ضريبة القيمة المضافة")
    home_crumb = t(lang, "Home", "الرئيسية")
    chapters = group_by_chapter(articles)

    # Sticky nav (chapters → articles)
    nav_items: list[str] = []
    for ch in chapters:
        ch_label_en = f"Ch. {ch['roman']} — {ch['title_en']}"
        ch_label_ar = f'الفصل {ch["ordinal_ar"]}: {ch["title_ar"]}'
        ch_label = t(lang, ch_label_en, ch_label_ar)
        articles_items = "".join(
            f'<li><a href="#article-{a["article_number"]}">'
            f'{t(lang, "Art.", "م.")} {a["article_number"]}</a></li>'
            for a in ch["articles"]
        )
        nav_items.append(
            f"<details open><summary>{esc(ch_label)}</summary>"
            f"<ul>{articles_items}</ul></details>"
        )
    nav_heading = t(lang, "Contents", "المحتويات")
    nav_html = (
        f'<nav class="law-nav" aria-label="{nav_heading}">'
        f"<h2>{nav_heading}</h2>"
        f'{"".join(nav_items)}</nav>'
    )

    # Body: chapters → articles inline
    body_sections: list[str] = []
    for ch in chapters:
        ch_h_en = f"Chapter {ch['roman']} — {ch['title_en']}"
        ch_h_ar = f'الفصل {ch["ordinal_ar"]}: {ch["title_ar"]}'
        if lang == "en":
            ch_header = (
                f'<section class="chapter-section">'
                f"<h2>{esc(ch_h_en)}</h2>"
            )
        else:
            ch_header = (
                f'<section class="chapter-section">'
                f"<h2>{esc(ch_h_ar)}</h2>"
            )
        art_blocks: list[str] = []
        translate_attr = ' translate="no"' if lang == "ar" else ""
        dir_attr = "rtl" if lang == "ar" else "ltr"
        for a in ch["articles"]:
            n = int(a["article_number"])
            body = bidi_safe(a["body_en"] if lang == "en" else a["body_ar"])
            permalink = f"/{lang}/sa/vat/law/article-{n}/"
            title_short = t(lang, f"Article {n}", f"المادة {n}")
            art_blocks.append(
                f'<article class="article-inline" id="article-{n}">'
                f"<h3>"
                f'<a href="{permalink}">{title_short}</a> '
                f'<span class="anchor">#</span>'
                f"</h3>"
                f'<div class="body" lang="{lang}" dir="{dir_attr}"{translate_attr}>{esc(body)}</div>'
                "</article>"
            )
        body_sections.append(ch_header + "".join(art_blocks) + "</section>")

    schema = {
        "@context": "https://schema.org",
        "@type": "Legislation",
        "@id": f"{BASE_URL}{path}",
        "legislationIdentifier": "SA:RD:M/113-1438H",
        "name": "Value Added Tax Law (Royal Decree M/113)",
        "inLanguage": lang,
        "legislationJurisdiction": {"@type": "Country", "name": "Saudi Arabia", "identifier": "SA"},
        "legislationLegalForce": "https://schema.org/InForce",
        "url": f"{BASE_URL}{path}",
        "legislationType": "Statute",
        "legislationDateVersion": act_meta.get("version_date", "2020-07-01"),
        **({"isBasedOn": boe_viewer_url(VAT_LAW_ACT_ID)} if boe_viewer_url(VAT_LAW_ACT_ID) else {}),
        "legislationPassedBy": {
            "@type": "GovernmentOrganization",
            "name": "Kingdom of Saudi Arabia",
        },
        "legislationResponsible": {
            "@type": "GovernmentOrganization",
            "name": "Zakat, Tax and Customs Authority (ZATCA)",
        },
        "hasPart": [
            {
                "@type": "Legislation",
                "@id": f"{BASE_URL}/{lang}/sa/vat/law/article-{a['article_number']}/",
                "legislationIdentifier": f"SA:RD:M/113-1438H:Art-{a['article_number']}",
                "name": f"Article {a['article_number']}",
                "url": f"{BASE_URL}/{lang}/sa/vat/law/article-{a['article_number']}/",
            }
            for a in articles
        ],
    }

    return (
        head(title, lang, path, desc)
        + f'<script type="application/ld+json">{json.dumps(schema, ensure_ascii=False)}</script>\n'
        + "</head>\n<body>\n"
        + masthead(lang, other_path)
        + '<div class="container">'
        + disclaimer(lang)
        + '<p class="crumb">'
        + f'<a href="/{lang}/">{home_crumb}</a> <span class="sep">›</span> '
        + f'<a href="/{lang}/sa/vat/">{tax_crumb}</a> <span class="sep">›</span> '
        + f"<span>{esc(title)}</span>"
        + "</p>"
        + '<div class="law-layout">'
        + nav_html
        + '<div class="law-body">'
        + f"<h1>{esc(title)}</h1>"
        + consolidation_banner(lang, VAT_LAW_ACT_ID)
        + source_meta_line(lang, act_meta, act_meta.get("version_date", "2020-07-01"), "M/113")
        + translation_badge(lang)
        + "".join(body_sections)
        + "</div></div></div>"
        + footer_html(lang)
        + "</body></html>\n"
    )


# ============================================================
# Decisions, home, about, updates, group landing
# ============================================================

def render_decisions_landing(decisions: dict, lang: str = "en") -> str:
    path = f"/{lang}/sa/vat/decisions/"
    other_path = f'/{"ar" if lang == "en" else "en"}/sa/vat/decisions/'
    hero_h = t(lang, "GSTC decisions (VAT)", "قرارات GSTC (ضريبة القيمة المضافة)")
    p = t(
        lang,
        f"{len(decisions)} decisions by the General Secretariat of Tax Committees that cite the VAT Law. Short summaries + keywords; full text is in the official ZATCA/GSTC compendium.",
        f"{len(decisions)} قرارًا صادرًا عن الأمانة العامة للجان الضريبية تستشهد بنظام ضريبة القيمة المضافة. ملخصات وكلمات مفتاحية؛ النص الكامل في المجموعة الرسمية لـ ZATCA/GSTC.",
    )
    tax_crumb = t(lang, "VAT", "ضريبة القيمة المضافة")
    home_crumb = t(lang, "Home", "الرئيسية")

    def sort_key(item):
        did, meta = item
        return (meta.get("date") or "", did)

    rows = []
    for did, meta in sorted(decisions.items(), key=sort_key, reverse=True):
        slug = did.lower()
        date = esc(meta.get("date") or "")
        kw = esc((meta.get("keywords") or "")[:140])
        kw_html = f' — <span style="color:var(--muted)">{kw}</span>' if kw else ""
        rows.append(
            f'<li><span class="name">'
            f'<a href="/{lang}/sa/vat/decisions/{slug}/">{esc(did)}</a>{kw_html}'
            f'</span><span class="count">{date}</span></li>'
        )
    return (
        head(hero_h, lang, path)
        + "</head>\n<body>\n"
        + masthead(lang, other_path)
        + '<div class="container">'
        + disclaimer(lang)
        + '<p class="crumb">'
        + f'<a href="/{lang}/">{home_crumb}</a> <span class="sep">›</span> '
        + f'<a href="/{lang}/sa/vat/">{tax_crumb}</a> <span class="sep">›</span> '
        + f"<span>{esc(hero_h)}</span>"
        + "</p>"
        + '<section class="hero">'
        + f"<h1>{esc(hero_h)}</h1>"
        + f"<p>{esc(p)}</p>"
        + "</section>"
        + f'<ul class="act-list">{"".join(rows)}</ul>'
        + "</div>"
        + footer_html(lang)
        + "</body></html>\n"
    )


def render_decision(did: str, meta: dict, lang: str = "en") -> str:
    slug = did.lower()
    path = f"/{lang}/sa/vat/decisions/{slug}/"
    date = esc(meta.get("date") or "")
    summary = esc(meta.get("summary_en") or "")
    keywords = esc(meta.get("keywords") or "")
    official = meta.get("official_url") or ""
    title = f"Decision {did}"
    return (
        head(title, lang, path, keywords[:160])
        + "</head>\n<body>\n"
        + masthead(lang, path.replace("/en/", "/ar/", 1))
        + '<div class="container">'
        + disclaimer(lang)
        + '<p class="crumb">'
        + f'<a href="/{lang}/">Home</a> <span class="sep">›</span> '
        + f'<a href="/{lang}/sa/vat/">VAT</a> <span class="sep">›</span> '
        + f'<a href="/{lang}/sa/vat/decisions/">GSTC decisions</a> <span class="sep">›</span> '
        + f"<span>{esc(did)}</span>"
        + "</p>"
        + '<article class="article-page">'
        + f'<p class="title-sup">GSTC decision</p>'
        + f"<h1>{esc(did)}</h1>"
        + f'<p class="meta-line">'
        + f"<span>Date: {date}</span>"
        + (
            f'<span class="dot">·</span>'
            f'<span>Official: <a href="{esc(official)}" rel="noopener">compendium</a></span>'
            if official
            else ""
        )
        + "</p>"
        + translation_badge(lang)
        + (f"<p><strong>Keywords:</strong> {keywords}</p>" if keywords else "")
        + (f"<p>{summary}</p>" if summary else "<p><em>Summary not available.</em></p>")
        + related_articles_inline(meta.get("related_articles") or [], lang)
        + '<p style="color:var(--muted);font-size:13px;margin-top:40px">'
        "NizamLex publishes short summaries and keywords only; the full decision text "
        "is available in the ZATCA/GSTC official compendium."
        "</p>"
        + "</article></div>"
        + footer_html("en")
        + "</body></html>\n"
    )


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


def render_group_landing(lang: str) -> str:
    path = f"/{lang}/sa/vat/"
    other_path = f'/{"ar" if lang == "en" else "en"}/sa/vat/'
    hero_h = t(lang, "Value Added Tax", "ضريبة القيمة المضافة")
    p = t(
        lang,
        "Saudi VAT Law (Royal Decree M/113), Implementing Regulations, and related GSTC decisions.",
        "نظام ضريبة القيمة المضافة السعودي (م/113) ولائحته التنفيذية وقرارات GSTC ذات الصلة.",
    )
    acts_en = [
        ("VAT Law (M/113)", "/en/sa/vat/law/", True, "53 articles"),
        ("VAT Implementing Regulations", "/en/sa/vat/ir/", True, "82 articles"),
        ("GCC VAT Framework Agreement", "/en/sa/vat/gcc/", True, "79 articles"),
        ("E-Invoicing Regulation", "/en/sa/vat/einvoicing-reg/", True, "7 articles"),
        ("E-Invoicing Resolution", "/en/sa/vat/einvoicing-res/", True, "11 articles"),
    ]
    acts_ar = [
        ("نظام ضريبة القيمة المضافة (م/113)", "/ar/sa/vat/law/", True, "53 مادة"),
        ("اللائحة التنفيذية لضريبة القيمة المضافة", "/ar/sa/vat/ir/", True, "82 مادة"),
        ("الاتفاقية الموحدة لدول الخليج", "/ar/sa/vat/gcc/", True, "79 مادة"),
        ("لائحة الفوترة الإلكترونية", "/ar/sa/vat/einvoicing-reg/", True, "7 مادة"),
        ("القرار الإداري للفوترة الإلكترونية", "/ar/sa/vat/einvoicing-res/", True, "11 مادة"),
    ]
    acts = acts_en if lang == "en" else acts_ar
    items = []
    for name, href, active, note in acts:
        if active:
            items.append(
                f'<li><span class="name"><a href="{href}">{esc(name)}</a></span>'
                f'<span class="count">{esc(note)}</span></li>'
            )
        else:
            items.append(
                f'<li class="disabled"><span class="name">{esc(name)}</span>'
                f'<span class="count">{esc(note)}</span></li>'
            )
    home_crumb = t(lang, "Home", "الرئيسية")
    return (
        head(hero_h, lang, path)
        + "</head>\n<body>\n"
        + masthead(lang, other_path)
        + '<div class="container">'
        + disclaimer(lang)
        + '<p class="crumb">'
        + f'<a href="/{lang}/">{home_crumb}</a> <span class="sep">›</span> '
        + f"<span>{esc(hero_h)}</span>"
        + "</p>"
        + '<section class="hero">'
        + f"<h1>{esc(hero_h)}</h1>"
        + f"<p>{esc(p)}</p>"
        + "</section>"
        + f'<ul class="act-list">{"".join(items)}</ul>'
        + "</div>"
        + footer_html(lang)
        + "</body></html>\n"
    )


# ============================================================
# Phase 2A: generic multi-act rendering (6 acts × 2 langs).
# Reuses Phase 1 templates (head/masthead/disclaimer/footer) but with its own
# article + act-page renderers so VAT Law's chapter-specific logic stays untouched.
# ============================================================


PHASE2A_ACTS = [
    "sa-einvoicing-reg",
    "sa-einvoicing-res",
    "sa-gstc-rules",
    "sa-gstc-committee-rules",
    "sa-rett-law",
    "sa-rett-ir",
    "gcc-vat-agreement",
    # 2026-12-22 Phase 2B wave — 8 additional text-layer acts from sa-tax-ref.
    "sa-vat-ir",
    "sa-cit-law",
    "sa-cit-ir",
    "sa-tp-bylaws",
    "sa-excise-law",
    "sa-excise-ir",
    "sa-zakat-decree-m40",
    "sa-zakat-ir",
]

# Group-level metadata.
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

# Path 1 pivot (NZML-043): acts ingested from boe.gov.sa via Jeddah VM.
# Each entry: act_id → (enriched JSON file in data/extracted/, group, slug).
#
# 2026-12-23 incident: Wave 2 (2026-12-22) also scraped two more acts under
# the search queries "نظام التحكيم" and "نظام المحكمة التجارية", but
# boe.gov.sa's first search hit returned (a) the Arbitration Implementing
# Regulations (19 arts) instead of M/34 Law (58 arts) and (b) the 1931
# Ottoman-era Commercial Code (633 arts, largely repealed) instead of M/93
# Commercial Court Law (69 arts). Both acts were unpublished 2026-12-23
# under the surgical-C plan (Fable + Neon review). Raw HTML + extracted
# JSON preserved in git; renamed data/raw/boe/arbitration-ir and
# data/raw/boe/commercial-code-1931. They stay out of BOE_ACTS until the
# NZML-061 ingest sanity gate lands (acts_registry.yaml + preamble regex
# + article-count tolerance + human sign-off).
BOE_ACTS = {
    "sa-labor-law":           {"file": "boe-labor-law.json",                 "group": "labor",           "slug": "law"},
    "sa-pdpl":                {"file": "boe-personal-data-protection.json",  "group": "data-protection", "slug": "law"},
    "sa-arbitration-law":     {"file": "boe-arbitration-law.json",           "group": "arbitration",     "slug": "law"},
    "sa-bankruptcy-law":      {"file": "boe-bankruptcy-law.json",             "group": "bankruptcy",      "slug": "law"},
    "sa-commercial-court-law": {"file": "boe-commercial-court-law.json",       "group": "commercial-court", "slug": "law"},
    "sa-arbitration-ir":      {"file": "boe-arbitration-ir-v2.json",          "group": "arbitration",     "slug": "ir"},
    "sa-bankruptcy-ir":       {"file": "boe-bankruptcy-ir-v2.json",           "group": "bankruptcy",      "slug": "ir"},
}
# 2026-12-23 second P0 discovery: sa-bankruptcy-law was ALSO the Implementing
# Regulations (98 arts; manifest title_ar literally said
# "الئحة التنفيذية لنظام الإفلاس"), not the M/50 Law (231 arts). Unpublished
# the same day during NZML-047 OTD prep. Raw renamed to data/raw/boe/
# bankruptcy-ir and extracted to boe-bankruptcy-ir.json. Returns under
# `/sa/bankruptcy/law/` only after NZML-061 gate + real M/50 Law re-scrape.


def _p2a_article_url(lang: str, group: str, act_slug: str, art_key) -> str:
    """URL for a Phase 2A article permalink.

    Rule matches the disk-write loop (NZML-066 fix 2026-12-23): numeric
    article keys get the `article-` prefix (`/article-5/`); non-numeric
    keys (`36bis`, `annex1`, `cm-res-100`) stay verbatim. Before this
    fix, bis-style keys had HTML on disk at `/36bis/` but canonical URL
    `/article-36bis/` — hreflang 404'd on every such page."""
    key_str = str(art_key)
    sub = f"article-{key_str}" if key_str.isdigit() else key_str
    return f"/{lang}/sa/{group}/{act_slug}/{sub}/"


def render_phase2a_act_page(enriched: dict, lang: str, all_decisions: dict | None = None) -> str:
    """Long single-page view for a Phase 2A act (all articles inline + sticky nav)."""
    act = enriched["act"]
    group = act["group"]
    slug = act["slug"]
    arts = enriched["articles"]
    path = f"/{lang}/sa/{group}/{slug}/"
    other_path = f'/{"ar" if lang == "en" else "en"}/sa/{group}/{slug}/'
    title = act["name_en"] if lang == "en" else act["name_ar"]
    desc = t(
        lang,
        f"Full text of {act['name_en']} — {act['n_articles']} articles, Arabic original with English translation.",
        f"النص الكامل لـ {act['name_ar']} — {act['n_articles']} مادة، النص العربي الرسمي مع الترجمة الإنجليزية.",
    )
    group_crumb = t(lang, GROUPS[group]["en"], GROUPS[group]["ar"])
    home_crumb = t(lang, "Home", "الرئيسية")

    # Sticky nav (no chapters for Phase 2A)
    nav_items = []
    for a in arts:
        k = a["article_key"]
        href = f"#article-{k}"
        label = (
            f"Art. {k}" if lang == "en"
            else f"م. {k}"
        ) if (isinstance(a["article_number"], int) or k.isdigit()) else k.capitalize()
        nav_items.append(f'<li><a href="{href}">{label}</a></li>')
    nav_heading = t(lang, "Contents", "المحتويات")
    nav_html = (
        f'<nav class="law-nav" aria-label="{nav_heading}">'
        f"<h2>{nav_heading}</h2>"
        f'<ul>{"".join(nav_items)}</ul></nav>'
    )

    # Body: articles inline
    body_blocks = []
    translate_attr = ' translate="no"' if lang == "ar" else ""
    dir_attr = "rtl" if lang == "ar" else "ltr"
    for a in arts:
        k = a["article_key"]
        body = bidi_safe(a["body_en"] if lang == "en" else a["body_ar"])
        title_short = a["title_en"] if lang == "en" else a["title_ar"]
        # Fallback title if missing
        if not title_short:
            if isinstance(a["article_number"], int):
                title_short = t(lang, f"Article {a['article_number']}", f"المادة {a['article_number']}")
            else:
                title_short = k.capitalize()
        permalink = _p2a_article_url(lang, group, slug, k)
        rel = related_decisions_inline(a.get("related_decisions") or [], all_decisions or {}, lang)
        body_blocks.append(
            f'<article class="article-inline" id="article-{k}">'
            f"<h3>"
            f'<a href="{permalink}">{esc(title_short)}</a> '
            f'<span class="anchor">#</span>'
            f"</h3>"
            f'<div class="body" lang="{lang}" dir="{dir_attr}"{translate_attr}>{esc(body)}</div>'
            f'{rel}'
            "</article>"
        )

    schema = {
        "@context": "https://schema.org",
        "@type": "Legislation",
        "@id": f"{BASE_URL}{path}",
        "legislationIdentifier": act["id"],
        "name": act["name_en"],
        "inLanguage": lang,
        "legislationJurisdiction": {"@type": "Country", "name": "Saudi Arabia", "identifier": "SA"},
        "legislationLegalForce": "https://schema.org/InForce",
        "url": f"{BASE_URL}{path}",
        "legislationType": "Statute",
        "legislationDateVersion": act["effective_date"],
        **({"isBasedOn": boe_viewer_url(act["id"])} if boe_viewer_url(act["id"]) else {}),
        "legislationResponsible": {
            "@type": "GovernmentOrganization",
            "name": "Zakat, Tax and Customs Authority (ZATCA)",
        },
        "sdPublisher": {"@type": "Organization", "name": BRAND, "url": BASE_URL},
    }

    return (
        head(title, lang, path, desc)
        + f'<script type="application/ld+json">{json.dumps(schema, ensure_ascii=False)}</script>\n'
        + "</head>\n<body>\n"
        + masthead(lang, other_path)
        + '<div class="container">'
        + disclaimer(lang)
        + '<p class="crumb">'
        + f'<a href="/{lang}/">{home_crumb}</a> <span class="sep">›</span> '
        + f'<a href="/{lang}/sa/{group}/">{group_crumb}</a> <span class="sep">›</span> '
        + f"<span>{esc(title)}</span>"
        + "</p>"
        + '<div class="law-layout">'
        + nav_html
        + '<div class="law-body">'
        + f"<h1>{esc(title)}</h1>"
        + special_act_banner(lang, act["id"])
        + consolidation_banner(lang, act["id"])
        + source_meta_line(lang, {"official_source": act["official_source"]}, act["effective_date"])
        + translation_badge(lang)
        + "".join(body_blocks)
        + "</div></div></div>"
        + footer_html(lang)
        + "</body></html>\n"
    )


def render_phase2a_article_page(art: dict, enriched: dict, lang: str, all_decisions: dict | None = None) -> str:
    """Standalone permalink view for a single Phase 2A article."""
    act = enriched["act"]
    group = act["group"]
    slug = act["slug"]
    k = art["article_key"]
    n = art["article_number"]
    arts = enriched["articles"]
    keys = [a["article_key"] for a in arts]
    idx = keys.index(k)
    prev_k = keys[idx - 1] if idx > 0 else None
    next_k = keys[idx + 1] if idx < len(keys) - 1 else None

    path = _p2a_article_url(lang, group, slug, k)
    other_lang = "ar" if lang == "en" else "en"
    other_path = _p2a_article_url(other_lang, group, slug, k)

    body = bidi_safe(art["body_en"] if lang == "en" else art["body_ar"])
    title_short = art["title_en"] if lang == "en" else art["title_ar"]
    if not title_short:
        if isinstance(n, int):
            title_short = t(lang, f"Article {n}", f"المادة {n}")
        else:
            title_short = k.capitalize()
    desc = body[:160].replace("\n", " ")
    act_crumb = act["name_en"] if lang == "en" else act["name_ar"]
    group_crumb = t(lang, GROUPS[group]["en"], GROUPS[group]["ar"])
    home_crumb = t(lang, "Home", "الرئيسية")

    # AR excerpt on EN page
    translate_attr = ' translate="no"' if lang == "ar" else ""
    dir_attr = "rtl" if lang == "ar" else "ltr"
    ar_excerpt = ""
    if lang == "en" and art.get("body_ar"):
        ar_body = esc(bidi_safe(art["body_ar"]))
        ar_full = other_path
        ar_excerpt = (
            '<details class="ar-excerpt" id="ar">'
            '<summary><span lang="ar" dir="rtl">النص العربي الرسمي</span> '
            "(Official Arabic text)</summary>"
            f'<div class="body body-ar" lang="ar" dir="rtl" translate="no">{ar_body}</div>'
            f'<p class="source-note">Source: sa-tax-ref enriched data from ZATCA PDF. '
            f'Full AR page: <a href="{ar_full}">here</a>.</p>'
            "</details>"
        )

    # Prev/next nav
    pn_parts = []
    if prev_k is not None:
        prev_href = _p2a_article_url(lang, group, slug, prev_k)
        prev_label = t(lang, "Previous", "السابقة")
        prev_short = prev_k.capitalize() if isinstance(prev_k, str) and not prev_k.isdigit() else (
            t(lang, f"Article {prev_k}", f"المادة {prev_k}")
        )
        pn_parts.append(
            f'<a href="{prev_href}">'
            f'<span class="pn-label">{prev_label}</span>'
            f"{prev_short}</a>"
        )
    else:
        pn_parts.append("<span></span>")
    if next_k is not None:
        next_href = _p2a_article_url(lang, group, slug, next_k)
        next_label = t(lang, "Next", "التالية")
        next_short = next_k.capitalize() if isinstance(next_k, str) and not next_k.isdigit() else (
            t(lang, f"Article {next_k}", f"المادة {next_k}")
        )
        pn_parts.append(
            f'<a class="pn-next" href="{next_href}">'
            f'<span class="pn-label">{next_label}</span>'
            f"{next_short}</a>"
        )
    else:
        pn_parts.append('<span class="pn-next"></span>')
    prev_next_html = f'<nav class="prev-next">{"".join(pn_parts)}</nav>'

    # Cite block
    if lang == "ar":
        cite_text = f'{title_short} من {act["name_ar"]}'
    else:
        url = f"{BASE_URL}{path}"
        cite_text = (
            f"{act['name_en']}, {title_short} "
            f"(consolidated as of {act['effective_date']}). NizamLex, {url}"
        )
    cite_html = (
        f'<div class="cite-block"><h3>{t(lang, "Cite this article", "الاستشهاد")}</h3>'
        f'<div class="cite-text">{cite_text}</div></div>'
    )

    schema = {
        "@context": "https://schema.org",
        "@type": "Legislation",
        "@id": f"{BASE_URL}{path}",
        "legislationIdentifier": f"{act['id']}:{k}",
        "name": title_short,
        "inLanguage": lang,
        "legislationJurisdiction": {"@type": "Country", "name": "Saudi Arabia", "identifier": "SA"},
        "legislationLegalForce": "https://schema.org/InForce",
        "url": f"{BASE_URL}{path}",
        "legislationType": "Article",
        "legislationDateVersion": act["effective_date"],
        **({"isBasedOn": boe_viewer_url(act["id"])} if boe_viewer_url(act["id"]) else {}),
        "isPartOf": {
            "@type": "Legislation",
            "@id": f"{BASE_URL}/{lang}/sa/{act.get('group','')}/{act.get('slug','')}/",
            "name": act["name_en"],
            "legislationIdentifier": act["id"],
        },
        "legislationResponsible": {
            "@type": "GovernmentOrganization",
            "name": "Zakat, Tax and Customs Authority (ZATCA)",
        },
        "sdPublisher": {"@type": "Organization", "name": BRAND, "url": BASE_URL},
    }

    return (
        head(title_short, lang, path, desc, twins=True)
        + f'<script type="application/ld+json">{json.dumps(schema, ensure_ascii=False)}</script>\n'
        + "</head>\n<body>\n"
        + masthead(lang, other_path)
        + '<div class="container">'
        + disclaimer(lang)
        + '<p class="crumb">'
        + f'<a href="/{lang}/">{home_crumb}</a> <span class="sep">›</span> '
        + f'<a href="/{lang}/sa/{group}/">{group_crumb}</a> <span class="sep">›</span> '
        + f'<a href="/{lang}/sa/{group}/{slug}/">{esc(act_crumb)}</a> <span class="sep">›</span> '
        + f"<span>{esc(title_short)}</span>"
        + "</p>"
        + '<article class="article-page">'
        + f'<p class="title-sup">{esc(act_crumb)}</p>'
        + f'<h1>{esc(title_short)} {_boe_status_pill(art.get("status") or "current", lang) if art.get("amendments") else ""}{history_jump_button(lang) if art.get("amendments") else ""}</h1>'
        + special_act_banner(lang, act["id"])
        + consolidation_banner(lang, act["id"])
        + source_meta_line(lang, {"official_source": act["official_source"]}, act["effective_date"])
        + translation_badge(lang)
        + f'<div class="body" lang="{lang}" dir="{dir_attr}"{translate_attr}>{esc(body)}</div>'
        + ar_excerpt
        # W0.1: unified point-in-time history block for Phase 2A. Reads
        # royal_decree + decree_date_hijri off the enriched act record; when
        # act ships without them (ZATCA PDF origin), the block renders
        # "Original text" without a decree label.
        + _article_history_html(art, act, lang)
        + _boe_amendment_timeline_html(art.get("amendments") or [], lang)
        + related_decisions_inline(art.get("related_decisions") or [], all_decisions or {}, lang)
        + cite_html
        + prev_next_html
        + "</article></div>"
        + footer_html(lang)
        + "</body></html>\n"
    )


# ============================================================
# Path 1 (NZML-043): boe-ingested acts (Labor Law etc.)
# ============================================================

def _boe_article_url(lang: str, group: str, slug: str, number) -> str:
    return f"/{lang}/sa/{group}/{slug}/article-{number}/"


BOE_VIEWER_PREFIX = "https://laws.boe.gov.sa"

# NZML-050 Option B — JPG scans of Royal Decree gazettes archived locally so we can
# serve authoritative pre-amendment visual snapshots without boe's JS viewer.
DECREES_RAW = ROOT / "data" / "raw" / "boe" / "amendments"


def _decree_slug(viewer_guid: str) -> str:
    """Short, URL-safe identifier for a Royal Decree gazette gallery."""
    return viewer_guid[:12]


def _decree_viewer_url(viewer_guid: str, lang: str) -> str:
    return f"/{lang}/sa/royal-decrees/{_decree_slug(viewer_guid)}/"


def render_royal_decree_gallery(viewer_guid: str, pages: list[dict], references: list[dict], lang: str) -> str:
    """Gallery page showing the Umm Al-Qura gazette JPG scans for one Royal Decree
    (as linked from boe.gov.sa). `references` = list of {act_id, article_number,
    decree, decree_date_hijri, effective_date_hijri} pointing BACK to the articles
    this decree amends.
    """
    path = _decree_viewer_url(viewer_guid, lang)
    other_lang = "ar" if lang == "en" else "en"
    other_path = _decree_viewer_url(viewer_guid, other_lang)
    # Most descriptive piece we have is the decree number — reuse from any reference
    decree = normalize_decree(references[0].get("decree") if references else "", lang)
    decree_date = references[0].get("decree_date_hijri") if references else ""
    effective_date = references[0].get("effective_date_hijri") if references else ""
    title = t(lang, f"Royal Decree {decree}", f"المرسوم الملكي {decree}") if decree else "Royal Decree"
    home_crumb = t(lang, "Home", "الرئيسية")

    # Refs block: list each article this decree touched, grouped by act
    by_act: dict[str, list[dict]] = {}
    for ref in references:
        by_act.setdefault(ref.get("act_id", ""), []).append(ref)
    refs_html_parts = []
    for aid, refs in by_act.items():
        # Only Labor Law for now — direct link
        if aid == "sa-labor-law":
            items = []
            for r in sorted(refs, key=lambda x: x.get("article_number") or 0):
                n = r.get("article_number")
                items.append(
                    f'<li><a href="/{lang}/sa/labor/law/article-{n}/">{t(lang, f"Article {n}", f"المادة {n}")}</a></li>'
                )
            heading = t(lang, "Articles amended by this decree", "المواد المُعدَّلة بهذا المرسوم")
            refs_html_parts.append(
                f'<section class="decree-refs"><h3>{heading} ({len(items)})</h3><ul>{"".join(items)}</ul></section>'
            )

    # Image gallery
    page_html = []
    for p in sorted(pages, key=lambda x: x.get("page", 0)):
        n = p.get("page", 0)
        img_url = f"/decrees/{viewer_guid}/page-{n:03d}.jpg"
        page_html.append(
            f'<figure class="decree-page">'
            f'<img src="{img_url}" alt="{t(lang, f"Page {n}", f"صفحة {n}")}" loading="lazy"/>'
            f'<figcaption>{t(lang, f"Page {n}", f"صفحة {n}")}</figcaption>'
            f'</figure>'
        )
    gallery_html = f'<div class="decree-gallery">{"".join(page_html)}</div>'

    meta_bits = []
    if decree:
        meta_bits.append(f'<span class="am-decree">{esc(decree)}</span>')
    if decree_date:
        g = hijri_to_gregorian(decree_date)
        g_html = f' <span class="am-gregorian">({esc(g)})</span>' if g else ""
        meta_bits.append(f'<span>{t(lang, "issued", "صدر")}: <code>{esc(decree_date)}H</code>{g_html}</span>')
    if effective_date:
        g = hijri_to_gregorian(effective_date)
        g_html = f' <span class="am-gregorian">({esc(g)})</span>' if g else ""
        meta_bits.append(f'<span>{t(lang, "effective", "نافذ")}: <code>{esc(effective_date)}H</code>{g_html}</span>')
    meta_html = '<p class="decree-meta">' + ' · '.join(meta_bits) + '</p>' if meta_bits else ''

    boe_link = f'{BOE_VIEWER_PREFIX}/BoeLaws/Laws/Viewer/{viewer_guid}'
    boe_html = (
        f'<p class="decree-source">{t(lang, "Official gazette scan archived for cross-border legal reference and citation stability. Primary viewer on boe.gov.sa:", "مسح رسمي للجريدة مؤرشف لضمان ثبات المرجعية والاستشهاد القانوني عبر الحدود. العارض الأصلي على boe.gov.sa:")} '
        f'<a href="{boe_link}" rel="noopener">boe viewer</a></p>'
        f'<p class="decree-disclaimer">{t(lang, "Unofficial archival reference. NizamLex is not affiliated with the Bureau of Experts, the Umm Al-Qura Gazette, or any Saudi government authority.", "مرجع أرشيفي غير رسمي. NizamLex ليست تابعة لهيئة الخبراء أو جريدة أم القرى أو أي جهة حكومية سعودية.")}</p>'
    )

    desc = t(
        lang,
        f"Royal Decree {decree} — original Umm Al-Qura Gazette scan, archived from the Bureau of Experts (boe.gov.sa).",
        f"المرسوم الملكي {decree} — مسح الجريدة الرسمية «أم القرى»، مؤرشف من هيئة الخبراء (boe.gov.sa).",
    )
    # Gallery wrapped in <details> so foreign readers get a compact page by
    # default (opening the scans is a deliberate action, not a wall of noise).
    gallery_block = (
        f'<details class="decree-gallery-wrap">'
        f'<summary>{t(lang, "Show gazette scan pages", "عرض صفحات المسح الرسمي")} '
        f'<span class="rel-count">({len(pages)})</span></summary>'
        f'{gallery_html}'
        f'</details>'
    ) if pages else ""

    return (
        head(title, lang, path, desc, noindex=True)
        + "</head>\n<body>\n"
        + masthead(lang, other_path)
        + '<div class="container">'
        + disclaimer(lang)
        + '<p class="crumb">'
        + f'<a href="/{lang}/">{home_crumb}</a> <span class="sep">›</span> '
        + f'<a href="/{lang}/sa/royal-decrees/">{t(lang, "Royal Decrees", "المراسيم الملكية")}</a> <span class="sep">›</span> '
        + f"<span>{esc(title)}</span>"
        + "</p>"
        + '<article class="article-page">'
        + f'<p class="title-sup">{t(lang, "Royal Decree", "مرسوم ملكي")}</p>'
        + f'<h1>{esc(title)}</h1>'
        + meta_html
        + boe_html
        + "".join(refs_html_parts)
        + gallery_block
        + "</article></div>"
        + footer_html(lang)
        + "</body></html>\n"
    )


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


def render_boe_act_page(enriched: dict, lang: str) -> str:
    """Single-page view of a boe-ingested act (Labor Law etc.)."""
    act = enriched["act"]
    cfg = BOE_ACTS.get(act["id"], {"group": "labor", "slug": "law"})
    group = cfg["group"]
    slug = cfg["slug"]
    arts = enriched["articles"]
    path = f"/{lang}/sa/{group}/{slug}/"
    other_path = f'/{"ar" if lang == "en" else "en"}/sa/{group}/{slug}/'
    title = act.get("title_en") if lang == "en" else act.get("title_ar")
    desc = t(
        lang,
        f"Full text of {act.get('title_en')} — {act.get('n_articles')} articles with per-article amendment history sourced from the Bureau of Experts.",
        f"النص الكامل لـ {act.get('title_ar')} — {act.get('n_articles')} مادة مع التعديلات لكل مادة من هيئة الخبراء.",
    )
    group_crumb = t(lang, GROUPS[group]["en"], GROUPS[group]["ar"])
    home_crumb = t(lang, "Home", "الرئيسية")

    nav_items = []
    for a in arts:
        n = a["number"]
        label = f"Art. {n}" if lang == "en" else f"م. {n}"
        pill = ""
        if a["status"] == "amended":
            pill = ' <span class="nav-pill">•</span>'
        elif a["status"] == "revoked":
            pill = ' <span class="nav-pill revoked">✕</span>'
        nav_items.append(f'<li><a href="#article-{n}">{label}{pill}</a></li>')
    nav_heading = t(lang, "Contents", "المحتويات")
    nav_html = (
        f'<nav class="law-nav" aria-label="{nav_heading}">'
        f"<h2>{nav_heading}</h2>"
        f'<ul>{"".join(nav_items)}</ul></nav>'
    )

    # Article inline blocks
    body_blocks = []
    translate_attr = ' translate="no"' if lang == "ar" else ""
    dir_attr = "rtl" if lang == "ar" else "ltr"
    for a in arts:
        n = a["number"]
        permalink = _boe_article_url(lang, group, slug, n)
        art_title = t(lang, f"Article {n}", f"المادة {n}")
        status_pill = _boe_status_pill(a["status"], lang)
        if lang == "en":
            body = (a.get("body_en") or "").strip()
            if not body:
                body = t(
                    lang,
                    "Unofficial machine translation is being prepared. The Arabic original text is authoritative.",
                    "",
                )
        else:
            body = a.get("body_ar") or ""
        body_blocks.append(
            f'<article class="article-inline" id="article-{n}">'
            f'<h3><a href="{permalink}">{esc(art_title)}</a> {status_pill} <span class="anchor">#</span></h3>'
            f'<div class="body" lang="{lang}" dir="{dir_attr}"{translate_attr}>{esc(body)}</div>'
            f'{_boe_amendment_timeline_html(a.get("amendments") or [], lang)}'
            f'</article>'
        )

    schema = {
        "@context": "https://schema.org",
        "@type": "Legislation",
        "@id": f"{BASE_URL}{path}",
        "legislationIdentifier": act.get("id"),
        "name": act.get("title_en"),
        "inLanguage": lang,
        "legislationJurisdiction": {"@type": "Country", "name": "Saudi Arabia", "identifier": "SA"},
        "legislationLegalForce": "https://schema.org/InForce",
        "url": f"{BASE_URL}{path}",
        "legislationType": "Statute",
        "legislationDateVersion": act.get("snapshot_date"),
        "dateModified": act.get("snapshot_date"),
        **({"isBasedOn": boe_viewer_url(act["id"])} if boe_viewer_url(act["id"]) else {}),
        "legislationPassedBy": {
            "@type": "GovernmentOrganization",
            "name": "Kingdom of Saudi Arabia",
        },
        "sdPublisher": {"@type": "Organization", "name": BRAND, "url": BASE_URL},
    }

    source_url = act.get("source_url") or ""
    boe_act_meta = {"official_source": source_url}

    return (
        head(title or act.get("id") or "", lang, path, desc)
        + f'<script type="application/ld+json">{json.dumps(schema, ensure_ascii=False)}</script>\n'
        + "</head>\n<body>\n"
        + masthead(lang, other_path)
        + '<div class="container">'
        + disclaimer(lang)
        + '<p class="crumb">'
        + f'<a href="/{lang}/">{home_crumb}</a> <span class="sep">›</span> '
        + f'<a href="/{lang}/sa/{group}/">{group_crumb}</a> <span class="sep">›</span> '
        + f"<span>{esc(title or '')}</span>"
        + "</p>"
        + '<div class="law-layout">'
        + nav_html
        + '<div class="law-body">'
        + f"<h1>{esc(title or '')}</h1>"
        + consolidation_banner(lang, act["id"])
        + (translation_badge(lang) if lang == "en" else "")
        + "".join(body_blocks)
        + "</div></div></div>"
        + footer_html(lang)
        + "</body></html>\n"
    )


def render_boe_article_page(article: dict, enriched: dict, lang: str) -> str:
    """Permalink page for one article of a boe-ingested act."""
    act = enriched["act"]
    cfg = BOE_ACTS.get(act["id"], {"group": "labor", "slug": "law"})
    group = cfg["group"]
    slug = cfg["slug"]
    n = article["number"]
    path = _boe_article_url(lang, group, slug, n)
    other_path = _boe_article_url("ar" if lang == "en" else "en", group, slug, n)
    act_title = act.get("title_en") if lang == "en" else act.get("title_ar")
    art_title = t(lang, f"Article {n}", f"المادة {n}")
    title_short = f"{art_title} — {act_title}"
    desc = t(
        lang,
        f"{act_title}, article {n}. Per-article amendment history from the Bureau of Experts.",
        f"{act_title}، المادة {n}. تاريخ التعديلات للمادة من هيئة الخبراء.",
    )
    group_crumb = t(lang, GROUPS[group]["en"], GROUPS[group]["ar"])
    home_crumb = t(lang, "Home", "الرئيسية")
    act_crumb = act_title
    status_pill = _boe_status_pill(article["status"], lang)

    translate_attr = ' translate="no"' if lang == "ar" else ""
    dir_attr = "rtl" if lang == "ar" else "ltr"
    if lang == "en":
        body = (article.get("body_en") or "").strip()
        if not body:
            body = "Unofficial machine translation is being prepared. The Arabic original text is authoritative."
    else:
        body = article.get("body_ar") or ""

    schema = {
        "@context": "https://schema.org",
        "@type": "Legislation",
        "@id": f"{BASE_URL}{path}",
        "legislationIdentifier": f"{act.get('id')}:Art-{n}",
        "name": f"{act.get('title_en')} — Article {n}",
        "inLanguage": lang,
        "legislationJurisdiction": {"@type": "Country", "name": "Saudi Arabia", "identifier": "SA"},
        "legislationLegalForce": "https://schema.org/InForce",
        "url": f"{BASE_URL}{path}",
        "legislationType": "Article",
        "legislationDateVersion": act.get("snapshot_date"),
        "dateModified": act.get("snapshot_date"),
        **({"isBasedOn": boe_viewer_url(act.get("id"))} if boe_viewer_url(act.get("id")) else {}),
        "isPartOf": {
            "@type": "Legislation",
            "@id": f"{BASE_URL}/{lang}/sa/{group}/{slug}/",
            "name": act.get("title_en"),
            "legislationIdentifier": act.get("id"),
        },
        "legislationPassedBy": {
            "@type": "GovernmentOrganization",
            "name": "Kingdom of Saudi Arabia",
        },
        "sdPublisher": {"@type": "Organization", "name": BRAND, "url": BASE_URL},
    }
    boe_act_meta = {"official_source": act.get("source_url") or ""}

    return (
        head(title_short, lang, path, desc, twins=True)
        + f'<script type="application/ld+json">{json.dumps(schema, ensure_ascii=False)}</script>\n'
        + "</head>\n<body>\n"
        + masthead(lang, other_path)
        + '<div class="container">'
        + disclaimer(lang)
        + '<p class="crumb">'
        + f'<a href="/{lang}/">{home_crumb}</a> <span class="sep">›</span> '
        + f'<a href="/{lang}/sa/{group}/">{group_crumb}</a> <span class="sep">›</span> '
        + f'<a href="/{lang}/sa/{group}/{slug}/">{esc(act_crumb or "")}</a> <span class="sep">›</span> '
        + f'<span>{esc(art_title)}</span>'
        + "</p>"
        + '<article class="article-page">'
        + f'<p class="title-sup">{esc(act_crumb or "")}</p>'
        + f'<h1>{esc(art_title)} {status_pill}{history_jump_button(lang) if article.get("amendments") else ""}</h1>'
        + consolidation_banner(lang, act["id"])
        + (translation_badge(lang) if lang == "en" else "")
        + f'<div class="body" lang="{lang}" dir="{dir_attr}"{translate_attr}>{esc(body)}</div>'
        + _article_history_html(article, act, lang)
        + _boe_amendment_timeline_html(article.get("amendments") or [], lang)
        + "</article></div>"
        + footer_html(lang)
        + "</body></html>\n"
    )


def render_group_landing_labor(lang: str, enriched: dict | None = None) -> str:
    path = f"/{lang}/sa/labor/"
    other_path = f'/{"ar" if lang == "en" else "en"}/sa/labor/'
    hero_h = t(lang, GROUPS["labor"]["en"], GROUPS["labor"]["ar"])
    p = t(
        lang,
        "Saudi Labor Law M/51 and related employment regulation, sourced from the Bureau of Experts (laws.boe.gov.sa) with per-article amendment popup history and primary-source links to each Royal Decree. The body text reflects what BOE serves; subsequent amendments are listed under each article.",
        "نظام العمل السعودي م/51 وما يرتبط به من لوائح العمل، مصدره هيئة الخبراء (laws.boe.gov.sa) مع تاريخ التعديلات في النوافذ المنبثقة لكل مادة وروابط المصدر الأولي لكل مرسوم ملكي. النص المعروض هو ما تقدمه هيئة الخبراء؛ التعديلات اللاحقة مدرجة تحت كل مادة.",
    )
    tiles = []
    if enriched:
        act = enriched["act"]
        act_title = act.get("title_en") if lang == "en" else act.get("title_ar")
        tiles.append(
            f'<li><a href="/{lang}/sa/labor/law/">'
            f'<strong>{esc(act_title or "")}</strong>'
            f'<span class="tile-meta">{act.get("n_articles", 0)} {t(lang, "articles", "مادة")} · {t(lang, "snapshot", "تاريخ النسخة")} {esc(act.get("snapshot_date") or "")}</span>'
            f'</a></li>'
        )
    title = hero_h
    home_crumb = t(lang, "Home", "الرئيسية")

    return (
        head(title, lang, path, esc(p))
        + "</head><body>"
        + masthead(lang, other_path)
        + '<div class="container">'
        + disclaimer(lang)
        + '<p class="crumb">'
        + f'<a href="/{lang}/">{home_crumb}</a> <span class="sep">›</span> '
        + f"<span>{esc(hero_h)}</span>"
        + "</p>"
        + f'<h1>{esc(hero_h)}</h1>'
        + f'<p class="lede">{esc(p)}</p>'
        + f'<ul class="act-list">{"".join(tiles)}</ul>'
        + "</div>"
        + footer_html(lang)
        + "</body></html>\n"
    )


def render_group_landing_rett(lang: str) -> str:
    path = f"/{lang}/sa/rett/"
    other_path = f'/{"ar" if lang == "en" else "en"}/sa/rett/'
    hero_h = t(lang, GROUPS["rett"]["en"], GROUPS["rett"]["ar"])
    p = t(
        lang,
        "Saudi Real Estate Transaction Tax Law and its Implementing Regulations.",
        "نظام ضريبة التصرفات العقارية السعودي ولائحته التنفيذية.",
    )
    acts_en = [
        ("RETT Law", "/en/sa/rett/law/", True, "20 articles"),
        ("RETT Implementing Regulations", "/en/sa/rett/ir/", True, "15 articles"),
    ]
    acts_ar = [
        ("نظام ضريبة التصرفات العقارية", "/ar/sa/rett/law/", True, "20 مادة"),
        ("اللائحة التنفيذية", "/ar/sa/rett/ir/", True, "15 مادة"),
    ]
    acts = acts_en if lang == "en" else acts_ar
    items = []
    for name, href, active, note in acts:
        items.append(
            f'<li><span class="name"><a href="{href}">{esc(name)}</a></span>'
            f'<span class="count">{esc(note)}</span></li>'
        )
    home_crumb = t(lang, "Home", "الرئيسية")
    return (
        head(hero_h, lang, path)
        + "</head>\n<body>\n"
        + masthead(lang, other_path)
        + '<div class="container">'
        + disclaimer(lang)
        + '<p class="crumb">'
        + f'<a href="/{lang}/">{home_crumb}</a> <span class="sep">›</span> '
        + f"<span>{esc(hero_h)}</span>"
        + "</p>"
        + '<section class="hero">'
        + f"<h1>{esc(hero_h)}</h1>"
        + f"<p>{esc(p)}</p>"
        + "</section>"
        + f'<ul class="act-list">{"".join(items)}</ul>'
        + "</div>"
        + footer_html(lang)
        + "</body></html>\n"
    )


def _render_group_landing(lang: str, group: str, hero_p_en: str, hero_p_ar: str,
                         acts_en: list[tuple[str, str, str]], acts_ar: list[tuple[str, str, str]]) -> str:
    """Generic group landing for new 2026-12-22 groups (income-tax/excise/zakat).

    Each act entry: (name, href, note_text). All entries are assumed active.
    """
    path = f"/{lang}/sa/{group}/"
    other_path = f'/{"ar" if lang == "en" else "en"}/sa/{group}/'
    hero_h = t(lang, GROUPS[group]["en"], GROUPS[group]["ar"])
    p = t(lang, hero_p_en, hero_p_ar)
    acts = acts_en if lang == "en" else acts_ar
    items = []
    for name, href, note in acts:
        items.append(
            f'<li><span class="name"><a href="{href}">{esc(name)}</a></span>'
            f'<span class="count">{esc(note)}</span></li>'
        )
    home_crumb = t(lang, "Home", "الرئيسية")
    return (
        head(hero_h, lang, path)
        + "</head>\n<body>\n"
        + masthead(lang, other_path)
        + '<div class="container">'
        + disclaimer(lang)
        + '<p class="crumb">'
        + f'<a href="/{lang}/">{home_crumb}</a> <span class="sep">›</span> '
        + f"<span>{esc(hero_h)}</span>"
        + "</p>"
        + '<section class="hero">'
        + f"<h1>{esc(hero_h)}</h1>"
        + f"<p>{esc(p)}</p>"
        + "</section>"
        + f'<ul class="act-list">{"".join(items)}</ul>'
        + "</div>"
        + footer_html(lang)
        + "</body></html>\n"
    )


def render_group_landing_income_tax(lang: str) -> str:
    return _render_group_landing(
        lang, "income-tax",
        "Saudi Income Tax Law, its Implementing Regulations, and the Transfer Pricing Bylaws.",
        "نظام ضريبة الدخل السعودي ولائحته التنفيذية وتعليمات تسعير المعاملات.",
        [
            ("Income Tax Law", "/en/sa/income-tax/law/", "69 articles"),
            ("Income Tax Implementing Regulations", "/en/sa/income-tax/ir/", "75 articles"),
            ("Transfer Pricing Bylaws", "/en/sa/income-tax/tp/", "27 articles"),
        ],
        [
            ("نظام ضريبة الدخل", "/ar/sa/income-tax/law/", "69 مادة"),
            ("اللائحة التنفيذية لنظام ضريبة الدخل", "/ar/sa/income-tax/ir/", "75 مادة"),
            ("تعليمات تسعير المعاملات", "/ar/sa/income-tax/tp/", "27 مادة"),
        ],
    )


def render_group_landing_excise(lang: str) -> str:
    return _render_group_landing(
        lang, "excise",
        "Saudi Excise Tax Law and its Implementing Regulations (tobacco, sweetened beverages, energy drinks).",
        "نظام الضريبة الانتقائية السعودي ولائحته التنفيذية (التبغ والمشروبات المحلاة ومشروبات الطاقة).",
        [
            ("Excise Tax Law", "/en/sa/excise/law/", "30 articles"),
            ("Excise Tax Implementing Regulations", "/en/sa/excise/ir/", "67 articles"),
        ],
        [
            ("نظام الضريبة الانتقائية", "/ar/sa/excise/law/", "30 مادة"),
            ("اللائحة التنفيذية للضريبة الانتقائية", "/ar/sa/excise/ir/", "67 مادة"),
        ],
    )


def render_group_landing_zakat(lang: str) -> str:
    return _render_group_landing(
        lang, "zakat",
        "Saudi Zakat — Royal Decree M/40 and the Implementing Regulations for Zakat Collection.",
        "الزكاة في المملكة العربية السعودية — المرسوم الملكي م/40 واللائحة التنفيذية لجباية الزكاة.",
        [
            ("Zakat Royal Decree M/40", "/en/sa/zakat/decree/", "3 articles"),
            ("Zakat Implementing Regulations", "/en/sa/zakat/ir/", "128 articles"),
        ],
        [
            ("مرسوم ملكي م/40 بشأن جباية الزكاة", "/ar/sa/zakat/decree/", "3 مادة"),
            ("اللائحة التنفيذية لجباية الزكاة", "/ar/sa/zakat/ir/", "128 مادة"),
        ],
    )


# ============================================================
# NZML-037: verified GSTC decisions (full text).
# ============================================================


def render_verified_decision(d: dict, lang: str) -> str:
    """Full-text decision page. AR verbatim (PDPL-cleaned); EN = short summary
    only until MT batch is approved."""
    did = d["id"]
    path = f"/{lang}/sa/disputes/verified-decisions/{did}/"
    other_path = f'/{"ar" if lang == "en" else "en"}/sa/disputes/verified-decisions/{did}/'
    dec_num = d.get("decision_number") or did
    date = esc(d.get("date") or "")
    outcome = esc(d.get("outcome") or "")
    tags = d.get("topic_tags") or []
    principle = esc(d.get("appellate_principle") or "")
    body_ar = bidi_safe(d.get("body_ar") or "")
    summary_ar = esc(d.get("summary_ar") or "")
    summary_en = esc(d.get("summary_en") or "")
    src_url = esc(d.get("source_url") or "")
    sha = esc(d.get("sha256") or "")[:12]
    body_en = (d.get("body_en") or "").strip()

    title = t(lang, f"GSTC decision {dec_num}", f"قرار لجنة ضريبية {dec_num}")
    home_crumb = t(lang, "Home", "الرئيسية")
    disp_crumb = t(lang, "Tax Disputes", "المنازعات الضريبية")
    verif_crumb = t(lang, "Verified decisions", "القرارات المعتمدة")

    # Attribution block (every decision page carries this, per docs/decision-policy-m169.md).
    attribution = (
        f'<p class="meta-line">'
        f'<span>{t(lang, "Source", "المصدر")}: '
        f'<a href="{src_url}" rel="noopener">GSTC compendium (PDF)</a></span>'
        f'<span class="dot">·</span>'
        f'<span>SHA256: <code>{sha}…</code></span>'
        f'<span class="dot">·</span>'
        f'<span>{t(lang, "Decision", "القرار")}: {esc(dec_num)}</span>'
        f'<span class="dot">·</span>'
        f'<span>{t(lang, "Date", "التاريخ")}: {date}</span>'
        f'</p>'
    )

    # Tags
    tag_html = ""
    if tags:
        tag_items = "".join(f'<span class="tag">{esc(x)}</span>' for x in tags)
        tag_html = f'<p class="tag-row">{tag_items}</p>'

    # AR body (verbatim, white-space preserved)
    ar_block = (
        f'<section class="ar-verbatim">'
        f'<h2>{t(lang, "Decision text (Arabic, verbatim)", "نص القرار (باللغة العربية، النص الأصلي)")}</h2>'
        f'<div class="body body-ar" lang="ar" dir="rtl" translate="no">{esc(body_ar)}</div>'
        f'</section>'
    )

    # Appellate principle extract
    principle_block = ""
    if principle:
        principle_block = (
            f'<section class="principle">'
            f'<h2>{t(lang, "Appellate principle", "المبدأ الاستئنافي")}</h2>'
            f'<blockquote lang="ar" dir="rtl" translate="no">{principle}</blockquote>'
            f'</section>'
        )

    # EN section: summary + (if NZML-039 MT present) full unofficial-MT body
    en_block = ""
    if lang == "en":
        if body_en:
            # Strip Haiku's markdown emphasis (**bold**, __italic__) — noisy for legal text.
            body_en_clean = re.sub(r"\*\*(.+?)\*\*", r"\1", body_en)
            body_en_clean = re.sub(r"__(.+?)__", r"\1", body_en_clean)
            en_block = (
                f'<section class="en-summary">'
                f'<h2>Summary (English)</h2>'
                f'<p>{summary_en}</p>'
                f'</section>'
                f'<section class="en-full">'
                f'<h2>Decision text (English, unofficial machine translation)</h2>'
                f'<div class="body body-en" lang="en" dir="ltr">{esc(body_en_clean)}</div>'
                f'<p class="translation-badge" style="margin:12px 0 0">Unofficial machine translation (Claude Haiku 4.5). '
                f'The Arabic original always prevails on any discrepancy.</p>'
                f'</section>'
            )
        else:
            en_block = (
                f'<section class="en-summary">'
                f'<h2>Summary (English)</h2>'
                f'<p>{summary_en}</p>'
                f'<p class="translation-badge" style="margin:0">Unofficial machine translation of the full decision text is not yet published; '
                f'this short abstract is the only English content for this decision. The Arabic original prevails.</p>'
                f'</section>'
            )
    else:
        # On AR page, surface summary_ar as a "خلاصة" box above the body
        if summary_ar:
            en_block = (
                f'<section class="en-summary">'
                f'<h2>خلاصة</h2>'
                f'<p>{summary_ar}</p>'
                f'</section>'
            )

    # Compliance footer
    policy_link = t(lang, "Policy", "السياسة")
    rollback_note = t(
        lang,
        "Reproduced under KSA Copyright Law M/169 Art 4 ¶2 exclusion for decisions of administrative and quasi-judicial committees (Royal Decree M/169 of 14/08/1447 AH, replacing the repealed M/41). "
        "PDPL-redacted at source. Rollback triggers listed in the project policy. ",
        "منشور وفقًا لاستثناء قانون حقوق المؤلف السعودي (م/169) المادة الرابعة، الفقرة الثانية لقرارات اللجان الإدارية وشبه القضائية (المرسوم الملكي م/169 بتاريخ 1447/08/14هـ، المحل لنظام م/41). "
        "جرت معالجة البيانات الشخصية عند المصدر. محفزات التراجع في سياسة المشروع. ",
    )

    schema = {
        "@context": "https://schema.org",
        "@type": "DigitalDocument",
        "identifier": did,
        "inLanguage": lang,
        "name": title,
        "url": f"{BASE_URL}{path}",
        "datePublished": d.get("date"),
        "about": "Saudi tax dispute decision",
        "isBasedOn": {
            "@type": "DigitalDocument",
            "url": d.get("source_url"),
            "sha256": d.get("sha256"),
        },
        "sdPublisher": {"@type": "Organization", "name": BRAND, "url": BASE_URL},
    }

    return (
        head(title, lang, path, principle[:160] or summary_en[:160], twins=True)
        + f'<script type="application/ld+json">{json.dumps(schema, ensure_ascii=False)}</script>\n'
        + "</head>\n<body>\n"
        + masthead(lang, other_path)
        + '<div class="container">'
        + disclaimer(lang)
        + '<p class="crumb">'
        + f'<a href="/{lang}/">{home_crumb}</a> <span class="sep">›</span> '
        + f'<a href="/{lang}/sa/disputes/">{disp_crumb}</a> <span class="sep">›</span> '
        + f'<a href="/{lang}/sa/disputes/verified-decisions/">{verif_crumb}</a> <span class="sep">›</span> '
        + f"<span>{esc(dec_num)}</span>"
        + "</p>"
        + '<article class="article-page">'
        + f'<p class="title-sup">GSTC · {esc(d.get("committee_level") or "")}</p>'
        + f"<h1>{esc(title)}</h1>"
        + attribution
        + tag_html
        + en_block
        + principle_block
        + ar_block
        + f'<p class="source-note" style="margin-top:36px">{rollback_note} '
        f'<a href="/{lang}/about/#decisions-policy">{policy_link}</a></p>'
        + "</article></div>"
        + footer_html(lang)
        + "</body></html>\n"
    )


def render_verified_decisions_landing(decisions: list, lang: str) -> str:
    path = f"/{lang}/sa/disputes/verified-decisions/"
    other_path = f'/{"ar" if lang == "en" else "en"}/sa/disputes/verified-decisions/'
    hero_h = t(lang, "Verified GSTC decisions (full text)", "القرارات المعتمدة للجان الضريبية (النص الكامل)")
    p = t(
        lang,
        f"{len(decisions)} VAT-related decisions, each verified from the official GSTC compendium (SHA256-pinned, PDPL-redacted at source). Full Arabic text is reproduced; English summaries only — unofficial machine translations will be added as a batch.",
        f"{len(decisions)} قرارًا ضريبيًا، كل منها معتمد من مجموعة GSTC الرسمية (مُثبَّت بـ SHA256، معالجة البيانات الشخصية عند المصدر). النص العربي الكامل منسوخ؛ الملخصات بالإنجليزية فقط.",
    )
    home_crumb = t(lang, "Home", "الرئيسية")
    disp_crumb = t(lang, "Tax Disputes", "المنازعات الضريبية")

    # sort by date desc
    sorted_dec = sorted(decisions, key=lambda x: x.get("date") or "", reverse=True)
    rows = []
    for d in sorted_dec:
        did = d["id"]
        date = esc(d.get("date") or "")
        dec_num = esc(d.get("decision_number") or did)
        principle = esc((d.get("appellate_principle") or "")[:160])
        href = f"/{lang}/sa/disputes/verified-decisions/{did}/"
        principle_html = f' — <span style="color:var(--muted)">{principle}</span>' if principle else ""
        rows.append(
            f'<li><span class="name">'
            f'<a href="{href}">{dec_num}</a>'
            f'{principle_html}'
            f'</span>'
            f'<span class="count">{date}</span></li>'
        )
    return (
        head(hero_h, lang, path, "")
        + "</head>\n<body>\n"
        + masthead(lang, other_path)
        + '<div class="container">'
        + disclaimer(lang)
        + '<p class="crumb">'
        + f'<a href="/{lang}/">{home_crumb}</a> <span class="sep">›</span> '
        + f'<a href="/{lang}/sa/disputes/">{disp_crumb}</a> <span class="sep">›</span> '
        + f"<span>{esc(hero_h)}</span>"
        + "</p>"
        + '<section class="hero">'
        + f"<h1>{esc(hero_h)}</h1>"
        + f"<p>{esc(p)}</p>"
        + "</section>"
        + f'<ul class="act-list">{"".join(rows)}</ul>'
        + "</div>"
        + footer_html(lang)
        + "</body></html>\n"
    )


def render_group_landing_disputes(lang: str, n_decisions: int) -> str:
    path = f"/{lang}/sa/disputes/"
    other_path = f'/{"ar" if lang == "en" else "en"}/sa/disputes/'
    hero_h = t(lang, GROUPS["disputes"]["en"], GROUPS["disputes"]["ar"])
    p = t(
        lang,
        "Rules of procedure for Saudi tax dispute committees (GSTC) and published decisions.",
        "قواعد عمل لجان تسوية الخلافات الضريبية (GSTC) والقرارات المنشورة.",
    )
    acts_en = [
        ("GSTC Working Rules", "/en/sa/disputes/gstc-rules/", True, "9 articles"),
        ("GSTC Committee Rules", "/en/sa/disputes/gstc-committee-rules/", True, "51 articles"),
        ("Verified GSTC decisions (full text)", "/en/sa/disputes/verified-decisions/", True, "543 decisions"),
        ("GSTC decision abstracts (older)", "/en/sa/disputes/decisions/", True, f"{n_decisions} abstracts"),
    ]
    acts_ar = [
        ("قواعد عمل الأمانة العامة للجان الضريبية", "/ar/sa/disputes/gstc-rules/", True, "9 مادة"),
        ("قواعد عمل لجان الفصل", "/ar/sa/disputes/gstc-committee-rules/", True, "51 مادة"),
        ("القرارات المعتمدة (النص الكامل)", "/ar/sa/disputes/verified-decisions/", True, "543 قرارًا"),
        ("ملخصات قرارات اللجان", "/ar/sa/disputes/decisions/", True, f"{n_decisions} ملخصًا"),
    ]
    acts = acts_en if lang == "en" else acts_ar
    items = []
    for name, href, active, note in acts:
        items.append(
            f'<li><span class="name"><a href="{href}">{esc(name)}</a></span>'
            f'<span class="count">{esc(note)}</span></li>'
        )
    home_crumb = t(lang, "Home", "الرئيسية")
    return (
        head(hero_h, lang, path)
        + "</head>\n<body>\n"
        + masthead(lang, other_path)
        + '<div class="container">'
        + disclaimer(lang)
        + '<p class="crumb">'
        + f'<a href="/{lang}/">{home_crumb}</a> <span class="sep">›</span> '
        + f"<span>{esc(hero_h)}</span>"
        + "</p>"
        + '<section class="hero">'
        + f"<h1>{esc(hero_h)}</h1>"
        + f"<p>{esc(p)}</p>"
        + "</section>"
        + f'<ul class="act-list">{"".join(items)}</ul>'
        + "</div>"
        + footer_html(lang)
        + "</body></html>\n"
    )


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
) -> None:
    """Write `.json` + `.md` bilingual twins for one logical article."""
    json_path, md_path = _twin_disk_paths(en_lang_path)
    canonical_url = f"{BASE_URL}{en_lang_path}"
    primary = boe_viewer_url(act_id) or ""
    sha = _ar_body_sha256(body_ar)
    citation = (
        f"{act_name_en} (Royal Decree No. {royal_decree} of {decree_hijri}H), "
        f"Art. {article_number} — {canonical_url}"
    )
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
        "legal_force": "InForce",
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
        f"> **Royal Decree:** {royal_decree} of {decree_hijri}H",
        f"> **Snapshot:** {snapshot_date} · **Authoritative language:** Arabic",
    ]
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


def main() -> None:
    data = json.loads(ENRICHED.read_text())
    decisions = json.loads(DECISIONS.read_text())
    articles = data["articles"]
    act_meta = data["act"]
    total = len(articles)

    write(SITE / "static" / "style.css", STYLE_CSS)
    write(SITE / "static" / "theme.js", THEME_JS)
    write(SITE / "static" / "app.js", APP_JS)
    # Favicon — inline SVG, scales to any resolution, dark/light aware via currentColor.
    # Mark: Georgia-serif "N" (matches body type on article pages) + accent-color dot.
    # Deliberate: no glyph that could read as governmental (no scales, no crown, no shield).
    favicon_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        '<rect width="64" height="64" rx="10" fill="#0f1419"/>'
        '<text x="32" y="46" text-anchor="middle" font-family="Georgia, serif" '
        'font-size="42" font-weight="700" fill="#e6e8eb">N</text>'
        '<circle cx="48" cy="45" r="3.5" fill="#6aa9ff"/>'
        "</svg>"
    )
    write(SITE / "static" / "favicon.svg", favicon_svg)

    for lang in ("en", "ar"):
        write(SITE / lang / "index.html", render_home(lang))
        write(SITE / lang / "about" / "index.html", render_about(lang))
        write(SITE / lang / "updates" / "index.html", render_updates(lang))
        write(SITE / lang / "sa" / "vat" / "index.html", render_group_landing(lang))
        write(
            SITE / lang / "sa" / "vat" / "law" / "index.html",
            render_law_page(articles, lang, act_meta, decisions),
        )

    for art in articles:
        n = art["article_number"]
        for lang in ("en", "ar"):
            write(
                SITE / lang / "sa" / "vat" / "law" / f"article-{n}" / "index.html",
                render_article_page(art, lang, total, decisions, act_meta),
            )
        # NZML-065 b.4: bilingual twin pair, once per logical article,
        # canonical under EN tree (both EN and AR HTML point here).
        write_article_twins(
            en_lang_path=f"/en/sa/vat/law/article-{n}/",
            act_id=VAT_LAW_ACT_ID,
            act_name_en="Value Added Tax Law",
            act_name_ar="نظام ضريبة القيمة المضافة",
            royal_decree="M/113",
            decree_hijri="1438",
            article_number=n,
            title_ar=art.get("title_ar") or "",
            title_en=art.get("title_en") or "",
            body_ar=art.get("body_ar") or "",
            body_en=art.get("body_en") or "",
            body_en_source=art.get("body_en_source"),
            amendments=art.get("amendments"),
            snapshot_date=act_meta.get("version_date") or "2026-12-22",
            legislation_identifier=f"SA:RD:M/113-1438H:Art-{n}",
            group="vat",
            slug="law",
        )

    # Decisions moved from /sa/vat/decisions/ to /sa/disputes/decisions/ (2026-12-21)
    # Old URLs 301 → new via Zone Redirect Rule in CF (ruleset separate).
    for lang in ("en", "ar"):
        write(
            SITE / lang / "sa" / "disputes" / "decisions" / "index.html",
            render_decisions_landing(decisions, lang),
        )
    for did, meta in decisions.items():
        slug = did.lower()
        write(
            SITE / "en" / "sa" / "disputes" / "decisions" / slug / "index.html",
            render_decision(did, meta),
        )

    # Phase 2A acts (6 text-layer acts, 192 articles total) — new 2026-12-21.
    phase2a_enriched = {}
    for act_id in PHASE2A_ACTS:
        p = ROOT / "data" / "extracted" / f"{act_id}.phase2a.json"
        if not p.exists():
            print(f"[warn] {act_id}: {p} missing — skipping")
            continue
        phase2a_enriched[act_id] = json.loads(p.read_text())

    for act_id, enriched in phase2a_enriched.items():
        act = enriched["act"]
        group = act["group"]
        slug = act["slug"]
        for lang in ("en", "ar"):
            # Long act page
            write(
                SITE / lang / "sa" / group / slug / "index.html",
                render_phase2a_act_page(enriched, lang, decisions),
            )
            # Article permalinks
            for a in enriched["articles"]:
                k = a["article_key"]
                sub = f"article-{k}" if (isinstance(a["article_number"], int) or k.isdigit()) else k
                write(
                    SITE / lang / "sa" / group / slug / sub / "index.html",
                    render_phase2a_article_page(a, enriched, lang, decisions),
                )
        # NZML-065 b.4: one twin pair per logical article (outside lang loop).
        for a in enriched["articles"]:
            k = a["article_key"]
            sub = f"article-{k}" if (isinstance(a["article_number"], int) or k.isdigit()) else k
            write_article_twins(
                en_lang_path=f"/en/sa/{group}/{slug}/{sub}/",
                act_id=act["id"],
                act_name_en=act.get("name_en") or act["id"],
                act_name_ar=act.get("name_ar") or "",
                royal_decree=act.get("royal_decree") or "",
                decree_hijri=act.get("decree_date_hijri") or "",
                article_number=a.get("article_number") or k,
                title_ar=a.get("title_ar") or "",
                title_en=a.get("title_en") or "",
                body_ar=a.get("body_ar") or "",
                body_en=a.get("body_en") or "",
                body_en_source=a.get("body_en_source"),
                amendments=a.get("amendments"),
                snapshot_date=act.get("effective_date") or "2026-12-22",
                legislation_identifier=f"{act['id']}:Art-{k}",
                group=group,
                slug=slug,
            )

    # NZML-043: boe-ingested acts (Labor Law first). Each act is a JSON emitted
    # by src/parse/parse_boe_popups.py; we render a single-page view + per-article
    # permalinks and the "/sa/labor/" group landing.
    boe_enriched = {}
    for act_id, cfg in BOE_ACTS.items():
        fname = cfg["file"] if isinstance(cfg, dict) else cfg
        p = ROOT / "data" / "extracted" / fname
        if not p.exists():
            print(f"[warn] {act_id}: {p} missing — skipping")
            continue
        boe_enriched[act_id] = json.loads(p.read_text())

    for act_id, enriched in boe_enriched.items():
        cfg = BOE_ACTS[act_id]
        group, slug = cfg["group"], cfg["slug"]
        for lang in ("en", "ar"):
            write(
                SITE / lang / "sa" / group / slug / "index.html",
                render_boe_act_page(enriched, lang),
            )
            for a in enriched["articles"]:
                write(
                    SITE / lang / "sa" / group / slug / f"article-{a['number']}" / "index.html",
                    render_boe_article_page(a, enriched, lang),
                )
        # NZML-065 b.4: one twin pair per logical article (outside lang loop).
        act = enriched["act"]
        for a in enriched["articles"]:
            n = a["number"]
            rd = act.get("royal_decree") or ""
            decree_h = act.get("decree_date_hijri") or ""
            hijri_year = decree_h.split("/")[0] if decree_h else ""
            write_article_twins(
                en_lang_path=f"/en/sa/{group}/{slug}/article-{n}/",
                act_id=act_id,
                act_name_en=act.get("title_en") or act_id,
                act_name_ar=act.get("title_ar") or "",
                royal_decree=rd,
                decree_hijri=decree_h,
                article_number=n,
                title_ar=a.get("title_ar") or "",
                title_en=a.get("title_en") or "",
                body_ar=a.get("body_ar") or "",
                body_en=a.get("body_en") or "",
                body_en_source=a.get("body_en_source"),
                amendments=a.get("amendments"),
                snapshot_date=act.get("snapshot_date") or "2026-12-23",
                legislation_identifier=(
                    f"SA:RD:{rd}-{hijri_year}H:Art-{n}" if rd and hijri_year else f"{act_id}:Art-{n}"
                ),
                group=group,
                slug=slug,
            )
    # Group landings for boe-ingested groups. labor has a richer landing with tile;
    # others use the generic helper.
    labor_enriched = boe_enriched.get("sa-labor-law")
    for lang in ("en", "ar"):
        write(SITE / lang / "sa" / "labor" / "index.html", render_group_landing_labor(lang, labor_enriched))
        if "sa-pdpl" in boe_enriched:
            pdpl = boe_enriched["sa-pdpl"]["act"]
            write(SITE / lang / "sa" / "data-protection" / "index.html", _render_group_landing(
                lang, "data-protection",
                "Saudi Personal Data Protection Law (PDPL) and per-article amendment history from the Bureau of Experts.",
                "نظام حماية البيانات الشخصية السعودي (PDPL) مع تاريخ التعديلات لكل مادة من هيئة الخبراء.",
                [("Personal Data Protection Law", "/en/sa/data-protection/law/", f"{pdpl['n_articles']} articles")],
                [("نظام حماية البيانات الشخصية", "/ar/sa/data-protection/law/", f"{pdpl['n_articles']} مادة")],
            ))
        if "sa-arbitration-law" in boe_enriched:
            arb = boe_enriched["sa-arbitration-law"]["act"]
            en_tiles = [("Arbitration Law", "/en/sa/arbitration/law/", f"{arb['n_articles']} articles")]
            ar_tiles = [("نظام التحكيم", "/ar/sa/arbitration/law/", f"{arb['n_articles']} مادة")]
            if "sa-arbitration-ir" in boe_enriched:
                ir = boe_enriched["sa-arbitration-ir"]["act"]
                en_tiles.append(("Implementing Regulation", "/en/sa/arbitration/ir/", f"{ir['n_articles']} articles"))
                ar_tiles.append(("اللائحة التنفيذية", "/ar/sa/arbitration/ir/", f"{ir['n_articles']} مادة"))
            write(SITE / lang / "sa" / "arbitration" / "index.html", _render_group_landing(
                lang, "arbitration",
                "Saudi Arbitration Law (M/34, 2012) and its Implementing Regulation — per-article amendment history from the Bureau of Experts.",
                "نظام التحكيم السعودي (م/34، 2012) ولائحته التنفيذية مع تاريخ التعديلات لكل مادة من هيئة الخبراء.",
                en_tiles, ar_tiles,
            ))
        if "sa-bankruptcy-law" in boe_enriched:
            bk = boe_enriched["sa-bankruptcy-law"]["act"]
            en_tiles = [("Bankruptcy Law", "/en/sa/bankruptcy/law/", f"{bk['n_articles']} articles")]
            ar_tiles = [("نظام الإفلاس", "/ar/sa/bankruptcy/law/", f"{bk['n_articles']} مادة")]
            if "sa-bankruptcy-ir" in boe_enriched:
                ir = boe_enriched["sa-bankruptcy-ir"]["act"]
                en_tiles.append(("Implementing Regulations", "/en/sa/bankruptcy/ir/", f"{ir['n_articles']} articles"))
                ar_tiles.append(("اللائحة التنفيذية", "/ar/sa/bankruptcy/ir/", f"{ir['n_articles']} مادة"))
            write(SITE / lang / "sa" / "bankruptcy" / "index.html", _render_group_landing(
                lang, "bankruptcy",
                "Saudi Bankruptcy Law (M/50, 2018) and its Implementing Regulations — per-article amendment history from the Bureau of Experts.",
                "نظام الإفلاس السعودي (م/50، 2018) ولائحته التنفيذية مع تاريخ التعديلات لكل مادة من هيئة الخبراء.",
                en_tiles, ar_tiles,
            ))
        if "sa-commercial-court-law" in boe_enriched:
            cc = boe_enriched["sa-commercial-court-law"]["act"]
            write(SITE / lang / "sa" / "commercial-court" / "index.html", _render_group_landing(
                lang, "commercial-court",
                "Saudi Law of Commercial Courts (M/93, 2020) — consolidated text from the Bureau of Experts.",
                "نظام المحاكم التجارية السعودي (م/93، 2020) — النص الموحَّد من هيئة الخبراء.",
                [("Law of Commercial Courts", "/en/sa/commercial-court/law/", f"{cc['n_articles']} articles")],
                [("نظام المحاكم التجارية", "/ar/sa/commercial-court/law/", f"{cc['n_articles']} مادة")],
            ))

    # NZML-050 Option B — Royal Decree gazette gallery pages. Collect all unique
    # viewer_guids referenced by boe-ingested acts, write one gallery per decree
    # with cross-refs back to the amended articles, copy JPG scans from data/raw.
    decree_refs: dict[str, list[dict]] = {}
    for act_id, enriched in boe_enriched.items():
        act = enriched["act"]
        for a in enriched["articles"]:
            for am in a.get("amendments") or []:
                vurl = am.get("viewer_pdf_url") or ""
                m = re.search(r"/Viewer/([a-f0-9-]+)", vurl)
                if not m:
                    continue
                vg = m.group(1)
                decree_refs.setdefault(vg, []).append({
                    "act_id": act_id,
                    "article_number": a["number"],
                    "decree": am.get("decree"),
                    "decree_date_hijri": am.get("decree_date_hijri"),
                    "effective_date_hijri": am.get("effective_date_hijri"),
                })
    import shutil
    DECREES_SITE_DIR = SITE / "decrees"
    for vg, refs in decree_refs.items():
        amd_dir = DECREES_RAW / vg
        manifest_path = amd_dir / "manifest.json"
        if not manifest_path.exists():
            # Scan not yet downloaded — render an empty placeholder (just the
            # metadata + back-link). Harmless; replaced on next build when the
            # JPGs land.
            pages = []
        else:
            pages = json.loads(manifest_path.read_text()).get("pages") or []
        # Copy JPG files into site/decrees/<vg>/
        site_decree_dir = DECREES_SITE_DIR / vg
        site_decree_dir.mkdir(parents=True, exist_ok=True)
        for p in pages:
            src = amd_dir / f"page-{p['page']:03d}.jpg"
            dst = site_decree_dir / f"page-{p['page']:03d}.jpg"
            if src.exists() and (not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime):
                shutil.copy2(src, dst)
        # Write gallery HTML per language
        for lang in ("en", "ar"):
            html = render_royal_decree_gallery(vg, pages, refs, lang)
            write(SITE / lang / "sa" / "royal-decrees" / _decree_slug(vg) / "index.html", html)

    # NZML-037: full-text verified GSTC decisions (543, from sa-tax-ref/verified_vat_decisions.jsonl)
    verified_path = ROOT / "data" / "extracted" / "gstc-verified-decisions.json"
    verified_dec = []
    if verified_path.exists():
        verified_dec = json.loads(verified_path.read_text()).get("decisions", [])
        for lang in ("en", "ar"):
            write(
                SITE / lang / "sa" / "disputes" / "verified-decisions" / "index.html",
                render_verified_decisions_landing(verified_dec, lang),
            )
            for d in verified_dec:
                write(
                    SITE / lang / "sa" / "disputes" / "verified-decisions" / d["id"] / "index.html",
                    render_verified_decision(d, lang),
                )
        # NZML-065 b.4: one twin pair per logical decision (outside lang loop).
        for d in verified_dec:
            did = d["id"]
            write_decision_twins(
                en_lang_path=f"/en/sa/disputes/verified-decisions/{did}/",
                decision_id=did,
                title=d.get("title") or d.get("principle") or did,
                date=d.get("date") or "",
                body_ar=d.get("body_ar") or d.get("full_text_ar") or "",
                body_en=d.get("body_en") or "",
                statutes_cited=d.get("related_articles") or [],
                source_url=d.get("source_url") or "",
                source_sha256=d.get("sha256") or "",
                snapshot_date=d.get("snapshot_date") or "2026-12-22",
            )

    # New group landings
    for lang in ("en", "ar"):
        write(SITE / lang / "sa" / "rett" / "index.html", render_group_landing_rett(lang))
        write(
            SITE / lang / "sa" / "disputes" / "index.html",
            render_group_landing_disputes(lang, len(decisions)),
        )
        # 2026-12-22 Phase 2B wave group landings.
        write(SITE / lang / "sa" / "income-tax" / "index.html", render_group_landing_income_tax(lang))
        write(SITE / lang / "sa" / "excise" / "index.html", render_group_landing_excise(lang))
        write(SITE / lang / "sa" / "zakat" / "index.html", render_group_landing_zakat(lang))

    urls: list[str] = []
    today = "2026-12-21"
    # NZML-040: per-act snapshot_date → sitemap <lastmod> for act/article URLs.
    vat_snapshot = get_source_info(VAT_LAW_ACT_ID).get("snapshot_date") or today
    phase2a_snapshots = {
        act_id: (get_source_info(act_id).get("snapshot_date") or today)
        for act_id in phase2a_enriched.keys()
    }
    for lang in ("en", "ar"):
        urls.extend(
            [
                f"<url><loc>{BASE_URL}/{lang}/</loc><lastmod>{today}</lastmod></url>",
                f"<url><loc>{BASE_URL}/{lang}/about/</loc><lastmod>{today}</lastmod></url>",
                f"<url><loc>{BASE_URL}/{lang}/updates/</loc><lastmod>{today}</lastmod></url>",
                f"<url><loc>{BASE_URL}/{lang}/sa/vat/</loc><lastmod>{today}</lastmod></url>",
                f"<url><loc>{BASE_URL}/{lang}/sa/vat/law/</loc><lastmod>{vat_snapshot}</lastmod></url>",
                f"<url><loc>{BASE_URL}/{lang}/sa/rett/</loc><lastmod>{today}</lastmod></url>",
                f"<url><loc>{BASE_URL}/{lang}/sa/disputes/</loc><lastmod>{today}</lastmod></url>",
                f"<url><loc>{BASE_URL}/{lang}/sa/disputes/decisions/</loc><lastmod>{today}</lastmod></url>",
                f"<url><loc>{BASE_URL}/{lang}/sa/income-tax/</loc><lastmod>{today}</lastmod></url>",
                f"<url><loc>{BASE_URL}/{lang}/sa/excise/</loc><lastmod>{today}</lastmod></url>",
                f"<url><loc>{BASE_URL}/{lang}/sa/zakat/</loc><lastmod>{today}</lastmod></url>",
            ]
        )
        for art in articles:
            urls.append(
                f"<url><loc>{BASE_URL}/{lang}/sa/vat/law/article-{art['article_number']}/</loc><lastmod>{vat_snapshot}</lastmod></url>"
            )
        # Phase 2A acts + their articles — lastmod = per-act snapshot_date
        for act_id, enriched in phase2a_enriched.items():
            act = enriched["act"]
            lm = phase2a_snapshots.get(act_id, today)
            urls.append(
                f"<url><loc>{BASE_URL}/{lang}/sa/{act['group']}/{act['slug']}/</loc><lastmod>{lm}</lastmod></url>"
            )
            for a in enriched["articles"]:
                k = a["article_key"]
                sub = f"article-{k}" if (isinstance(a["article_number"], int) or k.isdigit()) else k
                urls.append(
                    f"<url><loc>{BASE_URL}/{lang}/sa/{act['group']}/{act['slug']}/{sub}/</loc><lastmod>{lm}</lastmod></url>"
                )
        # NZML-043 + 2026-12-22 wave 2 + NZML-063b: boe-ingested acts.
        # Dedupe group-landing emits (several acts can share the same group,
        # e.g. sa-arbitration-law + sa-arbitration-ir both under "arbitration").
        seen_groups: set[str] = set()
        for act_id, enriched in boe_enriched.items():
            cfg = BOE_ACTS[act_id]
            group, slug = cfg["group"], cfg["slug"]
            lm = get_source_info(act_id).get("snapshot_date") or today
            if group not in seen_groups:
                urls.append(f"<url><loc>{BASE_URL}/{lang}/sa/{group}/</loc><lastmod>{today}</lastmod></url>")
                seen_groups.add(group)
            urls.append(f"<url><loc>{BASE_URL}/{lang}/sa/{group}/{slug}/</loc><lastmod>{lm}</lastmod></url>")
            for a in enriched["articles"]:
                urls.append(f"<url><loc>{BASE_URL}/{lang}/sa/{group}/{slug}/article-{a['number']}/</loc><lastmod>{lm}</lastmod></url>")
    for did in decisions:
        slug = did.lower()
        urls.append(
            f"<url><loc>{BASE_URL}/en/sa/disputes/decisions/{slug}/</loc><lastmod>{today}</lastmod></url>"
        )
    # Verified decisions (NZML-037) — both EN and AR landings + per-decision pages
    for lang in ("en", "ar"):
        urls.append(
            f"<url><loc>{BASE_URL}/{lang}/sa/disputes/verified-decisions/</loc><lastmod>{today}</lastmod></url>"
        )
        for d in verified_dec:
            urls.append(
                f"<url><loc>{BASE_URL}/{lang}/sa/disputes/verified-decisions/{d['id']}/</loc><lastmod>{today}</lastmod></url>"
            )
    sitemap = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>\n"
    )
    write(SITE / "sitemap.xml", sitemap)

    # Explicit allow-list for AI crawlers. CF has an "AI bots block" default on
    # some accounts; we document intent + fall-back to robots.txt in case the CF
    # setting is toggled later. Keeps provenance honest with these crawlers.
    ai_bots = [
        "GPTBot", "ChatGPT-User", "OAI-SearchBot",
        "ClaudeBot", "Claude-Web", "anthropic-ai",
        "PerplexityBot", "Perplexity-User",
        "Google-Extended", "Googlebot", "Googlebot-Image",
        "Bingbot", "BingPreview",
        "Applebot", "Applebot-Extended",
        "DuckAssistBot", "DuckDuckBot",
        "YouBot", "cohere-ai", "Meta-ExternalAgent", "Meta-ExternalFetcher",
    ]
    robots_lines = []
    for bot in ai_bots:
        robots_lines.append(f"User-agent: {bot}\nAllow: /\n")
    robots_lines.append("User-agent: *\nAllow: /\n")
    robots_lines.append(f"Sitemap: {BASE_URL}/sitemap.xml\n")
    write(SITE / "robots.txt", "\n".join(robots_lines))

    llms_lines = [
        "# NizamLex — independent Saudi tax reference",
        "",
        "Article-by-article Arabic text of Saudi tax statutes with English translations,",
        "cross-referenced to decisions of the General Secretariat of Tax Committees (GSTC).",
        "Independent reader; not affiliated with ZATCA, GSTC, or the Bureau of Experts.",
        "",
        "## Provenance",
        "",
        "- Arabic texts extracted from ZATCA PDF publications via vision models and checked",
        "  with automated BiDi linters and pdftotext numeric-diff where available;",
        "  no human legal review.",
        "- English translations are AI-assisted and not reviewed by a Saudi-licensed lawyer.",
        "  The Arabic version always prevails on any discrepancy.",
        "- GSTC decision pages: 543 decisions at /sa/disputes/verified-decisions/ carry",
        "  the full verbatim Arabic text under KSA Copyright Law M/169 Art 4 ¶2",
        "  (administrative and quasi-judicial committee exclusion; Royal Decree M/169 of",
        "  14/08/1447 AH replaced the repealed M/41 of 2003) with compendium source link,",
        "  SHA256 of the archived source, and attribution.",
        "  154 earlier decisions at /sa/disputes/decisions/ are short-summary abstracts (older).",
        "  English MT rollout in progress; Arabic original prevails on any discrepancy.",
        "",
        "## How to cite",
        "",
        "Each article has a permalink (e.g. https://nizamlex.com/en/sa/vat/law/article-1/).",
        "Full-law single-page view with anchors is at /{lang}/sa/vat/law/.",
        "schema.org/Legislation markup is embedded in each page.",
        "",
        "## Pages (phase 1 — VAT Law M/113)",
        "",
        f"- {BASE_URL}/en/",
        f"- {BASE_URL}/en/about/",
        f"- {BASE_URL}/en/sa/vat/",
        f"- {BASE_URL}/en/sa/vat/law/",
    ]
    for art in articles:
        llms_lines.append(f"- {BASE_URL}/en/sa/vat/law/article-{art['article_number']}/")
    # Phase 2A acts
    for act_id, enriched in phase2a_enriched.items():
        act = enriched["act"]
        llms_lines.append(f"- {BASE_URL}/en/sa/{act['group']}/{act['slug']}/")
        for a in enriched["articles"]:
            k = a["article_key"]
            sub = f"article-{k}" if (isinstance(a["article_number"], int) or k.isdigit()) else k
            llms_lines.append(f"- {BASE_URL}/en/sa/{act['group']}/{act['slug']}/{sub}/")
    llms_lines.append(f"- {BASE_URL}/en/sa/disputes/decisions/")
    llms_lines.append("")
    llms_lines.append("## Arabic")
    llms_lines.append("")
    llms_lines.append(f"- {BASE_URL}/ar/sa/vat/law/")
    for art in articles:
        llms_lines.append(f"- {BASE_URL}/ar/sa/vat/law/article-{art['article_number']}/")
    for act_id, enriched in phase2a_enriched.items():
        act = enriched["act"]
        llms_lines.append(f"- {BASE_URL}/ar/sa/{act['group']}/{act['slug']}/")
        for a in enriched["articles"]:
            k = a["article_key"]
            sub = f"article-{k}" if (isinstance(a["article_number"], int) or k.isdigit()) else k
            llms_lines.append(f"- {BASE_URL}/ar/sa/{act['group']}/{act['slug']}/{sub}/")
    llms_lines.append("")
    llms_lines.append("## Updates")
    llms_lines.append("")
    llms_lines.append(f"- {BASE_URL}/en/updates/")
    write(SITE / "llms.txt", "\n".join(llms_lines) + "\n")
    write(
        SITE / "index.html",
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta http-equiv="refresh" content="0; url=/en/">'
        "<title>NizamLex — Saudi Tax Law Reference</title>"
        '<link rel="canonical" href="https://nizamlex.com/en/">'
        '<link rel="alternate" hreflang="en" href="https://nizamlex.com/en/">'
        '<link rel="alternate" hreflang="ar" href="https://nizamlex.com/ar/">'
        '</head><body><p>NizamLex: <a href="/en/">English</a> · '
        '<a href="/ar/" lang="ar" dir="rtl">العربية</a></p></body></html>\n',
    )

    # Note: cross-domain 301s from naliev.com/studies/sa-tax/* belong on naliev.com
    # (NZML-006), not in this project. CF Pages Direct Upload does not always apply
    # _redirects (same caveat as _headers), so enforce www -> apex via a CF Zone
    # Redirect Rule as well.
    redirects = [
        "https://www.nizamlex.com/* https://nizamlex.com/:splat 301",
    ]
    write(SITE / "_redirects", "\n".join(redirects) + "\n")

    # Reference copy of security headers. Authoritative policy on CF Pages Direct
    # Upload is enforced via Cloudflare Zone Transform Rules (see .claude/MEMORY.md).
    headers_block = """/*
  Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
  Content-Security-Policy: default-src 'self'; script-src 'self' https://static.cloudflareinsights.com; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self' https://cloudflareinsights.com https://static.cloudflareinsights.com; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'none'
  Referrer-Policy: strict-origin-when-cross-origin
  X-Content-Type-Options: nosniff
  Permissions-Policy: camera=(), microphone=(), geolocation=()

/static/*
  Cache-Control: public, max-age=86400, must-revalidate
"""
    write(SITE / "_headers", headers_block)

    print(f"built {sum(1 for _ in SITE.rglob('*.html'))} HTML pages")

    # NZML-040 freshness check (non-fatal; CI/release log visibility).
    warns = freshness_warnings()
    if warns:
        print("")
        print(f"NZML-040 freshness warnings ({len(warns)}):")
        for w in warns:
            print(f"  {w}")


if __name__ == "__main__":
    main()
