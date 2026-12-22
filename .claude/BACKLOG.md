# BACKLOG — nizamlex.com

Open work only. Done tasks → `.claude/ARCHIVE.md`.

Current objective (Path 1 pivot, 2026-12-22): sustain the Labor Law pilot through
the ~60-90 day GSC gate; close Fable's open M/41 gate; keep the Jeddah VM alive
so the one-shot gazette-scan archive doesn't have to be redone. Do NOT expand
boe scraping to the other 14 archived acts until Labor pilot shows SEO traction
(Fable + Neon triangulation, 2026-12-22).

## Open

| ID | Task | Priority | Status | Effort | Auto |
|---|---|---|---|---|---|
| NZML-006 | `naliev.com/studies/sa-tax/sa/sa-vat-law-m113/*` → `nizamlex.com/en/sa/vat/law/*` (301). Verified not done: naliev root still 200, article URLs 404 — need actual 301. Owner-owned since it's naliev's DNS/host. | high | todo (owner) | small | false |
| NZML-034 | GSC "URL Inspection → Request Indexing" on ~10-12 priority URLs (home EN+AR, VAT Law landing+art-1, Labor Law landing+art-1+art-77, disputes verified-decisions, 1-2 top decree galleries). Rate-limited ~10/day in the GSC UI. | high | todo (owner) | tiny | false |
| NZML-053 | M/41 Saudi Copyright Law citation verification (Fable gate open since NZML-037 "verbatim decisions" claim). Not on boe under straightforward queries. Needs multi-source: WIPO Lex, Saudi Legal Portal, academic/BIICL citations, Umm Al-Qura archive. Deliverable: `docs/decision-policy-m41.md` citation footnote with primary source URL + extracted Art 4 text. | medium | todo | small | partial |
| NZML-055 | OCI account → Pay As You Go ($1 budget alert) to exempt the Jeddah VM from 7-day idle reclamation while keeping Always Free at $0. Neon rec. 2 min in OCI UI. | medium | todo (owner) | tiny | false |
| NZML-046 | Cross-agency unification: Labor article ↔ HRSD circulars; VAT article ↔ ZATCA implementing-reg article; CIT article ↔ ZATCA circulars. Qanoniah's selling point. Start with Labor (biggest non-KSA EN demand). Manual + LLM-assisted curation table, surfaced on article pages. | medium | todo | large | partial |
| NZML-047 | OTD PDF ingestion. Fetch official EN translations from HRSD / MISA / SDAIA / ZATCA / Eisar mirrors (Neon web-research confirmed they exist). Parse per-article. Use as canonical EN base; Haiku translates only the delta for new amendments. Mark `Official OTD / Nizamlex amended translation` badges. Reduces NZML-052-style maintenance liability. | medium | todo | medium | true |
| NZML-049 | Delegation links parser: scan article bodies for `تحدد اللائحة ...` / `يحدد النظام ...` style cross-references and link them to the implementing-reg article they point to. Cheap compliance-practitioner value. | low | todo | medium | true |
| NZML-048 | Companies Law M/132 — second boe act after Labor's GSC gate (6-8 wk). Full NZML-043 pipeline (parse_boe_popups + render_boe_act_page). Gate: Labor shows non-branded non-KSA EN impressions; if not, pivot per Fable's "decisions > laws" moat ranking. | medium | blocked | medium | true |
| NZML-050 | Point-in-time text viewer / diff. NZML-050 shipped the timeline; owner asked for "big B" which became NZML-052 (gazette scans). This slot is now the deeper step: OCR the gazette scans + render per-article pre-amendment text with diff viewer. Separately tracked as NZML-054. | — | superseded | — | — |
| NZML-054 | OCR + English structured summary on decree gallery pages. Neon: remove `noindex` only after ≥250 words of EN summary per page. Pipeline: Haiku 4.5 vision on JPG scans → structured summary (decree, dates, articles amended, amendment class) → pre-amendment article-text reconstruction where possible. Estimated $5-8. Blocks SEO traction on decree URLs. | medium | blocked (GSC gate) | medium | true |
| NZML-056 | Click tracking on "View gazette scan" and "boe viewer" links. If >5%/mo on Labor → trigger Tax-block expansion (CIT + VAT amendments, both small). Do NOT auto-trigger Commercial Court (210 amendments) — overreach per Neon. | low | blocked (GSC gate) | tiny | true |
| NZML-009 | Multi-URL tripwire — extend `scripts/tripwire.py` + `data/tripwire_sources.json` to watch boe/ZATCA/GSTC/MISA/HRSD main entry pages for amendment events. Cheap daily cron on karab. Alerts via TG. | low | todo | small | true |
| NZML-020 | Decisions landing: client-side year + substring filter. Count is already >400 (543 verified + 154 legacy), threshold passed. Pagefind or a small inline JS. | low | todo | small | true |
| NZML-022 | Custom 404 page. | low | todo | tiny | true |

## Still-active workstreams

**NZML-038 Labor Law pilot** — AR + EN both live on `/sa/labor/`. 243 articles with
status pills, amendment timelines, point-in-time history, Hijri↔Gregorian
conversion, and gazette-scan galleries for each Royal Decree. Awaits owner's
NZML-034 Request-Indexing pass and the 60-90 day GSC gate for traction signal.

**M/41 gate (NZML-053)** — only reputational-risk open item from today's reviews.
Fable called it out explicitly on gazette-gallery rollout. Independent of GSC
traction.

## Priority stack (triangulated Fable + Neon, 2026-12-22)

1. Owner pass through NZML-006, NZML-034, NZML-055 (all ≤5 min each).
2. NZML-053 M/41 verification (independent, blocks "verbatim" marketing).
3. Wait for Labor GSC gate (6-8 weeks).
4. If traction → NZML-047 OTD PDF ingestion for Labor (lowers maintenance
   liability vs full-corpus Haiku MT), then NZML-048 Companies Law.
5. If no traction → NZML-046 cross-agency pointers (deepens existing audience
   instead of growing it), or pivot per next triangulation.
6. NZML-054 OCR/EN summary + NZML-056 click tracking ride together with step
   4 (needed to unlock decree pages from `noindex`).

## Do NOT do without a new signal

(All dropped/killed in earlier triangulations; listed here so they don't creep
back in.)

- Multilingual FR/DE/RU/ES acts (zero non-KSA EN demand; UI boilerplate on boe).
- Fresh vision OCR pipeline for text-layer acts (Phase 1 pivot killed this; sa-
  tax-ref's AR is clean and boe scans are archival only).
- BibTeX / APA cite variants (dropped; plain-text cite with copy button is enough).
- Weekly CF Analytics ritual (dropped on zero traffic).
- Expand boe scraping to other 14 archived acts (Commercial Court 210 etc.) —
  overreach per Neon until Labor pilot's GSC gate confirms demand.
- vat.qa strategic re-review — parked in the global OWNER-QUEUE; nizamlex pivot
  must settle first (Fable + Neon 2026-12-22).
