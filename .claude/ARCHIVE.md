# ARCHIVE — nizamlex.com

Completed tasks and research results. Append-only. BACKLOG.md holds only open work.

## Completed tasks

| ID | Task | Done |
|---|---|---|
| NZML-053 | **(c) Copyright citation gate CLOSED** — M/41 Art 7 (both decree and article wrong) replaced with **M/169 Art 4 ¶2**. M/41 was repealed in 2026 by Royal Decree M/169 (14/08/1447 AH, in force 12 Aug 2026); within old M/41 the exclusion was Art 4(1), not Art 7. New SSOT entry `references.copyright_exception_official_texts` in `data/acts_registry.yaml` carries verbatim AR text + SHA-256 (NFC recipe) + Umm Al-Qura primary-source URLs + 4 secondary law-firm triangulations. `docs/decision-policy-m41.md` → `docs/decision-policy-m169.md` (git mv preserving history) with full rewrite + changelog. 4 hardcoded M/41 strings in build.py patched. CLAUDE.md gate block closed. Commits `9cb7af7` → deploy `0f78eaed`. | 2026-12-23 |
| NZML-063 | **(a) Three real Laws restored** via Jeddah VM after 2026-12-23 mislabel incident. **Arbitration Law M/34** 58/58 arts, GUID `5535039e-13da-43f6-8f53-a9a700f26485`, commit `5577d29` → `a506e441`. **Bankruptcy Law M/50** 231/231 arts, GUID `68204119-84f1-4789-8fad-a9ec014c3788`, commit `aad5c68` → `cf29428a`. **Law of Commercial Courts M/93** 94/96 arts, GUID `38334008-3b70-4c6c-b3af-aba3016a8061`, commit `39246a0` → `cb69abc2`. Alt-GUIDs for Arbitration & Bankruptcy were the second hits in Wave 2 search that the first-hit-wins scraper ignored; M/93's real GUID was found via Google (Wave 2 query "نظام المحكمة التجارية" singular returned only the 1931 code). `src/parse/parse_boe_popups.py` title fixed to 2020 plural "نظام المحاكم التجارية". All three passed the NZML-061 ingest sanity gate. Registry `planned:` section now empty. IR re-scrape split to NZML-063b (fresh scrape from pinned GUIDs, not from quarantined JSONs). | 2026-12-23 |
| NZML-059 partial | **(b) Static agent-citation layer, partial.** b.1 crawler reachability audit: robots.txt pre-approved all AI bots (GPTBot/ChatGPT-User/OAI-SearchBot/ClaudeBot/anthropic-ai/PerplexityBot/Google-Extended/Applebot/DuckAssistBot/cohere-ai/Meta-External* — 20 agents listed Allow:/). b.2 `/updates/` expanded from 1-line launch stub into a 7-entry reverse-chronological corrections feed, bilingual EN+AR, full 2026-12-23 incident write-up. b.3 JSON-LD Legislation fixes applied across all page types: `legislationJurisdiction` bare "SA" → Country object with @type/name/identifier, added `legislationLegalForce: InForce`, `publisher` → `sdPublisher`. Commits `6d4a514` → `12ab34e0`, `9687ec3` → `c2ab466f`. Remaining b.3/b.4/b.5 tracked under NZML-065. | 2026-12-23 |
| NZML-061 | **Ingest sanity gate** shipped. `data/acts_registry.yaml` (schema_version 1: 2 in_force + 3 quarantined + 3 planned, with royal_decree, hijri_year, ar/en name, expected_article_count±tolerance, pinned boe_viewer_guid, external_oracle URIs, quarantine_reason, unpublish_commit). `src/validate/ingest_sanity.py` fail-closed loader: Arabic preamble inferrer (law/ir/historical) across broadened IR-opening + closing-clause + Art 1 cross-RD + archaic-marker heuristics, plus BOE_ACTS↔registry cross-check that parses only top-level act_ids. Wired into `scripts/release.py` before build (new exit code 5, no `--skip` flag — fail-closed). Golden-set `tests/test_ingest_sanity.py`: 16/16 green. Live gate: 9/9 PASS. End-to-end test suite: 25/25. | 2026-12-23 |
| NZML-INC1 | **Incident 2026-12-23**: 3 Wave 2 acts mislabelled, discovered in two passes. (1) Arbitration IR (19) under "M/34 Law" + 1931 Ottoman Commercial Code (633) under "M/93 Law" — first surgical C (`0cea0a88`, commit `10e9f6a`). (2) **Bankruptcy IR (98) under "M/50 Law" — found during OTD EN merge when the Bankruptcy EN PDF had 231 articles vs our 98**. First-pass audit missed it (narrow `IR_HALLMARK_OPENINGS`). Second surgical C (`3d905040`, commit pending), CF cache purged. Audit script broadened with `"في هذه اللائحة"` variants + `ART1_REFS_PARENT_LAW` flag (all 3 quarantined IRs now trigger). Re-audit on 18 remaining acts: zero mislabel. 3491 HTML pages, 9/9 tests. Postmortem: `docs/incident-2026-12-23-boe-mislabel.md`. DEVIATIONS logged. Followup: NZML-061 ingest sanity gate, NZML-063 re-scrape real M/34 + M/50 + M/93. | 2026-12-23 |
| NZML-007 | Owner registered `sc-domain:nizamlex.com` in GSC + granted service-account access. | 2026-12-20 |
| NZML-008 | Initial sitemap submitted (270 URLs, 0 warnings). | 2026-12-20 |
| NZML-012 | `docs/naming-and-reserved-words.md` KSA MCI reserved-word audit. | 2026-12-20 |
| NZML-013 | `tests/test_build.py` — 9 unit tests (sitemap/canonical/hreflang/placeholders/codenames/`_redirects`/fidelity/numeric-diff). | 2026-12-20 |
| NZML-017 | Art 53 extraction: footnote split from body; royal order numbers fixed. (`9432b06`) | 2026-12-20 |
| NZML-018 | `numeric_diff.py` — lam-alif, page-numbers, U+066B thousands sep; caught+fixed Art 2/3/53 AR fidelity defects. | 2026-12-20 |
| NZML-021 | `llms.txt` at `/` with honest provenance + AI-cite guidance. (`3dff856`) | 2026-12-20 |
| NZML-023 | `scripts/release.py` wrapper: build → deploy → smoke → optional TG. Absorbs NZML-005. | 2026-12-20 |
| NZML-025 | Migrated from karab-Caddy to Cloudflare Pages (Direct Upload via cf-write). | 2026-12-20 |
| NZML-030 | /about/ versioning policy paragraph (EN + AR). | 2026-12-20 |
| NZML-031 | CF Zone Transform Rules for CSP + Permissions-Policy (ruleset `d8926d80…`). All 5 security headers live. | 2026-12-20 |
| NZML-033 | `scripts/gsc_query.py` ad-hoc GSC query (queries/pages/countries/coverage). | 2026-12-20 |
| NZML-014 | Phase 2A — 7 text-layer acts via `enrich_phase2a.py` (gcc-vat, einvoicing-reg/res, gstc-rules, gstc-committee-rules, rett-law/ir); 192 articles; URL hierarchy `/{lang}/sa/{vat,rett,disputes}/{slug}/`. | 2026-12-21 |
| NZML-035 | CF Zone Redirect Rules (`3159eb7e…`): www→apex, apex-root→/en/, legacy `/vat/decisions/*`→`/disputes/decisions/*`. | 2026-12-21 |
| NZML-036 | Validator improvements — lint_n3_presentation_forms + AR_TO_WESTERN already existed; blind vision spot-check deferred (vision pipeline retired by Path 1 pivot anyway). | 2026-12-21 |
| NZML-037 | 543 verified GSTC decisions flip — full AR verbatim at `/{lang}/sa/disputes/verified-decisions/`, policy basis `docs/decision-policy-m41.md`, rollback triggers in CLAUDE.md. Old 154 abstracts kept at `/decisions/`. | 2026-12-21 |
| NZML-040 | Versioning infrastructure: /about/ quarterly rewrite, `data/sources.json` schema, `.source-banner` UI, build freshness warning, sitemap `<lastmod>`=snapshot_date, 1-URL tripwire script (Labor slot ready). Deploy `acc28217`. | 2026-12-21 |
| NZML-039 | 543 Haiku 4.5 MT translations ($30.73), stratified Fable QA 77 samples ($36.80, 49% MAJOR), Fable retranslate 38 MAJOR ($23.14). `render_verified_decision` updated for body_en with disclaimer. Live. | 2026-12-22 |
| NZML-041 | Oracle Cloud Free Tier VM in me-jeddah-1 (x86 E2.1 Micro Always Free, IP 80.225.65.155, geo-verified SA via ipinfo.io). SSH key `~/.ssh/oci_jeddah_vm`, OCI config `~/.oci/config`. | 2026-12-21 |
| NZML-042 | Raw boe.gov.sa corpus archive in `data/raw/boe/` (gitignored): 15/18 priority acts (labor, companies, civil-transactions, commercial-court, PDPL, income-tax, enforcement, VAT, RETT, bankruptcy, arbitration, investment, zakat, commercial-register, anti-concealment). VAT IR / Excise / GCC VAT missing because boe hosts royal decrees only (not implementing regs/multilateral agreements). | 2026-12-22 |
| NZML-015 | ❌ CANCELLED — Image-only vision pipeline no longer needed; boe archive has clean consolidated text. Superseded by NZML-043. | 2026-12-22 |
| NZML-016 | ❌ CANCELLED — Phase 3 (CIT/TP/Excise from scratch) no longer needed; boe archive has clean consolidated text. Superseded by NZML-043. | 2026-12-22 |
| NZML-044 | ❌ DROPPED — VAT IR / Excise / GCC VAT not on boe (different source). VAT + GCC VAT already in Phase 2A, Excise deferred (0 EN search volume). | 2026-12-22 |
| NZML-043 | Path 1 ingestion. 043a `parse_boe_popups.py` (243/245 articles, 124 amendments). 043b `render_boe_act_page` + status pills + inline amendment timeline + `/sa/labor/` group (`e77f2dc`). 043c Haiku MT 243 articles ($6.23, 0 errors). 043d homepage Labor tile. Final deploy `a28f1b71`, 2409 HTML pages. | 2026-12-22 |
| NZML-045 | Decision↔article linkage (`enrich_decision_links.py`). Ported 1700 links from sa-tax-ref `dx[]` into Phase 1 VAT Law (21/53), Phase 2A + 2B acts, and all 154 legacy decisions. New `related_articles_inline` helper + `related_decisions_inline` with paragraph markers. Deploy `7d567326`. | 2026-12-22 |
| NZML-050 | Point-in-time history timeline on Labor article permalinks + Hijri↔Gregorian converter (Umm al-Qura linear approximation, ±1 day). Original enactment → each amendment sorted by effective_date_hijri → Current consolidated. Deploy `4a579cd9`. | 2026-12-22 |
| NZML-051 | Phase 2B wave — 8 additional acts from sa-tax-ref (VAT IR, CIT Law + IR, TP Bylaws, Excise Law + IR, Zakat Decree + IR; 481 articles). 3 new groups (income-tax, excise, zakat). Haiku MT for VAT IR + CIT = 220 articles, $8.18, 0 errors. Final deploy `790a1724`. | 2026-12-22 |
| NZML-052 | Royal Decree gazette gallery (NZML-050 Option B). Playwright on Jeddah VM scrapes boe JS-rendered Viewer → extracts real JPG endpoints `GetViewerImage/?imageFileName=<guid>_Page_NNN.jpg` → 59 unique Labor Law decrees archived (602 JPGs, 37 MB) → `/{lang}/sa/royal-decrees/<guid>/` gallery pages with back-links to amended articles. Fable+Neon review: noindex applied (thin-content risk on young domain), collapsible gallery (English readers see metadata first), neutral wording ("cross-border legal reference" not "geo-availability"), disclaimer "not affiliated with BOE/Umm Al-Qura". Amendment timeline on article pages now links to our local gallery not boe. 3509 HTML + 602 JPG. Deploys `295c7e3d` (initial) + `5029a91d` (Neon fixes) + `790a1724` (final with VAT IR/CIT EN). | 2026-12-22 |
| IA refactor | Homepage split into "Tax Law" (6 tiles) + "Employment & Commercial Law" (Labor + 3 coming-soon). Related-decisions blocks on articles wrapped in `<details>` collapsed by default (ConsultantPlus-style ⓘ affordance per owner feedback). Hero re-titled "Saudi Law Reference". | 2026-12-22 |

## Dropped (do not resurrect without new signal)

| ID | Task | Why dropped |
|---|---|---|
| NZML-005 | standalone `scripts/deploy.sh` | Absorbed into NZML-023 release wrapper. |
| NZML-010 | Weekly CF analytics report | Fable + owner 2026-12-20: ritual on zero traffic, GSC manual check is sufficient. |
| NZML-019 | BibTeX / APA cite variants | Legal readers don't cite BibTeX. Plain-text cite with copy button is enough. |
| NZML-024 | DNS-01 cert renewal watchdog | NZML-025 (CF Pages) obsoletes the whole Caddy renewal cycle. |
| NZML-032 | Decommission Caddy `nizamlex.com` block | Low priority, blocked on owner root. Harmless to leave. |

## Research

Reports from this project are saved under `~/reports/nizamlex-*/`:
- `~/reports/nizamlex-architecture-review-2026-12-20/` — Fable recommended migrating karab-Caddy → CF Pages.
- `~/reports/nizamlex-ux-review-2026-12-20/` — Fable UX critique.
- `~/reports/nizamlex-backlog-review-2026-12-20/` — Fable backlog prioritization.
- `~/reports/nizamlex-week1-fable-2026-12-20/` — Fable artefact review.
- `~/reports/nizamlex-expansion-2026-12-21/` — Fable + Neon: dual-track beyond-tax, Labor pilot as single biggest non-KSA EN draw.
- `~/reports/nizamlex-versioning-2026-12-21/` — Fable scoped NZML-040 (`superseded_article_id` dropped as Phase 4 premature).
- `~/reports/nizamlex-labor-source-2026-12-21/` — Fable + Neon: boe.gov.sa geo-blocked, use Jeddah VM; Neon caught WIPO=2005-only + missing amendments.
- `~/reports/nizamlex-rethink-2026-12-21/` — Fable supply-chain reframe (the decisive pivot): boe is a supply-chain improvement, not a demand threat. SERP competitors are Mondaq/Lexology, not boe. nizamlex = decisions corpus + current consolidated EN + cross-refs.
- `~/reports/nizamlex-nontax-demand-2026-12-21/` — Google Ads non-KSA EN demand: `saudi labor law` 720/mo, `saudi income tax` 720, `saudi employment contract` 480, decisions/PDPL/enforcement/commercial court = 0.
- `~/reports/nizamlex-boe-features-2026-12-22/` — Neon web-check: boe FR/DE/RU/ES are fake (Error 500), EN is abstract-only, historical editions tab is an empty label. OTD EN PDFs do exist on ministry mirrors (hrsd/misa/sadr/zatca/sdaia/eisar). Fable: cross-refs + decisions > OTD-fed EN > point-in-time.
