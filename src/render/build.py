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
import sys as _sys
from pathlib import Path

# NZML-079 refactor step 1: import shared primitives from core.py sibling.
# build.py is invoked as a script (`python3 src/render/build.py`), so sibling
# modules need the directory on sys.path before import.
_sys.path.insert(0, str(Path(__file__).resolve().parent))
from core import (
    ROOT,
    ENRICHED,
    DECISIONS,
    SOURCES_REGISTRY_PATH,
    SITE,
    BRAND,
    TAG,
    BASE_URL,
    VAT_LAW_ACT_ID,
    FRESHNESS_WARN_DAYS,
    _REGISTRY_PATH,
    _ACTS_REGISTRY,
    boe_viewer_url,
    SOURCES_REGISTRY,
    CHAPTERS_EN,
    normalize_decree,
    esc,
    bidi_safe,
    t,
    # NZML-079 step 2: CSS/JS assets + chrome
    STYLE_CSS,
    APP_JS,
    THEME_JS,
    _asset_hash,
    CSS_V,
    JS_V,
    THEME_V,
    canonical_twin_urls,
    head,
    masthead,
    disclaimer,
    translation_badge,
    footer_html,
    # NZML-079 step 3: shared helpers
    group_by_chapter,
    get_source_info,
    _days_since,
    history_jump_button,
    special_act_banner,
    consolidation_banner,
    freshness_warnings,
    source_meta_line,
    cite_block,
    prev_next,
    related_decisions_inline,
    related_articles_inline,
    GROUPS,
    # NZML-079 step 5: pages + shared history + hijri + twin writers
    render_home,
    render_about,
    render_updates,
    _article_history_html,
    hijri_to_gregorian,
    _boe_amendment_timeline_html,
    _boe_status_pill,
    write,
    write_article_twins,
    write_decision_twins,
    BOE_VIEWER_PREFIX,
    DECREES_RAW,
    _decree_slug,
    _decree_viewer_url,
)
# NZML-079 step 4: GSTC decision renderers (legacy + verified).
from decisions import (
    render_decisions_landing,
    render_decision,
    render_verified_decision,
    render_verified_decisions_landing,
    render_group_landing_disputes,
)
# NZML-079 step 5: VAT Law M/113 Phase 1 legacy renderers.
from phase1_vat import (
    render_article_page,
    render_law_page,
    render_group_landing,
)



# ============================================================
# Article permalink page (one article, clean focused view)
# ============================================================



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



# NZML-050 Option B — JPG scans of Royal Decree gazettes archived locally so we can
# serve authoritative pre-amendment visual snapshots without boe's JS viewer.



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
