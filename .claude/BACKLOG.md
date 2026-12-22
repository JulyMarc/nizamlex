# BACKLOG — nizamlex.com

Last synced to reality 2026-12-20 after Phase 1 shipped, Week-1 closeout, and
pipeline-hardening pass (NZML-018 + NZML-013 + provenance/fidelity fixes).

## Week 1 (ship first)

| ID | Task | Priority | Status | Effort | Auto |
|---|---|---|---|---|---|
| NZML-017 | ✅ DONE 2026-12-20 (`9432b06`) — Art 53 extraction: footnote stripped from body; royal order numbers corrected (`25711` / `1445/04/08` / `26040`). | — | done | — | — |
| NZML-025 | ✅ DONE 2026-12-20 (`9432b06`) — Migrated from karab-Caddy to Cloudflare Pages (`scripts/deploy_pages.py`). | — | done | — | — |
| NZML-007 | ✅ DONE 2026-12-20 — Owner registered `sc-domain:nizamlex.com` + verified via TXT + granted `vatqa-gsc-reader@gtrendsapi-509219` Restricted role. | — | done | — | — |
| NZML-008 | ✅ DONE 2026-12-20 — Sitemap submitted (270 URLs, 0 warnings, 0 errors); indexed count 0 as expected on day of verification. | — | done | — | — |
| NZML-033 | ✅ DONE 2026-12-20 (`3943ea8`) — `scripts/gsc_query.py` ad-hoc GSC query (queries / pages / countries / coverage). | — | done | — | — |
| NZML-034 | Request Google indexing for the ~5 priority URLs (home, law landing, 2-3 top articles) via GSC UI "URL inspection → Request indexing" — rate-limited to ~10/day. Owner action. | medium | todo | tiny | false |
| NZML-021 | ✅ DONE 2026-12-20 (`3dff856`, provenance corrected) — `llms.txt` at `/` with honest extraction/validation provenance + AI-cite guidance. | — | done | — | — |
| NZML-006 | 301 redirect `naliev.com/studies/sa-tax/sa/sa-vat-law-m113/*` → `nizamlex.com/en/sa/vat/law/*` (**must be configured on `naliev.com` / `julymarc.github.io`**, not in `nizamlex/site/_redirects`). | high | todo | small | partial |
| NZML-035 | ✅ DONE 2026-12-21 — Zone Redirect Rules on `nizamlex.com`, ruleset `3159eb7e3ea740b890f49a87463f6a5a`, phase `http_request_dynamic_redirect`. Rule 1: `http.host eq "www.nizamlex.com"` → 301 to `concat("https://nizamlex.com", http.request.uri.path)` (preserve query). Rule 2: `http.host eq "nizamlex.com" and http.request.uri.path eq "/"` → 302 to `https://nizamlex.com/en/`. Verified: www/.../article-1/ → 301 apex same path; apex / → 302 /en/; /en/ still 200. | — | done | — | — |
| NZML-023 | ✅ DONE 2026-12-20 (`3dff856`) — `scripts/release.py` wrapper: build → deploy → smoke → TG notify. Absorbs NZML-005. | — | done | — | — |
| NZML-012 | ✅ DONE 2026-12-20 (`3dff856`) — `docs/naming-and-reserved-words.md` KSA MCI policy audit added. | — | done | — | — |
| NZML-030 | ✅ DONE 2026-12-20 (`3dff856`) — About page versioning policy paragraph added (EN + AR). | — | done | — | — |
| NZML-031 | ✅ DONE 2026-12-20 (`ffd7d45`) — Owner expanded cf-write with `Zone:Transform Rules:Edit`. Created ruleset `d8926d803448483a86303adeb6071483` on nizamlex.com zone in phase `http_response_headers_transform` that sets CSP + Permissions-Policy. All 5 security headers now live. | — | done | — | — |
| NZML-032 | Decommission `nizamlex.com` block in `/etc/caddy/Caddyfile` + delete `/var/www/nizamlex.com/` once CF Pages is proven stable (1 week). Blocked on owner root session. | low | blocked | tiny | false |

## Week 2 (pipeline hardening + Phase 2A start)

| ID | Task | Priority | Status | Effort | Auto |
|---|---|---|---|---|---|
| NZML-018 | ✅ DONE 2026-12-20 — Fixed lam-alif ordinal reversals, page-number/footnote stripping, and U+066B thousands sep in `src/validate/numeric_diff.py` (53/53 parsed, 0 flagged). Audit caught & fixed real AR fidelity defects in Art 2 (missing `الفقرة (2) من` + leaked Ch. 2 heading), Art 3(3) (wrong deregistration paragraph + truncated 5(أ)), and Art 53 footnote royal order numbers. | — | done | — | — |
| NZML-013 | ✅ DONE 2026-12-20 — Added `tests/test_build.py` (9 tests: sitemap resolution/count, canonical, hreflang, zero `href="#"` placeholders, zero internal codename leaks, `_redirects` syntax, Art 2/3/53 fidelity regressions, numeric-diff validator). | — | done | — | — |
| NZML-014 | ✅ DONE 2026-12-21 — Phase 2A shipped (192 articles across 7 acts, text-layer). Pivot: pdftotext extraction showed sa-tax-ref AR is already clean for these acts (unlike VAT Law M/113 where pypdf mangled BiDi) — so Phase 2A uses `src/parse/enrich_phase2a.py` → sa-tax-ref directly, no vision needed. URL hierarchy: `/{lang}/sa/{vat,rett,disputes}/{slug}/`. Decisions moved from `/sa/vat/decisions/` → `/sa/disputes/decisions/` with 301 via Zone Redirect Rules (rules 3 + 4 in ruleset `3159eb7e...`). Site now 831 HTML pages (was 273). | — | done | — | — |
| NZML-036 | ✅ PARTIAL-DONE 2026-12-21 — On inspection (a) `lint_n3_presentation_forms` already in `src/validate/bidi_linters.py` and (c) `AR_TO_WESTERN` digit normalization already in `src/validate/numeric_diff.py` (both from Phase 1). (b) blind 10% vision spot-check per act — deferred to Phase 2B when the vision pipeline is actually active for image-only acts. | — | done | — | — |
| NZML-038 | Labor Law pilot — pivoted 2026-12-21: feed from boe.gov.sa via Jeddah VM (NZML-041). Full consolidated AR text at `https://laws.boe.gov.sa/BoeLaws/Laws/LawDetails/08381293-6388-48e2-8ad2-a9a700f2aa94/1` (273 KB, 50+ articles with status pills, M/51 + amendments through M/44 2024). Replaces original "vision-extract from owner-fetched PDF" plan. Depends on NZML-043 (boe ingestion pipeline). Positioning per Fable rethink: Labor is the single biggest non-KSA EN draw (720/mo in US+GB+IN+DE+AE, 2900/mo global). Non-moat on its own — decisions↔article linkage is the differentiator. | high | blocked | medium | false |
| NZML-037 | ✅ DONE 2026-12-21 — Decisions flip shipped: 543 verified GSTC decisions (VAT) live at `/{lang}/sa/disputes/verified-decisions/` with full verbatim AR (median 5.6 KB), attribution + SHA256 + policy footer. Policy basis `docs/decision-policy-m41.md`; rollback triggers in root `CLAUDE.md`. Old 154 truncated summaries kept at `/decisions/` as "abstracts (older)". 1919 HTML pages total (was 831). EN full-text MT is NZML-039. | — | done | — | — |
| NZML-039 | Machine-translate the 543 verified-decision full AR bodies to EN via Claude Haiku 4.5 (via `claude --print` CLI; subscription path — no standalone API key). Owner API-budget OK 2026-12-21 (soft cap $40, dry-run projection ~$32). Followed by stratified Fable QA ~18% sample (50 random + targeted longest/shortest/pdpl/higher-committee); MAJOR/REJECT re-translated via Fable. In-progress tmux session `nzml039`, log `logs/nzml039-*.log`. Scripts: `scripts/mt_decisions.py`, `scripts/qa_mt_sample.py`. | medium | in_progress | medium | false |
| NZML-040 | ✅ DONE 2026-12-21 (deploy `acc28217`) — Versioning infrastructure. Fable-reviewed scope (`~/reports/nizamlex-versioning-2026-12-21/`): (1) **Hotfix**: /about/ "checked quarterly" rewritten to "best-effort basis" EN + AR. (2) **Schema**: `data/sources.json` — per-act `snapshot_date`, `pdf_sha256`, `pdf_source_url`, `amendments[]` (8 acts). (3) **UI**: `.source-banner` on every act page (consolidation line + snapshot date + SHA256 prefix + "View primary source (PDF)" button). (4) **Freshness warning**: `build.py` prints acts with `snapshot_date` older than 90 days. (5) **Sitemap**: `<lastmod>` = `snapshot_date` for act/article URLs (1654 URLs @ 2026-12-21 + 108 @ 2026-12-20). (6) **Tripwire**: `scripts/tripwire.py` + `data/tripwire_sources.json` — generic URL hash watch with TG alert; Labor URL slot ready, blocked on owner VPN + boe.gov.sa PDF download. `superseded_article_id` + previous-versions `/archive/` + diff viewer deferred to Phase 4 (trigger = first real amendment on a published act, see docs/decision-policy-m41.md counterpart). | — | done | — | — |

## Later

| ID | Task | Priority | Status | Effort | Auto |
|---|---|---|---|---|---|
| NZML-015 | ❌ CANCELLED 2026-12-22 (Path 1 pivot). Image-only vision pipeline no longer needed — boe.gov.sa has clean consolidated text for VAT IR + Zakat + all tax acts via NZML-041 Jeddah VM. Superseded by NZML-043 boe ingestion. | — | done | — | — |
| NZML-020 | Decisions listing: client-side filter by year + substring (activate when count > 400) | medium | todo | small | true |
| NZML-016 | ❌ CANCELLED 2026-12-22 (Path 1 pivot). CIT + TP + Excise now fed from boe.gov.sa consolidated text via NZML-041 VM. Superseded by NZML-043. | — | done | — | — |
| NZML-022 | Custom 404 page | low | todo | tiny | true |
| NZML-009 | `scripts/tripwire.py` — daily ZATCA/GSTC change watch, TG alert. Defer 2–4 weeks; VAT law changes rare, monthly manual check cheaper. | low | todo | small | true |

## Dropped (do not resurrect without new signal)

| ID | Task | Why dropped |
|---|---|---|
| NZML-010 | Weekly CF analytics report | Ritual on zero traffic; GSC manual check is sufficient until real traffic lands. Fable + owner 2026-12-20. |
| NZML-019 | BibTeX / APA cite variants | Legal readers and ZATCA consultants don't cite BibTeX. Plain-text cite with copy button is enough (already shipped). |
| NZML-024 | DNS-01 cert renewal watchdog | NZML-025 (CF Pages migration) obsoletes the whole Caddy renewal cycle. |
| NZML-005 | standalone `scripts/deploy.sh` | Rolled into NZML-023 (release wrapper). |

## Blocked by

- NZML-008 blocked on NZML-007.
- NZML-015, NZML-016 blocked on NZML-014 + fixed dual-vision protocol + GSC data.
- NZML-025 blocks none of the other week-1 items because migration cutover is incremental.

## Priority stack (Fable, 2026-12-20)

- Fix known defects before adding content (NZML-017 + Art 2/3/53 fidelity fixes — done, pending deploy).
- Harden validator before 3× content scale-up (NZML-018 + NZML-013 — done).
- Trust-layer complete (About methodology corrected + llms.txt + schema.org/Legislation + translation badge).
- Next: deploy current fixes → NZML-006 (`naliev.com` 301) + NZML-034 (GSC request indexing) + NZML-035 (`www` Redirect Rule) → NZML-014 (Phase 2A text-layer acts).
