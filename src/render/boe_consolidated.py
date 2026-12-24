"""BOE-sourced act renderers (NZML-079 refactor step 7).

Renders consolidated-text BOE acts ingested via Jeddah VM through
`src/parse/parse_boe_popups.py`: Labor Law M/51, PDPL M/19, Arbitration
Law M/34, Bankruptcy Law M/50, Commercial Courts Law M/93, plus the
IRs for Arbitration and Bankruptcy.

Each act's extracted JSON (`data/extracted/boe-*.json`) carries
`act` metadata + `articles[].amendments[]` with the BOE popup content
(decree + Hijri date + text + viewer PDF). Label was corrected 2026-12-23
to "As-enacted text + amendments listed above" since BOE's `body_ar`
is empirically the original enactment, not a current consolidation
(Labor Art 75 shows pre-M/46 2005 notice periods; PDPL Art 5 shows
pre-M/148 `كتابية`).

Future PIT replacement: once Pathfinder 1a (VAT) proves the method,
BOE acts migrate to `pit_viewer.py` with materialized redactions per
amendment event. Until then this module ships the "as-enacted +
amendment popups" output that's byte-identical to pre-refactor build.py.

Does NOT include render_group_landing_disputes (that's decisions.py),
render_group_landing_rett/income_tax/excise/zakat (phase2a.py), nor
render_group_landing (phase1_vat.py).
"""
from __future__ import annotations

import json
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from core import (
    BASE_URL,
    BOE_VIEWER_PREFIX,
    BRAND,
    GROUPS,
    _article_history_html,
    _boe_amendment_timeline_html,
    _boe_status_pill,
    _decree_viewer_url,
    boe_viewer_url,
    consolidation_banner,
    disclaimer,
    esc,
    footer_html,
    head,
    hijri_to_gregorian,
    history_jump_button,
    masthead,
    normalize_decree,
    t,
    translation_badge,
)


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
