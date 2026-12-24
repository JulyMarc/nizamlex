"""VAT Law M/113 (Phase 1) renderers — legacy path (NZML-079 refactor step 5).

Renders the first-shipped 53-article VAT Law from the enriched Phase 1
JSON (`data/extracted/vat-law-m113.enriched.json`). This is the pre-PIT
renderer that the PIT Pivot v2 Pathfinder 1a (NZML-083..090) will
eventually replace with `pit_viewer.py`. Kept intact for continuity
until the new path reaches prod.

All HTML output byte-identical to pre-refactor build.py.
"""
from __future__ import annotations

import json
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from core import (
    BASE_URL,
    BRAND,
    CHAPTERS_EN,
    VAT_LAW_ACT_ID,
    _article_history_html,
    _boe_amendment_timeline_html,
    bidi_safe,
    boe_viewer_url,
    cite_block,
    consolidation_banner,
    disclaimer,
    esc,
    footer_html,
    group_by_chapter,
    head,
    masthead,
    prev_next,
    related_decisions_inline,
    source_meta_line,
    t,
    translation_badge,
)
from pit_viewer import article_versions_html, earlier_version_html, law_date_picker


def render_article_page(
    art: dict,
    lang: str,
    total: int,
    all_decisions: dict,
    act_meta: dict,
    versions: list[dict],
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
    desc = " ".join(body.split())
    desc = desc if len(desc) <= 160 else desc[:160].rsplit(" ", 1)[0]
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
        "legislationDateVersion": art["effective_date"],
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
        + source_meta_line(lang, act_meta, "", "M/113", edition=art["version_label"])
        + translation_badge(lang)
        + f'<div class="body" lang="{lang}" dir="{dir_attr}"{translate_attr}>{esc(body)}</div>'
        + ar_excerpt
        + article_versions_html(versions, lang)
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
        + cite_block(lang, n, art["version_label"])
        + prev_next(lang, n, total)
        + "</article></div>"
        + footer_html(lang)
        + "</body></html>\n"
    )


# ============================================================
# Full-law single-page view (ConsultantPlus pattern)
# ============================================================

def render_law_page(articles: list[dict], lang: str, act_meta: dict, all_decisions: dict,
                    versions: dict[int, list[dict]]) -> str:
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
                f"{earlier_version_html(versions[n], lang)}"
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
        head(title, lang, path, desc, twins=True)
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
        + translation_badge(lang, "/ar/sa/vat/law/")
        + law_date_picker(versions, lang)
        + "".join(body_sections)
        + "</div></div></div>"
        + footer_html(lang)
        + "</body></html>\n"
    )


# ============================================================
# Decisions, home, about, updates, group landing
# ============================================================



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
