# BACKLOG — nizamlex.com

Open work only. Done tasks → `.claude/ARCHIVE.md`. Current objective per Path 1
(2026-12-22): commercial B2B spine (Labor / Companies / Civil Transactions / PDPL
/ Enforcement / Investment) fed from `laws.boe.gov.sa` via Jeddah VM, with the
543 GSTC decisions corpus + cross-agency practice layer as the unique moat.

## Summary

| ID | Task | Priority | Status | Effort | Auto |
|---|---|---|---|---|---|
| NZML-006 | 301 redirect `naliev.com/studies/sa-tax/sa/sa-vat-law-m113/*` → `nizamlex.com/en/sa/vat/law/*` | high | todo (owner) | small | false |
| NZML-034 | GSC "Request Indexing" for ~5 priority URLs | medium | todo (owner) | tiny | false |
| NZML-038 | Labor Law pilot — AR + EN both live; awaits NZML-034 Request Indexing + 60-90d GSC gate for traction signal | high | review | medium | false |
| NZML-043 | ✅ DONE 2026-12-22 — Path 1 pivot execution (all a/b/c/d sub-tasks shipped). Labor Law 243 articles × EN + AR live with amendment timelines. See ARCHIVE.md. | — | done | — | — |
| NZML-045 | ✅ DONE 2026-12-22 — sa-tax-ref's 1700 decision↔article links ported. 154/154 legacy decisions have related_articles; VAT Law 21/53, VAT IR 44/82, CIT Law 28/69 etc. Both sides render inline. Deploy `7d567326`. | — | done | — | — |
| NZML-046 | Cross-agency unification: Labor article ↔ HRSD circulars / ZATCA / MISA pointers | medium | todo | large | partial |
| NZML-047 | OTD PDF ingestion (Labor EN from hrsd/misa, use as canonical base, Haiku translates only delta) | medium | todo | medium | true |
| NZML-048 | Companies Law (M/132) — second boe act after Labor pilot GSC gate (~6–8 weeks) | medium | blocked | medium | true |
| NZML-049 | Delegation links parser — resolve `تحدد اللائحة ...` → implementing-reg article pointer | low | todo | medium | true |
| NZML-050 | ✅ DONE 2026-12-22 — point-in-time history timeline on Labor article permalinks with Hijri↔Gregorian converter. Each amended article: Original (M/51 1426-08-23H = 2005-09-27) → Amended by M/134 (2019-07-30) → Amended by M/44 (effective 2025-02-19) → Current. Deploy `4a579cd9`. | — | done | — | — |
| NZML-051 | Phase 2B wave — 8 additional sa-tax-ref acts shipped (VAT IR, CIT Law + IR, TP Bylaws, Excise Law + IR, Zakat Decree M/40 + IR). 481 new articles. 3 new groups (income-tax, excise, zakat). Homepage rewritten to 7 active tiles. Awaits final MT batch for VAT IR + CIT EN (~$8 Haiku, running). | medium | review | medium | partial |
| NZML-020 | Decisions listing: client-side year + substring filter (activate when count > 400, already true) | low | todo | small | true |
| NZML-022 | Custom 404 page | low | todo | tiny | true |
| NZML-009 | Multi-URL tripwire infra — extend `scripts/tripwire.py` + `data/tripwire_sources.json` to also watch ZATCA / GSTC / MISA/HRSD pages | low | todo | small | true |
| NZML-052 | Royal Decree gazette gallery — Umm Al-Qura JPG scans for 59 unique Labor Law amendment decrees. Playwright scrape on VM, local archive, `/royal-decrees/<guid>/` pages. Neon's language/UX/noindex/disclaimer fixes applied. See ARCHIVE.md. | — | done | — | — |
| NZML-053 | M/41 Saudi Copyright Law citation verification (Fable gate open since NZML-037). Not on boe under straightforward queries; needs multi-source validation via WIPO Lex / Saudi Legal Portal / academic citations. Blocks "verbatim decisions" marketing claim. | medium | todo | small | partial |
| NZML-054 | OCR + English structured summary on decree gallery pages. Neon: unlock removes `noindex` only after ≥250 words of EN summary per page. OCR Haiku 4.5 on JPG pages → EN summary generation. Estimated $5-8. Post-GSC-gate. | low | blocked | medium | true |
| NZML-055 | OCI account → Pay As You Go ($1 budget alert) to exempt Jeddah VM from 7-day idle reclamation while keeping Always Free at $0. Neon rec. | medium | todo (owner) | tiny | false |
| NZML-056 | Click tracking on "View gazette scan" + "boe viewer" links to measure real foreign-business interest in gazette provenance. If >5%/mo → trigger expansion to Tax block (CIT+VAT amendments), NOT Commercial Court (overreach per Neon). | low | blocked | tiny | true |

## NZML-038 — Labor Law pilot

**Status**: AR fully live `/sa/labor/` + `/sa/labor/law/` + 243 article permalinks
with status pills and inline amendment timelines (deploy `fe1877b6`, 2026-12-22).
EN body is a placeholder ("Unofficial machine translation is being prepared").

**Remaining**:
- MT batch (NZML-043c, currently running, ~$6 Haiku projection).
- Merge + redeploy with EN bodies.
- Homepage group tile for Labor (code change staged, awaits MT so the tile links
  to populated pages).
- GSC "Request Indexing" on Labor URLs after EN is live.
- 60–90 day GSC gate; if non-branded non-KSA impressions on `saudi labor law`
  queries materialize, expand to NZML-048 Companies Law next.

## NZML-043 — Path 1 pivot execution

Sub-tasks:

- **NZML-043a** ✅ `src/parse/parse_boe_popups.py` ships boe HTML → JSON (`617f149`).
  Labor Law baseline: 243/245 articles parsed, 124 amendments, 95 decrees, 46
  Hijri decree dates, 38 Hijri effective dates. 2 missing (240/242) are boe's
  renumbering artefacts — not real gaps.
- **NZML-043b** ✅ `render_boe_act_page` + `render_boe_article_page` +
  `render_group_landing_labor` in build.py, status pills + sticky nav + inline
  amendment timeline with Source PDF links back to boe (`e77f2dc`). 486 new HTML
  pages. Deploy `fe1877b6`.
- **NZML-043c** ✅ DONE — Haiku 4.5 MT batch 243 Labor articles ($6.23, 0
  errors, 0 truncation). `scripts/mt_labor.py` + `scripts/merge_labor_en.py`.
  Merged into `data/extracted/boe-labor-law.json`.
- **NZML-043d** ✅ DONE — Homepage group tile for Labor added (hero text
  updated to "Saudi Law Reference" + 4th active tile). All Labor EN pages
  now show real translations. Deploy `a28f1b71`.

## NZML-045 / NZML-046 / NZML-047 — Moat layers

These are the Fable+Neon-triangulated value stack on top of boe:

1. **NZML-045 Decision↔article linkage**. For each GSTC decision body, detect
   citations like `المادة (X) من نظام ضريبة القيمة المضافة` and link decision →
   article. sa-tax-ref already produced ~1700 such links for VAT Law; port the
   approach, run on all 543 verified decisions, surface on each article page
   under "Related committee decisions" and on each decision under "Cited laws".
2. **NZML-046 Cross-agency pointers**. Statutes on boe + implementing regs on
   ZATCA + circulars on HRSD/MISA are fragmented. Build a small manual (or
   LLM-assisted) curation table that cross-links Labor article → HRSD circular;
   VAT article → ZATCA implementing reg article. Start with Labor (biggest
   non-KSA EN demand).
3. **NZML-047 OTD PDF ingestion**. Download the official OTD EN PDF for Labor
   Law from hrsd.gov.sa/misa.gov.sa (Neon web-research confirmed these exist as
   stale snapshots). Parse to article-level EN. Use as canonical EN base. Haiku
   then only translates the amendment deltas (M/44 2024 that isn't in the OTD
   snapshot). Mark `Official OTD / Nizamlex amended translation` badges per
   article. This replaces full Haiku MT in the long run.

Order: NZML-045 first (cheap, uses existing infra), then NZML-046 (manual +
LLM), then NZML-047 (new PDF parser + badge UI).

## NZML-050 — Point-in-time viewer (Phase 4)

Deferred per Fable+Neon triangulation: moat value is lower than cross-refs or
decisions. Enable only when we have a real second amendment event on a published
act (Labor M/44 is already in; the Phase-4 trigger is the next one we observe
on another act). Data to support it already exists in `boe-labor-law.json`
amendment timeline; this is a renderer + Hijri↔Gregorian converter task, not a
data task.

## Blocked / waiting

- NZML-038 EN body + homepage tile — waits NZML-043c MT batch completion.
- NZML-048 Companies Law — waits NZML-038 GSC gate (~6–8 weeks).
- NZML-050 point-in-time viewer — waits a second real amendment event.
- NZML-006 / NZML-034 — owner actions.

## Priority stack (triangulated Fable + Neon, 2026-12-22)

1. Ship Labor EN (close NZML-043c/d + NZML-038 tile).
2. Decision↔article linkage (NZML-045) — cheap, high moat value, uses existing
   543-decision corpus.
3. OTD PDF ingestion for Labor EN canonical base (NZML-047) — replaces Haiku
   long-term, reduces maintenance liability.
4. Cross-agency pointers (NZML-046).
5. Then (and only then) assess whether Companies Law (NZML-048) traction
   warrants adding a second act.

Do NOT do without a triangulation ping: multilingual FR/DE/RU/ES (Fable+Neon
2026-12-22: zero non-KSA EN demand; UI boilerplate on boe side), new vision
pipeline (killed by Path 1 pivot), BibTeX cite variants (dropped), weekly CF
analytics ritual (dropped).
