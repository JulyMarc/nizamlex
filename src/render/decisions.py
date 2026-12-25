"""GSTC decision renderers (NZML-079 refactor step 4).

Houses both:
  - Legacy abstract decision pages (render_decisions_landing + render_decision)
    for the 154 pre-NZML-037 short-summary decisions under
    /sa/disputes/decisions/.
  - Verified full-text decisions (render_verified_decision +
    render_verified_decisions_landing + render_group_landing_disputes)
    for the 543 PDPL-redacted VERIFIED_OFFICIAL decisions shipped by
    NZML-037 under /sa/disputes/verified-decisions/.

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
    TAG,
    GROUPS,
    boe_viewer_url,
    bidi_safe,
    esc,
    t,
    head,
    masthead,
    disclaimer,
    translation_badge,
    footer_html,
    related_articles_inline,
)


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
        ("Rules of the Zakat, Tax and Customs Settlement Committees", "/en/sa/disputes/gstc-rules/", True, "9 articles"),
        ("Working Rules of the Zakat, Tax and Customs Committees", "/en/sa/disputes/gstc-committee-rules/", True, "51 articles"),
        ("Verified GSTC decisions (full text)", "/en/sa/disputes/verified-decisions/", True, "543 decisions"),
        ("GSTC decision abstracts (older)", "/en/sa/disputes/decisions/", True, f"{n_decisions} abstracts"),
    ]
    acts_ar = [
        ("قواعد وإجراءات عمل لجان تسوية الخلافات والمنازعات الزكوية والضريبية والجمركية", "/ar/sa/disputes/gstc-rules/", True, "9 مادة"),
        ("قواعد عمل اللجان الزكوية والضريبية والجمركية", "/ar/sa/disputes/gstc-committee-rules/", True, "51 مادة"),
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

