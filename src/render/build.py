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
from pit_viewer import EXIT_SIG_FAILURE, PIT_DIR, load_versions, pit_build_gate, twin_versions, version_label, write_law_twins
from phase1_vat import (
    render_article_page,
    render_law_page,
    render_group_landing,
)
# NZML-079 step 6: Phase 2A renderers + their group landings.
from phase2a import (
    PHASE2A_ACTS,
    _p2a_article_url,
    render_phase2a_act_page,
    render_phase2a_article_page,
    render_group_landing_rett,
    _render_group_landing,
    render_group_landing_income_tax,
    render_group_landing_excise,
    render_group_landing_zakat,
)
# NZML-079 step 7: BOE-sourced act renderers.
from boe_consolidated import (
    BOE_ACTS,
    _boe_article_url,
    render_royal_decree_gallery,
    render_boe_act_page,
    render_boe_article_page,
    render_group_landing_labor,
)


# Acts whose text never changed: one version per article in data/pit (docs/pit-vat-group-plan-2026-12-24.md).
PIT_SINGLE_VERSION_ACTS = ("sa-einvoicing-reg", "gcc-vat-agreement", "sa-rett-law", "sa-rett-ir",
                           "sa-gstc-committee-rules", "sa-gstc-rules")
PIT_AMENDED_ACTS = ("sa-einvoicing-res", "sa-excise-law", "sa-vat-ir")  # several versions, shown like those of the VAT Law


def main() -> None:
    data = json.loads(ENRICHED.read_text())
    decisions = json.loads(DECISIONS.read_text())
    articles = data["articles"]
    act_meta = data["act"]
    total = len(articles)
    if pit_build_gate(PIT_DIR):
        raise SystemExit(EXIT_SIG_FAILURE)
    versions = load_versions(articles)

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
            render_law_page(articles, lang, act_meta, decisions, versions),
        )

    write_law_twins(articles, versions)
    for art in articles:
        n = art["article_number"]
        for lang in ("en", "ar"):
            write(
                SITE / lang / "sa" / "vat" / "law" / f"article-{n}" / "index.html",
                render_article_page(art, lang, total, decisions, act_meta, versions[int(n)]),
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
            versions=twin_versions(versions[int(n)]),
            amendments=art.get("amendments"),
            snapshot_date=act_meta.get("version_date") or "2026-12-22",
            legislation_identifier=f"SA:RD:M/113-1438H:Art-{n}",
            text_status=art["version_label"]["en"],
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
        if act_id in PIT_SINGLE_VERSION_ACTS:
            enriched = phase2a_enriched[act_id]
            act_versions = load_versions(enriched["articles"], act_id)
            enriched["act"]["version_label"] = {
                lang: version_label(next(iter(act_versions.values())), lang, act_id) for lang in ("en", "ar")}
            for a in enriched["articles"]:
                a["versions"] = twin_versions(act_versions[int(a["article_number"])])
        if act_id in PIT_AMENDED_ACTS:
            enriched = phase2a_enriched[act_id]
            enriched["pit"] = load_versions(enriched["articles"], act_id)
            newest = max(enriched["pit"].values(), key=lambda vs: vs[0]["effective_from_gregorian"])
            enriched["act"]["version_label"] = {lang: version_label(newest, lang, act_id) for lang in ("en", "ar")}
            for a in enriched["articles"]:
                vs = enriched["pit"][a["article_number"]]
                a["versions"] = twin_versions(vs)
                a["version_label"] = {lang: version_label(vs, lang, act_id) for lang in ("en", "ar")}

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
                text_status=re.sub(r"<[^>]+>", "", special_act_banner("en", act["id"], k)),
                legislation_identifier=f"{act['id']}:Art-{k}",
                versions=a.get("versions"),
                group=group,
                slug=slug,
                edition=act.get("edition"),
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
        "## VAT Law as of a date",
        "",
        "Every version of every VAT Law article, with the dates it was in force. Only Articles 2 and 49 have",
        "changed since 1 January 2018. The Arabic text was compared with the Bureau of Experts and ZATCA texts.",
        "",
        f"- {BASE_URL}/en/sa/vat/law.md (Markdown), {BASE_URL}/en/sa/vat/law.json (JSON)",
        f"- One article: {BASE_URL}/en/sa/vat/law/article-2.md or .json",
        f"- Page for readers: {BASE_URL}/en/sa/vat/law/?date=2019-05-01",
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
