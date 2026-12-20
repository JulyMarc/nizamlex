# BACKLOG — nizamlex.com

Last synced to reality 2026-12-20 after Phase 1 shipped and Fable backlog review
(`~/reports/nizamlex-backlog-review-2026-12-20/verdicts.md`).

## Week 1 (ship first)

| ID | Task | Priority | Status | Effort | Auto |
|---|---|---|---|---|---|
| NZML-017 | Art 53 extraction: strip page-footnote contamination from body (AR + EN) | critical | todo | tiny | true |
| NZML-025 | Migrate from karab-Caddy to Cloudflare Pages (owner decided 2026-12-20) | critical | todo | medium | partial |
| NZML-007 | ✅ DONE 2026-12-20 — Owner registered `sc-domain:nizamlex.com` + verified via TXT + granted `vatqa-gsc-reader@gtrendsapi-509219` Restricted role. | — | done | — | — |
| NZML-008 | ✅ DONE 2026-12-20 — Sitemap submitted (270 URLs, 0 warnings, 0 errors); indexed count 0 as expected on day of verification. | — | done | — | — |
| NZML-033 | `scripts/gsc_query.py` — ad-hoc GSC query (queries / pages / countries / coverage). No cron, called when needed. Added 2026-12-20. | — | done | — | — |
| NZML-034 | Request Google indexing for the ~5 priority URLs (home, law landing, 2-3 top articles) via GSC UI "URL inspection → Request indexing" — rate-limited to ~10/day. Owner action. | medium | todo | tiny | false |
| NZML-021 | Add `llms.txt` at `/` with content provenance + AI-cite guidance | high | todo | tiny | true |
| NZML-006 | 301 redirect `naliev.com/studies/sa-tax/sa/sa-vat-law-m113/*` → `nizamlex.com/en/sa/vat/law/*` | high | todo | small | partial |
| NZML-023 | `scripts/release.py` wrapper: build → deploy → cache-bust → smoke → TG notify. Absorbs NZML-005. | high | todo | small | true |
| NZML-012 | `docs/naming-and-reserved-words.md` — KSA MCI policy audit (CLAUDE.md references this file but it doesn't exist) | medium | todo | small | true |
| NZML-030 | About page: add "versioning policy" paragraph (what "consolidated as of" means, how amendments get recorded) | low | todo | tiny | true |
| NZML-031 | ✅ DONE 2026-12-20 — Owner expanded cf-write with `Zone:Transform Rules:Edit`. Created ruleset `d8926d803448483a86303adeb6071483` on nizamlex.com zone in phase `http_response_headers_transform` that sets CSP + Permissions-Policy. All 5 security headers now live (HSTS, nosniff, referrer-policy, CSP, Permissions-Policy). | — | done | — | — |
| NZML-032 | Decommission `nizamlex.com` block in `/etc/caddy/Caddyfile` + delete `/var/www/nizamlex.com/` once CF Pages is proven stable (1 week). Blocked on owner root session. | low | blocked | tiny | false |

## Week 2 (pipeline hardening + Phase 2A start)

| ID | Task | Priority | Status | Effort | Auto |
|---|---|---|---|---|---|
| NZML-018 | pdftotext ARTICLE_RE: catch all 53 VAT-law article headers (currently 32/53) for real numeric-diff coverage | high | todo | small | true |
| NZML-013 | Build-pipeline tests: canonical, hreflang, sitemap URL count, `href="#"` placeholders | high | todo | small | true |
| NZML-014 | Phase 2A — text-layer VAT family acts: VAT IR + GCC VAT Agreement + RETT + E-invoicing Resolution + GSTC committee rules + GSTC general rules (~192 articles, ~382 decision-links) | high | todo | large | true |

## Later

| ID | Task | Priority | Status | Effort | Auto |
|---|---|---|---|---|---|
| NZML-015 | Phase 2B — image-only acts (sa-vat-ir, sa-zakat-ir, zakat royal decree). Dual-vision + numeric-diff protocol fixed BEFORE start. Zakat priority driven by Google Ads 50k+ qm demand. | high | blocked | large | false |
| NZML-020 | Decisions listing: client-side filter by year + substring (activate when count > 400) | medium | todo | small | true |
| NZML-016 | Phase 3 — Income tax + Excise, prioritised by 2-week GSC data after NZML-015 lands | medium | blocked | xlarge | false |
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

- Fix known defects before adding content (NZML-017 before Phase 2A).
- Harden validator before 3× content scale-up (NZML-018, NZML-013 before NZML-014).
- Trust-layer first (About methodology + llms.txt + schema.org/Legislation + translation badge).
  Three of four already shipped; NZML-021 llms.txt is the gap.
