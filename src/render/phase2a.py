"""Phase 2A text-layer-ingested act renderers (NZML-079 refactor step 6).

Renders VAT/RETT/Excise/Zakat/E-invoicing/GSTC Rules/TP Bylaws from
their enriched JSON files in `data/extracted/*.phase2a.json`. These
acts came in via `src/parse/enrich_phase2a.py` directly from
`~/projects/sa-tax-ref/` (frozen authoring repo) — ZATCA PDF text
layer was already clean enough that pdftotext extraction worked
without the vision pipeline the Phase 1 VAT Law required.

List of Phase 2A act IDs lives in PHASE2A_ACTS below. Group landings
for RETT, Income Tax, Excise, Zakat are included here (they're
Phase 2A-sourced). VAT group landing lives in phase1_vat.py; Labor
and other BOE-sourced landings live in boe_consolidated.py; disputes
landing lives in decisions.py.

All HTML output byte-identical to pre-refactor build.py.
"""
from __future__ import annotations

import json
import re
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from core import (
    BASE_URL,
    BRAND,
    GROUPS,
    _article_history_html,
    _boe_amendment_timeline_html,
    _boe_status_pill,
    bidi_safe,
    boe_viewer_url,
    consolidation_banner,
    disclaimer,
    esc,
    footer_html,
    head,
    history_jump_button,
    masthead,
    related_decisions_inline,
    source_meta_line,
    special_act_banner,
    t,
    translation_badge,
)
from pit_viewer import article_versions_html, earlier_version_html, editions_html, law_date_picker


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


def bis_label(key: str, lang: str) -> str:
    """"36bis2" -> "Article 36 bis (2)"; empty for any other key."""
    m = re.fullmatch(r"(\d+)bis(\d?)", key)
    if not m:
        return ""
    return t(lang, f"Article {m[1]} bis", f"المادة {m[1]} مكرر") + (f" ({m[2]})" if m[2] else "")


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
    pit = enriched.get("pit") or {}
    act_start = min((v["effective_from_gregorian"] for vs in pit.values() for v in vs), default="")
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
            f'{earlier_version_html(pit.get(a["article_number"], []), lang, act_start)}'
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
        + source_meta_line(lang, {"official_source": act["official_source"]}, act["effective_date"], edition=act.get("edition") or act.get("version_label"))
        + translation_badge(lang, f"/ar/sa/{group}/{slug}/")
        + (law_date_picker(enriched["pit"], lang, act["id"]) + editions_html(enriched["pit"], lang, act["id"])
           if enriched.get("pit") else "")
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
    desc = " ".join(body.split())
    desc = desc if len(desc) <= 160 else desc[:160].rsplit(" ", 1)[0]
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
            f'<p class="source-note">Source: {"ZATCA PDF, " + act["edition"]["en"].lower().replace("april", "April") if act.get("edition") else "sa-tax-ref enriched data from ZATCA PDF"}. '
            f'Full AR page: <a href="{ar_full}">here</a>.</p>'
            "</details>"
        )

    # Prev/next nav
    pn_parts = []
    if prev_k is not None:
        prev_href = _p2a_article_url(lang, group, slug, prev_k)
        prev_label = t(lang, "Previous", "السابقة")
        prev_short = bis_label(prev_k, lang) or prev_k.capitalize() if isinstance(prev_k, str) and not prev_k.isdigit() else (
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
        next_short = bis_label(next_k, lang) or next_k.capitalize() if isinstance(next_k, str) and not next_k.isdigit() else (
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
            f"({act['edition']['en'] if act.get('edition') else art['version_label']['en'].replace('Text in', 'text in') if art.get('version_label') else 'consolidated as of ' + act['effective_date']}). NizamLex, {url}"
        )
    cite_html = (
        f'<div class="cite-block"><h3>{t(lang, "Cite this article", "الاستشهاد")}</h3>'
        f'<div class="cite-text">{cite_text}</div></div>'
    )

    versions = (enriched.get("pit") or {}).get(n, [])
    jump = history_jump_button(lang, "versions") if len(versions) > 1 else \
        history_jump_button(lang) if art.get("amendments") and not act.get("edition") else ""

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
        "legislationDateVersion": art["effective_date"] if art.get("version_label") else act["effective_date"],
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
        + f'<h1>{esc(title_short)} {_boe_status_pill(art.get("status") or "current", lang) if art.get("amendments") else ""}{jump}</h1>'
        + special_act_banner(lang, act["id"], k)
        + consolidation_banner(lang, act["id"])
        + source_meta_line(lang, {"official_source": act["official_source"]}, act["effective_date"], edition=act.get("edition") or art.get("version_label") or act.get("version_label"))
        + translation_badge(lang)
        + f'<div class="body" lang="{lang}" dir="{dir_attr}"{translate_attr}>{esc(body)}</div>'
        + ar_excerpt
        + (article_versions_html(enriched["pit"][n], lang, act["id"]) if enriched.get("pit") else "")
        # W0.1: unified point-in-time history block for Phase 2A. Reads
        # royal_decree + decree_date_hijri off the enriched act record; when
        # act ships without them (ZATCA PDF origin), the block renders
        # "Original text" without a decree label.
        + ("" if act.get("edition") else  # the versions above replace the history block
           _article_history_html(art, act, lang) + _boe_amendment_timeline_html(art.get("amendments") or [], lang))
        + related_decisions_inline(art.get("related_decisions") or [], all_decisions or {}, lang)
        + cite_html
        + prev_next_html
        + "</article></div>"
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
