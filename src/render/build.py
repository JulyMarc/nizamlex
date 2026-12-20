"""Build nizamlex Phase 1 static site from enriched data.

Generates:
  site/en/sa/vat/law/article-N/index.html (53 pages)
  site/ar/sa/vat/law/article-N/index.html (53 pages, RTL)
  site/en/sa/vat/law/index.html (act landing — ToC)
  site/en/sa/vat/decisions/<slug>/index.html (154 decision cards)
  site/en/index.html (home with 7 group cards)
  site/en/about/index.html
  site/en/updates/index.html
  site/en/sa/vat/index.html (group landing)
  site/static/style.css
  site/sitemap.xml
  site/robots.txt
  site/_redirects (CF Pages redirects from legacy naliev)

CP-style: left article + right panel with ToC + related GSTC decisions + editions + source link.
"""
import html
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
ENRICHED = ROOT / "data" / "extracted" / "vat-law-m113.enriched.json"
DECISIONS = ROOT / "data" / "extracted" / "vat-related-decisions.json"
SITE = ROOT / "site"

BRAND = "NizamLex"
TAG = "Independent Saudi tax reference"
BASE_URL = "https://nizamlex.com"
EMAIL = ""  # no email per owner


def esc(s: str | None) -> str:
    return html.escape(s or "", quote=True)


def bidi_safe(s: str) -> str:
    """Strip BiDi control chars that pdftotext inserts; keep real punctuation."""
    return re.sub(r"[‪-‮⁦-⁩‎‏؜]", "", s or "")


STYLE_CSS = """
/* NizamLex — dark-first, bilingual EN/AR legal reference */
:root {
  --bg: #0f1419;
  --surface: #171b22;
  --surface-2: #1f242e;
  --line: #2a303b;
  --text: #e6e8eb;
  --muted: #9aa0ab;
  --accent: #6aa9ff;
  --accent-soft: #3a5878;
  --warn: #f4b840;
  --hit: #9fe3a5;
  --font-en: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  --font-ar: "SST Arabic", "Segoe UI", "Tahoma", "Geeza Pro", sans-serif;
}
[data-theme="light"] {
  --bg: #fdfcfa;
  --surface: #ffffff;
  --surface-2: #f3f1ec;
  --line: #e5e1d8;
  --text: #1a1a1a;
  --muted: #6b6b6b;
  --accent: #1e5fbf;
  --accent-soft: #c5d6ee;
}
* { box-sizing: border-box; }
html { color-scheme: dark light; }
body { margin: 0; background: var(--bg); color: var(--text); font-family: var(--font-en); line-height: 1.55; font-size: 16px; }
html[lang="ar"] body { font-family: var(--font-ar); }
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
.masthead { background: var(--surface); border-bottom: 1px solid var(--line); }
.masthead .in { max-width: 1240px; margin: 0 auto; padding: 14px 22px; display: flex; align-items: center; gap: 18px; }
.brand { font-weight: 700; font-size: 18px; color: var(--text); }
.brand .dot { color: var(--accent); }
.nav { display: flex; gap: 16px; }
.nav a { color: var(--muted); font-size: 14px; }
.nav a:hover, .nav a.active { color: var(--text); }
.spacer { flex: 1; }
.theme-btn { background: none; border: 1px solid var(--line); color: var(--muted); border-radius: 4px; padding: 4px 10px; cursor: pointer; font-size: 14px; }
.theme-btn:hover { color: var(--text); border-color: var(--accent); }
.container { max-width: 1240px; margin: 0 auto; padding: 24px 22px; }
.disclaimer { background: var(--surface-2); border-left: 3px solid var(--warn); padding: 10px 16px; font-size: 13px; color: var(--muted); margin: 0 0 20px; }
.disclaimer b { color: var(--text); }
.crumb { font-size: 13px; color: var(--muted); margin: 0 0 20px; }
.crumb a { color: var(--muted); }
.crumb a:hover { color: var(--accent); }
.crumb .sep { padding: 0 6px; color: var(--line); }
.layout { display: grid; grid-template-columns: 1fr 320px; gap: 36px; align-items: start; }
.main { min-width: 0; }
.main .art-id { font-size: 13px; color: var(--muted); margin: 0 0 4px; letter-spacing: 0.02em; text-transform: uppercase; }
.main h1 { font-size: 28px; line-height: 1.25; margin: 0 0 14px; font-weight: 600; }
.verified { font-size: 13px; color: var(--muted); border: 1px solid var(--line); border-radius: 4px; padding: 8px 12px; margin: 0 0 18px; }
.verified .label { color: var(--text); }
.verified .ar-link { margin-left: 14px; padding-left: 14px; border-left: 1px solid var(--line); }
html[lang="ar"] .verified .ar-link { margin-left: 0; margin-right: 14px; padding-left: 0; padding-right: 14px; border-left: none; border-right: 1px solid var(--line); }
.body { font-size: 16px; line-height: 1.7; white-space: pre-wrap; }
.body-ar { font-family: var(--font-ar); font-size: 18px; line-height: 1.85; text-align: right; }
.ar-excerpt { margin-top: 32px; border: 1px solid var(--line); border-radius: 6px; background: var(--surface-2); }
.ar-excerpt summary { padding: 10px 14px; cursor: pointer; font-size: 14px; color: var(--muted); user-select: none; }
.ar-excerpt summary:hover { color: var(--text); }
.ar-excerpt[open] summary { border-bottom: 1px solid var(--line); }
.ar-excerpt .body-ar { padding: 16px 20px; margin: 0; }
.ar-excerpt .source-note { font-size: 12px; color: var(--muted); padding: 10px 16px; border-top: 1px solid var(--line); background: var(--surface); }
.side { background: var(--surface); border: 1px solid var(--line); border-radius: 6px; padding: 0; position: sticky; top: 16px; }
.side section { padding: 16px 18px; border-bottom: 1px solid var(--line); }
.side section:last-child { border-bottom: none; }
.side h2 { font-size: 13px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); margin: 0 0 10px; }
.side ol, .side ul { list-style: none; margin: 0; padding: 0; font-size: 14px; }
.side li { padding: 3px 0; }
.side li a { color: var(--text); display: block; padding: 3px 0; line-height: 1.4; }
.side li.current a { color: var(--accent); font-weight: 600; cursor: default; pointer-events: none; }
.side li.current { color: var(--accent); }
.side .toc { max-height: 420px; overflow-y: auto; }
.side .decision-card { padding: 10px 0; border-bottom: 1px solid var(--line); }
.side .decision-card:last-child { border-bottom: none; padding-bottom: 0; }
.side .decision-card .id-row { display: flex; justify-content: space-between; align-items: baseline; gap: 10px; font-size: 13px; }
.side .decision-card .date { color: var(--muted); font-size: 12px; }
.side .decision-card .kw { font-size: 12px; color: var(--muted); margin-top: 3px; line-height: 1.4; }
.side .edition { font-size: 13px; padding: 4px 0; display: flex; justify-content: space-between; }
.side .edition.current { color: var(--accent); font-weight: 600; }
.side .source-link { font-size: 13px; }
footer { border-top: 1px solid var(--line); margin-top: 60px; padding: 20px 22px; text-align: center; font-size: 13px; color: var(--muted); }
/* Landing / group cards */
.hero { text-align: center; padding: 48px 0 24px; }
.hero h1 { font-size: 36px; margin: 0 0 8px; letter-spacing: -0.02em; }
.hero p { color: var(--muted); font-size: 16px; max-width: 640px; margin: 0 auto; }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 16px; padding: 24px 0; }
.card { background: var(--surface); border: 1px solid var(--line); border-radius: 6px; padding: 18px; }
.card.disabled { opacity: 0.4; cursor: not-allowed; }
.card h3 { margin: 0 0 6px; font-size: 16px; }
.card p { margin: 0; color: var(--muted); font-size: 13px; }
.card a { color: var(--text); }
.coming { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.08em; margin-top: 8px; display: block; }
/* Yellow banner for pending editions */
.banner-pending { background: rgba(244, 184, 64, 0.08); border: 1px solid var(--warn); border-radius: 4px; padding: 10px 14px; margin: 0 0 18px; font-size: 13px; }
.banner-pending::before { content: "⚠ "; color: var(--warn); }
@media (max-width: 900px) {
  .layout { grid-template-columns: 1fr; }
  .side { position: static; order: 2; }
  .side .toc { max-height: none; }
  .nav { display: none; }
}
"""


def head(title: str, lang: str, path: str, description: str = "") -> str:
    desc = esc(description or TAG)
    canonical = f"{BASE_URL}{path}"
    # mirror lang
    if lang == "en":
        alt_ar = path.replace("/en/", "/ar/", 1)
        hreflang_tags = f"""
<link rel="alternate" hreflang="en" href="{BASE_URL}{path}">
<link rel="alternate" hreflang="ar" href="{BASE_URL}{alt_ar}">
<link rel="alternate" hreflang="x-default" href="{BASE_URL}{path}">"""
    else:
        alt_en = path.replace("/ar/", "/en/", 1)
        hreflang_tags = f"""
<link rel="alternate" hreflang="en" href="{BASE_URL}{alt_en}">
<link rel="alternate" hreflang="ar" href="{BASE_URL}{path}">
<link rel="alternate" hreflang="x-default" href="{BASE_URL}{alt_en}">"""
    dir_attr = "rtl" if lang == "ar" else "ltr"
    return f"""<!doctype html>
<html lang="{lang}" dir="{dir_attr}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} · {BRAND}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{canonical}">{hreflang_tags}
<link rel="stylesheet" href="/static/style.css">
<script>(function(){{try{{var t=localStorage.getItem('nizamlex-theme');if(t==='light'||t==='dark')document.documentElement.setAttribute('data-theme',t);}}catch(e){{}}}})();</script>
"""


MASTHEAD = lambda lang, ar_path: f"""<header class="masthead">
  <div class="in">
    <a class="brand" href="/{lang}/">{BRAND}<span class="dot">.</span></a>
    <nav class="nav">
      <a href="/{lang}/">{"الرئيسية" if lang == "ar" else "Home"}</a>
      <a href="/{lang}/about/">{"حول" if lang == "ar" else "About"}</a>
      <a href="/{lang}/updates/">{"التحديثات" if lang == "ar" else "Updates"}</a>
    </nav>
    <span class="spacer"></span>
    <a href="{ar_path}" lang="{"en" if lang == "ar" else "ar"}" dir="{"ltr" if lang == "ar" else "rtl"}" class="lang-switch">{"English" if lang == "ar" else "العربية"}</a>
    <button class="theme-btn" onclick="(function(){{var r=document.documentElement;var c=r.getAttribute('data-theme')==='light'?'dark':'light';r.setAttribute('data-theme',c);localStorage.setItem('nizamlex-theme',c);}})()">◐</button>
  </div>
</header>"""


DISCLAIMER = lambda lang: f"""<p class="disclaimer">
  {"<b>مرجع مستقل.</b> غير مرتبط بـ ZATCA أو GSTC أو هيئة الخبراء أو أي جهة حكومية. الترجمات بمساعدة الذكاء الاصطناعي؛ ليست نصيحة قانونية." if lang == "ar" else "<b>Independent reference.</b> Not affiliated with ZATCA, GSTC, Bureau of Experts, or any KSA authority. AR text extracted from official ZATCA PDF via AI vision. EN translations AI-assisted, not reviewed by a lawyer. Not legal advice."}
  <a href="/{lang}/about/#methodology">{"المنهجية" if lang == "ar" else "Methodology"}</a>
</p>"""


FOOTER = lambda lang: f"""<footer>© 2026 {BRAND} · {"مرجع ضريبي سعودي مستقل" if lang == "ar" else TAG} · <a href="/{lang}/about/">{"حول" if lang == "ar" else "About"}</a> · <a href="https://github.com/JulyMarc/nizamlex">GitHub</a></footer>"""


def article_toc_html(current: int, articles: list[dict], lang: str) -> str:
    items = []
    for a in articles:
        n = a["article_number"]
        href = f"/{lang}/sa/vat/law/article-{n}/"
        label = f"{'المادة' if lang == 'ar' else 'Article'} {n}"
        klass = ' class="current"' if n == current else ""
        if n == current:
            items.append(f'<li class="current"><span>{label}</span></li>')
        else:
            items.append(f'<li><a href="{href}">{label}</a></li>')
    return "<ol>" + "".join(items) + "</ol>"


def related_decisions_html(decisions_ids: list[dict], all_decisions: dict, lang: str) -> str:
    if not decisions_ids:
        return ""
    cards = []
    for d in decisions_ids:
        did = d["id"]
        meta = all_decisions.get(did, {})
        date = esc(meta.get("date") or d.get("date") or "")
        kw = esc((meta.get("keywords") or d.get("keywords") or "")[:160])
        slug = did.lower()
        href = f"/{lang}/sa/vat/decisions/{slug}/"
        cards.append(f"""<div class="decision-card">
  <div class="id-row"><a href="{href}">{esc(did)}</a><span class="date">{date}</span></div>
  {f'<div class="kw">{kw}</div>' if kw else ''}
</div>""")
    heading = "قرارات اللجان ذات الصلة" if lang == "ar" else "Related GSTC decisions"
    count = f"({len(decisions_ids)})"
    return f'<section class="related-decisions"><h2>{heading} {count}</h2>{"".join(cards)}</section>'


def editions_html(edition_history: list[dict], lang: str) -> str:
    if not edition_history:
        return ""
    items = []
    for i, ed in enumerate(edition_history):
        n = ed.get("n")
        from_date = esc(ed.get("effective_from") or "")
        label = f"Edition #{n}" if lang == "en" else f"الإصدار #{n}"
        klass = ' class="edition current"' if i == 0 else ' class="edition"'
        items.append(f'<li{klass}><span>{label}</span><span>{from_date}</span></li>')
    heading = "الإصدارات" if lang == "ar" else "Editions"
    return f'<section class="editions"><h2>{heading}</h2><ul>{"".join(items)}</ul></section>'


def source_link_html(official_url: str, lang: str) -> str:
    if not official_url:
        return ""
    label = "المصدر الرسمي" if lang == "ar" else "Official source"
    return f'<section><h2>{label}</h2><p class="source-link"><a href="{esc(official_url)}" rel="noopener">zatca.gov.sa</a></p></section>'


def render_article(art: dict, lang: str, all_articles: list[dict], all_decisions: dict, act_meta: dict) -> str:
    n = art["article_number"]
    path = f"/{lang}/sa/vat/law/article-{n}/"
    other_lang = "ar" if lang == "en" else "en"
    other_path = f"/{other_lang}/sa/vat/law/article-{n}/"

    body = art["body_en"] if lang == "en" else art["body_ar"]
    body = bidi_safe(body)
    title = f"Article {n}" if lang == "en" else art["title_ar_official"]
    chapter_label = (
        f'{art.get("chapter_title_ar", "")}'
        if lang == "ar"
        else f'{art.get("chapter_ar_en", "")}'
    )
    desc = body[:160].replace("\n", " ")

    act_crumb = "قانون ضريبة القيمة المضافة" if lang == "ar" else "VAT Law (M/113)"
    tax_crumb = "ضريبة القيمة المضافة" if lang == "ar" else "VAT"
    home_crumb = "الرئيسية" if lang == "ar" else "Home"

    # Side panel
    toc = article_toc_html(n, all_articles, lang)
    related = related_decisions_html(art.get("related_decisions", []), all_decisions, lang)
    editions = editions_html(art.get("edition_history", []), lang)
    source = source_link_html(act_meta.get("official_source"), lang)

    toc_heading = "مواد النظام" if lang == "ar" else "VAT Law — Articles"

    # AR excerpt for EN page (not AR page)
    ar_excerpt = ""
    if lang == "en" and art.get("body_ar"):
        ar_body = esc(bidi_safe(art["body_ar"]))
        ar_excerpt = f"""
<details class="ar-excerpt" id="ar">
  <summary><span lang="ar" dir="rtl">النص العربي الرسمي</span> (Official Arabic text)</summary>
  <div class="body body-ar" lang="ar" dir="rtl" translate="no">{ar_body}</div>
  <p class="source-note">Source: ZATCA PDF via vision extraction (programmatic validation only). Full AR version: <a href="{other_path}">here</a>.</p>
</details>"""

    verified_label = "آخر تحديث" if lang == "ar" else "Consolidated as of"
    verified_date = esc(art.get("effective_date") or "")
    ar_link_label = "النص العربي الرسمي" if lang == "ar" else "Official Arabic"

    schema = {
        "@context": "https://schema.org",
        "@type": "Legislation",
        "legislationIdentifier": f"sa-vat-law-m113:{n}",
        "name": f"Article {n}",
        "inLanguage": lang,
        "legislationJurisdiction": "SA",
        "url": f"{BASE_URL}{path}",
        "legislationType": "Article",
        "legislationDateVersion": art.get("effective_date"),
        "isPartOf": {
            "@type": "Legislation",
            "name": "Value Added Tax Law (Royal Decree M/113)",
            "identifier": "sa-vat-law-m113",
        },
        "legislationPassedBy": {"@type": "GovernmentOrganization", "name": "Kingdom of Saudi Arabia"},
        "legislationResponsible": {
            "@type": "GovernmentOrganization",
            "name": "Zakat, Tax and Customs Authority (ZATCA)",
        },
        "publisher": {"@type": "Organization", "name": BRAND, "url": BASE_URL},
    }

    return (
        head(f"{title}", lang, path, desc)
        + f'<script type="application/ld+json">{json.dumps(schema, ensure_ascii=False)}</script>\n'
        + "</head>\n<body>\n"
        + MASTHEAD(lang, other_path)
        + f"""
<div class="container">
  {DISCLAIMER(lang)}
  <p class="crumb">
    <a href="/{lang}/">{home_crumb}</a> <span class="sep">›</span>
    <a href="/{lang}/sa/vat/">{tax_crumb}</a> <span class="sep">›</span>
    <a href="/{lang}/sa/vat/law/">{act_crumb}</a> <span class="sep">›</span>
    <span>{esc(title)}</span>
  </p>
  <div class="layout">
    <article class="main">
      <p class="art-id">{esc(act_crumb)}</p>
      <h1>{esc(title)}</h1>
      <p class="verified">
        <span class="label">{verified_label}:</span> {verified_date}
        {f'<span class="ar-link"><a href="{other_path}#ar">{ar_link_label}</a></span>' if lang == "en" else ''}
      </p>
      <div class="body{' body-ar' if lang == 'ar' else ''}" lang="{lang}" dir="{'rtl' if lang == 'ar' else 'ltr'}"{' translate="no"' if lang == "ar" else ''}>{esc(body)}</div>
      {ar_excerpt}
    </article>
    <aside class="side">
      <section class="toc"><h2>{toc_heading}</h2>{toc}</section>
      {related}
      {editions}
      {source}
    </aside>
  </div>
</div>
{FOOTER(lang)}
<script>(function(){{if(location.hash==='#ar'){{var d=document.getElementById('ar');if(d)d.open=true;}}}})();</script>
</body></html>
"""
    )


def render_act_landing(articles: list[dict], lang: str, act_meta: dict) -> str:
    path = f"/{lang}/sa/vat/law/"
    other_path = f"/{'ar' if lang == 'en' else 'en'}/sa/vat/law/"
    title = "قانون ضريبة القيمة المضافة (م/113)" if lang == "ar" else "VAT Law (Royal Decree M/113)"
    desc = (
        "المرجع الكامل لنظام ضريبة القيمة المضافة في المملكة العربية السعودية — 53 مادة مع الترجمة الإنجليزية وقرارات اللجان ذات الصلة."
        if lang == "ar"
        else "Complete reference for Saudi VAT Law (Royal Decree M/113) — 53 articles with English translations and related GSTC decisions."
    )
    tax_crumb = "ضريبة القيمة المضافة" if lang == "ar" else "VAT"
    home_crumb = "الرئيسية" if lang == "ar" else "Home"
    toc_heading = "المواد" if lang == "ar" else "Articles"
    items = "".join(
        f'<li><a href="/{lang}/sa/vat/law/article-{a["article_number"]}/">'
        f'{"المادة" if lang == "ar" else "Article"} {a["article_number"]}'
        f"</a></li>"
        for a in articles
    )
    return (
        head(title, lang, path, desc)
        + "</head>\n<body>\n"
        + MASTHEAD(lang, other_path)
        + f"""
<div class="container">
  {DISCLAIMER(lang)}
  <p class="crumb">
    <a href="/{lang}/">{home_crumb}</a> <span class="sep">›</span>
    <a href="/{lang}/sa/vat/">{tax_crumb}</a> <span class="sep">›</span>
    <span>{title}</span>
  </p>
  <article>
    <h1>{title}</h1>
    <p class="verified">
      <span class="label">{"آخر تحديث" if lang == "ar" else "Consolidated as of"}:</span> 2020-07-01
      <span class="ar-link"><a href="{act_meta.get('official_source','')}" rel="noopener">{"المصدر الرسمي" if lang == "ar" else "Official source (ZATCA)"}</a></span>
    </p>
    <h2>{toc_heading}</h2>
    <ol>{items}</ol>
  </article>
</div>
{FOOTER(lang)}
</body></html>
"""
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
        + MASTHEAD(lang, path.replace("/en/", "/ar/", 1))
        + f"""
<div class="container">
  {DISCLAIMER(lang)}
  <p class="crumb">
    <a href="/{lang}/">Home</a> <span class="sep">›</span>
    <a href="/{lang}/sa/vat/">VAT</a> <span class="sep">›</span>
    <a href="/{lang}/sa/vat/decisions/">GSTC decisions</a> <span class="sep">›</span>
    <span>{esc(did)}</span>
  </p>
  <article>
    <p class="art-id">GSTC decision</p>
    <h1>{esc(did)}</h1>
    <p class="verified">
      <span class="label">Date:</span> {date}
      {f'<span class="ar-link"><a href="{esc(official)}" rel="noopener">Official compendium</a></span>' if official else ''}
    </p>
    {f'<p><strong>Keywords:</strong> {keywords}</p>' if keywords else ''}
    {f'<p>{summary}</p>' if summary else '<p><em>Summary not available.</em></p>'}
    <p style="color:var(--muted);font-size:13px;margin-top:40px">Note: Nizamlex publishes short summaries and keywords only; full decision text is available in the ZATCA/GSTC official compendium.</p>
  </article>
</div>
{FOOTER("en")}
</body></html>
"""
    )


def render_home(lang: str) -> str:
    path = f"/{lang}/"
    other_path = f"/{'ar' if lang == 'en' else 'en'}/"
    if lang == "en":
        title = "Independent Saudi tax reference"
        hero_h = "Saudi Tax Reference"
        hero_p = "Laws, regulations, and GSTC decisions — Arabic originals with English translations, article-by-article, cross-referenced."
        groups = [
            ("VAT", "Value Added Tax", "/en/sa/vat/", True),
            ("E-invoicing", "Electronic invoicing", "#", False),
            ("Income tax", "Corporate income tax + TP", "#", False),
            ("Zakat", "Zakat regulations", "#", False),
            ("Excise", "Excise tax", "#", False),
            ("RETT", "Real estate transaction tax", "#", False),
            ("Disputes", "GSTC rules", "#", False),
        ]
        coming = "Coming soon"
    else:
        title = "مرجع ضريبي سعودي مستقل"
        hero_h = "المرجع الضريبي السعودي"
        hero_p = "القوانين واللوائح وقرارات لجان GSTC — نصوص عربية رسمية مع ترجمات إنجليزية، مادة بمادة، مع إحالات متبادلة."
        groups = [
            ("ضريبة القيمة المضافة", "VAT", "/ar/sa/vat/", True),
            ("الفوترة الإلكترونية", "E-invoicing", "#", False),
            ("ضريبة الدخل", "Income tax", "#", False),
            ("الزكاة", "Zakat", "#", False),
            ("الضريبة الانتقائية", "Excise", "#", False),
            ("ضريبة التصرفات العقارية", "RETT", "#", False),
            ("النزاعات", "Disputes", "#", False),
        ]
        coming = "قريبًا"
    cards = []
    for name, sub, href, active in groups:
        disabled = "" if active else " disabled"
        if active:
            cards.append(
                f'<div class="card"><a href="{href}"><h3>{esc(name)}</h3><p>{esc(sub)}</p></a></div>'
            )
        else:
            cards.append(
                f'<div class="card disabled"><h3>{esc(name)}</h3><p>{esc(sub)}</p><span class="coming">{coming}</span></div>'
            )
    return (
        head(title, lang, path)
        + "</head>\n<body>\n"
        + MASTHEAD(lang, other_path)
        + f"""
<div class="container">
  {DISCLAIMER(lang)}
  <section class="hero">
    <h1>{hero_h}</h1>
    <p>{hero_p}</p>
  </section>
  <div class="cards">
    {"".join(cards)}
  </div>
</div>
{FOOTER(lang)}
</body></html>
"""
    )


def render_about(lang: str) -> str:
    path = f"/{lang}/about/"
    other_path = f"/{'ar' if lang == 'en' else 'en'}/about/"
    if lang == "en":
        title = "About NizamLex"
        body = """
<h1>About NizamLex</h1>
<p><strong>NizamLex</strong> is an independent reference to Saudi tax law — laws, regulations, and decisions from the General Secretariat of Tax Committees (GSTC) — presented article-by-article in Arabic with English translations, cross-referenced to related committee decisions.</p>
<p>We are not affiliated with ZATCA, GSTC, the Bureau of Experts, or any Saudi government authority. Our content is a reference work; nothing on this site is legal or tax advice.</p>
<h2 id="methodology">Methodology</h2>
<ul>
  <li><strong>Sources.</strong> Arabic texts are extracted from official ZATCA PDF publications. Where available, we link to the original source document on <a href="https://zatca.gov.sa/">zatca.gov.sa</a>.</li>
  <li><strong>Arabic extraction.</strong> AR texts are extracted using Claude vision models reading rendered PDF pages. This approach avoids BiDi-reordering artifacts common to text-layer extraction. Each extracted article passes an automated validation by two independent AI reviewers (Claude Fable + Gemini Neon) — both must flag the text as artifact-free before publication. No human Arabic lawyer review.</li>
  <li><strong>English translations.</strong> AI-assisted. Not reviewed by a lawyer. The official Arabic version always prevails in case of discrepancy.</li>
  <li><strong>Updates.</strong> We check official source URLs quarterly for amendments. All changes are logged in the <a href="/en/updates/">Updates</a> page.</li>
  <li><strong>Open source.</strong> Our build pipeline is public at <a href="https://github.com/JulyMarc/nizamlex">github.com/JulyMarc/nizamlex</a> for full transparency about how content is produced.</li>
  <li><strong>GSTC decisions.</strong> We publish short summaries and keywords only; full decision text remains in the ZATCA/GSTC official compendium. We link to the original compendium PDF for each summarized decision.</li>
</ul>
<h2>Disclaimers</h2>
<p><strong>Not legal or tax advice.</strong> Information here is for reference only. Always consult a KSA-licensed tax advisor or ZATCA directly for specific situations.</p>
<p><strong>Not current law.</strong> Although we track amendments, the official text at ZATCA / Bureau of Experts is always authoritative.</p>
<p><strong>No affiliation.</strong> NizamLex has no affiliation with any government body, Big-4 firm, or law firm.</p>
"""
    else:
        title = "حول NizamLex"
        body = """
<h1>حول NizamLex</h1>
<p><strong>NizamLex</strong> هو مرجع مستقل للقانون الضريبي السعودي — الأنظمة واللوائح وقرارات الأمانة العامة للجان الضريبية (GSTC) — معروضة مادة بمادة بالعربية مع ترجمات إنجليزية، مع إحالات إلى قرارات اللجان ذات الصلة.</p>
<p>لا نرتبط بـ ZATCA أو GSTC أو هيئة الخبراء أو أي جهة حكومية سعودية. محتوانا مرجعي؛ لا شيء في هذا الموقع يشكل نصيحة قانونية أو ضريبية.</p>
<h2 id="methodology">المنهجية</h2>
<ul>
  <li><strong>المصادر.</strong> تستخرج النصوص العربية من منشورات ZATCA الرسمية بصيغة PDF. حيثما توفر، نربط بوثيقة المصدر الأصلية على <a href="https://zatca.gov.sa/">zatca.gov.sa</a>.</li>
  <li><strong>الاستخراج العربي.</strong> يتم استخراج النصوص العربية باستخدام نماذج رؤية Claude التي تقرأ صفحات PDF المعروضة. هذا النهج يتجنب تشوهات ترتيب BiDi الشائعة في استخراج طبقة النص. كل مادة مستخرجة تمر بالتحقق الآلي من قبل مراجعَين مستقلَين (Claude Fable + Gemini Neon) — يجب أن يحدد كلاهما النص بوصفه خاليًا من التحف قبل النشر. لا توجد مراجعة محامٍ عربي بشري.</li>
  <li><strong>الترجمات الإنجليزية.</strong> بمساعدة الذكاء الاصطناعي. غير مراجعة من قبل محامٍ. النسخة العربية الرسمية تسود دائمًا في حالة التباين.</li>
  <li><strong>التحديثات.</strong> نتحقق من عناوين URL للمصادر الرسمية ربع سنويًا للتعديلات.</li>
  <li><strong>مفتوح المصدر.</strong> خط الإنتاج لدينا عام على <a href="https://github.com/JulyMarc/nizamlex">github.com/JulyMarc/nizamlex</a> للشفافية الكاملة.</li>
</ul>
<h2>إخلاءات المسؤولية</h2>
<p><strong>ليس نصيحة قانونية أو ضريبية.</strong> المعلومات هنا للمرجعية فقط. استشر دائمًا مستشارًا ضريبيًا مرخصًا في المملكة العربية السعودية أو ZATCA مباشرة.</p>
<p><strong>ليس النص الحالي للقانون.</strong> على الرغم من تتبعنا للتعديلات، النص الرسمي في ZATCA / هيئة الخبراء هو المرجع المعتمد دائمًا.</p>
"""
    return (
        head(title, lang, path)
        + "</head>\n<body>\n"
        + MASTHEAD(lang, other_path)
        + f"""
<div class="container">
  {DISCLAIMER(lang)}
  <article>
    {body}
  </article>
</div>
{FOOTER(lang)}
</body></html>
"""
    )


def render_updates(lang: str) -> str:
    path = f"/{lang}/updates/"
    other_path = f"/{'ar' if lang == 'en' else 'en'}/updates/"
    title = "Updates" if lang == "en" else "التحديثات"
    header_h = "Updates" if lang == "en" else "التحديثات"
    header_p = (
        "Public changelog of content updates — new articles, editions, decisions, corrections."
        if lang == "en"
        else "سجل التغييرات العام لتحديثات المحتوى — مواد جديدة، إصدارات، قرارات، تصحيحات."
    )
    entry_date = "2026-12-20"
    entry_body = (
        "<strong>Launch.</strong> VAT Law (Royal Decree M/113) published — 53 articles with English translations, 213 related GSTC decision references. Arabic extracted from ZATCA official PDF via Claude vision; validated by Fable + Neon cross-check."
        if lang == "en"
        else "<strong>الإطلاق.</strong> تم نشر نظام ضريبة القيمة المضافة (م/113) — 53 مادة مع الترجمات الإنجليزية، 213 إشارة إلى قرارات GSTC ذات الصلة. استخرج النص العربي من PDF الرسمي لـ ZATCA عبر Claude vision؛ تحقق بمراجعة متقاطعة بين Fable و Neon."
    )
    return (
        head(title, lang, path)
        + "</head>\n<body>\n"
        + MASTHEAD(lang, other_path)
        + f"""
<div class="container">
  {DISCLAIMER(lang)}
  <article>
    <h1>{header_h}</h1>
    <p>{header_p}</p>
    <h2>{entry_date}</h2>
    <p>{entry_body}</p>
  </article>
</div>
{FOOTER(lang)}
</body></html>
"""
    )


def render_group_landing(lang: str) -> str:
    path = f"/{lang}/sa/vat/"
    other_path = f"/{'ar' if lang == 'en' else 'en'}/sa/vat/"
    if lang == "en":
        title = "Value Added Tax — Saudi Arabia"
        hero_h = "Value Added Tax"
        p = "Saudi VAT Law (Royal Decree M/113), Implementing Regulations, and related GSTC decisions."
        acts = [
            ("VAT Law (M/113)", "53 articles", "/en/sa/vat/law/", True),
            ("VAT Implementing Regulations", "To come", "#", False),
            ("GCC VAT Agreement", "To come", "#", False),
            ("Related GSTC decisions", "154 decisions", "/en/sa/vat/decisions/", True),
        ]
        home_crumb = "Home"
    else:
        title = "ضريبة القيمة المضافة — المملكة العربية السعودية"
        hero_h = "ضريبة القيمة المضافة"
        p = "نظام ضريبة القيمة المضافة السعودي (م/113) ولائحته التنفيذية وقرارات GSTC ذات الصلة."
        acts = [
            ("نظام ضريبة القيمة المضافة (م/113)", "53 مادة", "/ar/sa/vat/law/", True),
            ("اللائحة التنفيذية", "قريبًا", "#", False),
            ("الاتفاقية الموحدة لدول الخليج", "قريبًا", "#", False),
            ("قرارات GSTC ذات الصلة", "154 قرارًا", "/ar/sa/vat/decisions/", True),
        ]
        home_crumb = "الرئيسية"
    cards = []
    for name, sub, href, active in acts:
        if active:
            cards.append(f'<div class="card"><a href="{href}"><h3>{esc(name)}</h3><p>{esc(sub)}</p></a></div>')
        else:
            cards.append(
                f'<div class="card disabled"><h3>{esc(name)}</h3><p>{esc(sub)}</p></div>'
            )
    return (
        head(title, lang, path)
        + "</head>\n<body>\n"
        + MASTHEAD(lang, other_path)
        + f"""
<div class="container">
  {DISCLAIMER(lang)}
  <p class="crumb">
    <a href="/{lang}/">{home_crumb}</a> <span class="sep">›</span>
    <span>{hero_h}</span>
  </p>
  <section class="hero">
    <h1>{hero_h}</h1>
    <p>{p}</p>
  </section>
  <div class="cards">{"".join(cards)}</div>
</div>
{FOOTER(lang)}
</body></html>
"""
    )


def write(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def main():
    data = json.loads(ENRICHED.read_text())
    decisions = json.loads(DECISIONS.read_text())
    articles = data["articles"]
    act_meta = data["act"]

    # Static CSS
    write(SITE / "static" / "style.css", STYLE_CSS)

    # Landing + About + Updates per lang
    for lang in ("en", "ar"):
        write(SITE / lang / "index.html", render_home(lang))
        write(SITE / lang / "about" / "index.html", render_about(lang))
        write(SITE / lang / "updates" / "index.html", render_updates(lang))
        write(SITE / lang / "sa" / "vat" / "index.html", render_group_landing(lang))
        write(SITE / lang / "sa" / "vat" / "law" / "index.html", render_act_landing(articles, lang, act_meta))

    # Articles
    for art in articles:
        n = art["article_number"]
        write(
            SITE / "en" / "sa" / "vat" / "law" / f"article-{n}" / "index.html",
            render_article(art, "en", articles, decisions, act_meta),
        )
        write(
            SITE / "ar" / "sa" / "vat" / "law" / f"article-{n}" / "index.html",
            render_article(art, "ar", articles, decisions, act_meta),
        )

    # Decision cards
    for did, meta in decisions.items():
        slug = did.lower()
        write(
            SITE / "en" / "sa" / "vat" / "decisions" / slug / "index.html",
            render_decision(did, meta),
        )

    # Sitemap
    urls = []
    today = "2026-12-20"
    for lang in ("en", "ar"):
        urls.extend([
            f"<url><loc>{BASE_URL}/{lang}/</loc><lastmod>{today}</lastmod></url>",
            f"<url><loc>{BASE_URL}/{lang}/about/</loc><lastmod>{today}</lastmod></url>",
            f"<url><loc>{BASE_URL}/{lang}/updates/</loc><lastmod>{today}</lastmod></url>",
            f"<url><loc>{BASE_URL}/{lang}/sa/vat/</loc><lastmod>{today}</lastmod></url>",
            f"<url><loc>{BASE_URL}/{lang}/sa/vat/law/</loc><lastmod>{today}</lastmod></url>",
        ])
        for art in articles:
            urls.append(
                f"<url><loc>{BASE_URL}/{lang}/sa/vat/law/article-{art['article_number']}/</loc><lastmod>{today}</lastmod></url>"
            )
    for did in decisions:
        slug = did.lower()
        urls.append(f"<url><loc>{BASE_URL}/en/sa/vat/decisions/{slug}/</loc><lastmod>{today}</lastmod></url>")
    sitemap = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>\n"
    )
    write(SITE / "sitemap.xml", sitemap)

    # robots.txt
    write(
        SITE / "robots.txt",
        f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}/sitemap.xml\n",
    )

    # Root redirect to /en/
    write(SITE / "index.html", '<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url=/en/"><title>NizamLex</title><link rel="canonical" href="https://nizamlex.com/en/">')

    # CF Pages _redirects (naliev legacy prefix → nizamlex new URL)
    redirects = []
    for art in articles:
        n = art["article_number"]
        redirects.append(
            f"https://naliev.com/studies/sa-tax/sa/sa-vat-law-m113/art-{n}/* https://nizamlex.com/en/sa/vat/law/article-{n}/:splat 301"
        )
    redirects.append("https://naliev.com/studies/sa-tax/sa/sa-vat-law-m113/* https://nizamlex.com/en/sa/vat/law/ 301")
    write(SITE / "_redirects", "\n".join(redirects) + "\n")

    print(f"built {sum(1 for _ in SITE.rglob('*.html'))} HTML pages")
    print(f"sitemap: {sum(1 for _ in open(SITE / 'sitemap.xml').read().split('<url>'))-1} urls")


if __name__ == "__main__":
    main()
