# BACKLOG — nizamlex.com

Open work only. Done tasks → `.claude/ARCHIVE.md`.

Current objective (Path 1 pivot, 2026-12-22): sustain the Labor Law pilot through
the ~60-90 day GSC gate; close Fable's open M/41 gate; keep the Jeddah VM alive
so the one-shot gazette-scan archive doesn't have to be redone. Do NOT expand
boe scraping to the other 14 archived acts until Labor pilot shows SEO traction
(Fable + Neon triangulation, 2026-12-22).

## Current sequence (2026-12-23, owner-approved) — c + a done, b partial

1. **(c) NZML-053** — citation gate CLOSED. M/169 Art 4 ¶2 verified.
2. **(a) NZML-063** — three real Laws LIVE (M/34, M/50, M/93).
3. **(b) NZML-059** — partial: b.1 (crawler audit — robots.txt already
   OK), b.2 (`/updates/` corrections feed), b.3 (JSON-LD jurisdiction +
   LegalForce + sdPublisher) DONE. Remaining: b.3 rest (isBasedOn, @id,
   Hijri identifier, DigitalDocument for decisions), b.4 sibling
   `.json`/`.md` twins + llms.txt rewrite, b.5 IndexNow + CF 20k
   file-ceiling check in release.py.

Design and review outcome in `docs/plan-2026-12-23-sequence-cab.md`.
Reviews under `~/reports/nizamlex-plan-cab-2026-12-23/`.

## Pending strategic pivot (2026-12-23 evening — in review)

Owner has committed to pivoting from "current consolidated text + amendment
list" (gov.uk pattern) to **Consultant+-style point-in-time law viewer**
(full redaction reconstruction from Umm Al-Qura). 3–6 month commitment.
Fable + Neon architectural review in progress: prompt + outputs under
`~/reports/nizamlex-pit-pivot-review-2026-12-23/`.

**Pipeline sequencing directive (owner, 2026-12-23):** when execution
starts, process **one act at a time to completion**, not shallow-pass
across the corpus. Each act must be fully reconstructed, validated,
audited and shipped before the next starts. Order (tax corpus first):

1. VAT (M/113 + IR)
2. Excise (M/86 + IR)
3. CIT / Income Tax Law (M/1 + IR)
4. RETT (M/84 + IR)
5. Zakat (Decree M/40 + IR)
6. E-invoicing / TP Bylaws / GSTC Rules
7. Then non-tax Laws (Labor, PDPL, Arbitration, Bankruptcy, Commercial
   Courts, etc.) in a later phase.

This order matches project monetisation focus (tax reference, AI-cite).
Non-tax laws may re-sequence after a review of their demand signal.

## Open

| ID | Task | Priority | Status | Effort | Auto |
|---|---|---|---|---|---|
| NZML-062 | 11 empty-AR articles (10 in sa-excise-ir at nums 1-4, 8, 16-18, 49, 60; VAT IR art 32). EN populated from EN-only ZATCA amendments PDF; AR counterpart was not sourced. Either hand-reconstruct AR from ZATCA's AR source, or add a visible "AR counterpart pending" badge. Not mislabel — passive incompleteness. Surfaced by `scripts/audit_corpus_mislabel.py` on 2026-12-23. | low | todo | small | true |
| NZML-063b | Follow-on to NZML-063: fresh re-scrape of Arbitration IR and Bankruptcy IR via Jeddah VM (NOT from quarantined JSONs), gate-validated, published under `/sa/{slug}/ir/` with bidirectional link to parent Law. Sequenced after all three real Laws stabilise on prod. | medium | blocked (NZML-063) | small | partial |
| NZML-064 | Historical / largely-repealed status model: `legislationLegalForce: NotInForce`, `noindex`, visible banner, separate `/sa/historical-codes/` section. Needed before 1931 Commercial Code can leave quarantine. Idea; not committed. | low | idea | medium | false |
| NZML-006 | `naliev.com/studies/sa-tax/sa/sa-vat-law-m113/*` → `nizamlex.com/en/sa/vat/law/*` (301). Verified not done: naliev root still 200, article URLs 404 — need actual 301. Owner-owned since it's naliev's DNS/host. | high | todo (owner) | small | false |
| NZML-034 | GSC "URL Inspection → Request Indexing" on ~10-12 priority URLs (home EN+AR, VAT Law landing+art-1, Labor Law landing+art-1+art-77, disputes verified-decisions, 1-2 top decree galleries). Rate-limited ~10/day in the GSC UI. | high | todo (owner) | tiny | false |
| NZML-055 | OCI account → Pay As You Go ($1 budget alert) to exempt the Jeddah VM from 7-day idle reclamation while keeping Always Free at $0. Neon rec. 2 min in OCI UI. | medium | todo (owner) | tiny | false |
| NZML-046 | Cross-agency unification: Labor article ↔ HRSD circulars; VAT article ↔ ZATCA implementing-reg article; CIT article ↔ ZATCA circulars. Qanoniah's selling point. Start with Labor (biggest non-KSA EN demand). Manual + LLM-assisted curation table, surfaced on article pages. | medium | todo | large | partial |
| NZML-047 | OTD PDF ingestion for the only structurally-clean boe act awaiting EN: **PDPL M/19** (SDAIA V2 April-2023 PDF with M/148 amendments, 43 articles, confirmed matching our AR). Bankruptcy pulled from this task after 2026-12-23 second mislabel discovery (goes to NZML-063 re-scrape instead). Labor already EN-complete. OTD count check served as oracle that caught Bankruptcy mislabel. | medium | todo | small | true |
| NZML-049 | Delegation links parser: scan article bodies for `تحدد اللائحة ...` / `يحدد النظام ...` style cross-references and link them to the implementing-reg article they point to. Cheap compliance-practitioner value. | low | todo | medium | true |
| NZML-048 | Companies Law M/132 — second boe act after Labor's GSC gate (6-8 wk). Full NZML-043 pipeline. Gate: Labor shows non-branded non-KSA EN impressions; if not, pivot per Fable's "decisions > laws" moat ranking. Must be registered in `data/acts_registry.yaml` under `planned` and promoted to `in_force` only after ingest-sanity gate passes. | medium | blocked (GSC gate) | medium | true |
| NZML-065 | **Sequence step (b) remainder** — finish static agent-citation layer. Needed: (b.3 rest) `isBasedOn` → pinned BOE viewer URL from `data/acts_registry.yaml`, `@id` canonical URL field, `legislationIdentifier` with Hijri year (`"SA:RD:M/51-1426H:Art-77"`), switch decision pages from `@type: Legislation` to `@type: DigitalDocument`, `datePublished` vs `dateModified` semantics; (b.4) sibling `.json`/`.md` twins for every article/decision page with `<link rel="alternate">` and `_headers` content-type, `/llms.txt` rewrite (per-act MD index, canonical citation template, coverage table, SHA-256 recipe); (b.5) IndexNow wired into `release.py` for Bing/ChatGPT/Perplexity discovery, CF Pages 20 000-file deploy ceiling check in `release.py` (warn 15k, fail 18.5k). AI-cite KPI measurement protocol also sits here. | high | todo | large | partial |
| NZML-050 | Point-in-time text viewer / diff. NZML-050 shipped the timeline; owner asked for "big B" which became NZML-052 (gazette scans). This slot is now the deeper step: OCR the gazette scans + render per-article pre-amendment text with diff viewer. Separately tracked as NZML-054. | — | superseded | — | — |
| NZML-068 | Versioning audit + Wave 0 prerequisites. **Done this session (2026-12-23)**: W0.1 unified `_article_history_html` schema (source_kind: boe_popup/zatca_diff/manual_registry + kind: amendment/repeal, defaults preserve pre-W0 render), Phase 1 VAT + Phase 2A renderers wired. W0.2 Income Tax M/1 81/81 articles (was 80 — Art 61 regex miss on `و` with stray space) + act-header mislabel fixed (parser used to default to LABOR_LAW_META). W0.3 repeal-popup classifier (`يلغى/ينسخ/يستعاض عن/ألغيت/ملغاة`) — Labor Law now shows 9 repeals + 115 amendments. W0.4 article-sequence completeness gate in ingest_sanity (fail on `skipped_unknown_number > max_skipped_unknown`, warn on 1..N gaps). 41 tests pass; gate clear; build 4523 pages. Waves 1-5 remain. | high | in_progress | medium | partial |
| NZML-069 | Parser: bis-article (`مكرر`) + naked-ordinal support. Labor Law has 2 bis articles (79bis, 229bis added by M/44 of 1446 AH) and Commercial Court M/93 has 2 naked ordinals (19, 26) — h3 label lacks the "المادة" prefix. Both acts carry `max_skipped_unknown: 2` in registry as temporary tolerance; this task flips the fix on and lets us drop that override. | medium | todo | small | true |
| NZML-070 | Parser: `_DECREE_RE` NBSP / colon variants. Per Neon round-2 2026-12-23, 6+ amendment records across the corpus come out with `decree: None` because the regex requires ASCII spaces between `المرسوم الملكي رقم` and the decree number. Add NBSP (U+00A0) + colon tolerance; verify by re-running on Labor + Income Tax and asserting no amendment has `decree: None` where popup text contains "المرسوم". | medium | todo | small | true |
| NZML-071 | Phase 2A stale act-level metadata audit. **Audit done 2026-12-23** (`scripts/audit_phase2a_metadata.py`, `docs/phase2a-metadata-audit-2026-12-23.md`): **12 / 22** Phase 2A files STALE. Worst — `sa-cit-law` (act 2004-07-30 on 2018 GSTC PDF body, missing M/52+M/153 of 1441H per Neon round-3); `sa-rett-law` (act 2020-10-04 but max per-art 2024-09-22 = M/84); `sa-zakat-ir` (act 2019-03-15 but max per-art 2025-04-09 = MR 1248 Art 73 — body is MR 1007 content). Only 3 FRESH: `gcc-vat-agreement`, `sa-einvoicing-reg`, `sa-einvoicing-res`. Also 4 files use `gstc.gov.sa` as `official_source` (secondary source — need ZATCA-direct). Owner per act: re-stamp or re-ingest from ZATCA current consolidated edition. | high | in_progress | medium | partial |
| NZML-072 | **Wave 1 strategy — Neon confirmed by body-diff (2026-12-23)**. `scripts/wave1_cit_body_diff.py` + `docs/wave1-cit-body-diff-2026-12-23.md`: all **14/14** Neon-flagged articles have similarity < 0.90 vs ZATCA (median 0.612 vs overall median 0.979). Of 69 shared articles: 32 byte-equivalent, 22 minor, 4 substantive, **11 rewritten / different act-era** — and 14 of the "non-byte-equivalent" cluster are exactly Neon's list. Example (Art 56): BOE uses "المصلحة" (pre-2017 Department), ZATCA uses "الهيئة" (post-2017 Authority) + added penalty paragraph. **Wave 1 inverts**: ZATCA `sa-cit-law` stays canonical; graft BOE popups + `NotInForce` stubs for Arts 44-55 onto ZATCA body. Do NOT retire Phase 2A. GSTC cross-refs preserved. | high | ready (inverted plan, owner-approve) | small | false |
| NZML-073 | **Hidden GSTC-citation corruption** — **Audit done 2026-12-23** (`scripts/audit_gstc_crossrefs.py`, `docs/gstc-crossref-audit-2026-12-23.md`). 1 487 cross-refs scanned; **381 OUT_OF_RANGE** (paragraph exceeds article's parsed paragraph count) + **224 CROSS_ACT** (decision ID prefix doesn't match act group). Worst: `sa-gstc-committee-rules` 86.0% contaminated (197/229); `sa-zakat-ir` 56.7% (166/293 — matches Neon's "293 Zakat decisions"); `sa-rett-ir` 112.5% (45 flags on 40 refs, refs hit both kinds); `sa-excise-ir` 57.4%; `sa-cit-ir` 41.1%; `sa-cit-law` 17.5% (29/166 — matches Neon's CIT specific findings). Relatively clean: `sa-vat-ir` 5.2%. Blocks confident re-use of GSTC cross-refs across most of the Phase 2A corpus. Next: triage per act (OUT_OF_RANGE: parser issue vs real mis-cite; CROSS_ACT: scraper bug vs legitimate cross-act cite). | high | in_progress | medium | partial |
| NZML-054 | OCR + English structured summary on decree gallery pages. Neon: remove `noindex` only after ≥250 words of EN summary per page. Pipeline: Haiku 4.5 vision on JPG scans → structured summary (decree, dates, articles amended, amendment class) → pre-amendment article-text reconstruction where possible. Estimated $5-8. Blocks SEO traction on decree URLs. | medium | blocked (GSC gate) | medium | true |
| NZML-056 | Click tracking on "View gazette scan" and "boe viewer" links. If >5%/mo on Labor → trigger Tax-block expansion (CIT + VAT amendments, both small). Do NOT auto-trigger Commercial Court (210 amendments) — overreach per Neon. | low | blocked (GSC gate) | tiny | true |
| NZML-009 | Multi-URL tripwire — extend `scripts/tripwire.py` + `data/tripwire_sources.json` to watch boe/ZATCA/GSTC/MISA/HRSD main entry pages for amendment events. Cheap daily cron on karab. Alerts via TG. | low | todo | small | true |
| NZML-020 | Decisions landing: client-side year + substring filter. Count is already >400 (543 verified + 154 legacy), threshold passed. Pagefind or a small inline JS. | low | todo | small | true |
| NZML-022 | Custom 404 page. | low | todo | tiny | true |

## Ideas (owner 2026-12-22 — need Fable+Neon triangulation before execution)

Raw ideas owner wants to work through with Fable + Neon in a separate session
before committing engineering time. Do NOT silently start building these —
each needs its own triangulation ping first (same pattern as the Path 1
pivot). Priority stays `idea` until that validation lands.

### NZML-057 — Article TOC summaries ("о чём эта статья")

**Triangulation verdict (Fable + Neon, 2026-12-22):** BUILD — second pick
after NZML-059. Pilot on Labor + VAT only (≤50 chars, hash-coupled to
body so stale summaries are visible). Status: Ideas; moves to Open after
step (b) NZML-059 ships, if budget remains.


Owner wording (2026-12-22): «к статьям законов в оглавлении добавить краткие
приписки о чём они, если это вообще возможно; понятно что законодатель это
не предусмотрел и это наша самодеятельность, но может быть это упростит
навигацию».

What: beside every article number in a law's sticky-nav / contents tree,
render a short (≤100-char) one-liner summary of what the article is about.
Not statute-authored — our own editorial layer.

Open questions for Fable+Neon:
- Does this materially help foreign counsel navigate a 243-article Labor
  Law, or is it clutter that fights the sticky-nav density?
- How to generate: Haiku 4.5 one-shot per article? Fable only for the ~5
  priority acts? Owner-written for a flagship few?
- Do we visibly mark these as editorial / non-authoritative, or let
  readers treat them as the article title?
- Cost + maintenance: when an article is amended, does the summary
  auto-regenerate? Does stale summary = bigger reputational risk than no
  summary?
- i18n: AR summaries side-by-side with the article title, or EN-only in
  EN nav?

### NZML-058 — Legal entity syntax highlighting ("code-editor-style colour layer") — KILLED

**Triangulation verdict (Fable + Neon, 2026-12-22):** KILL — both reviewers
independently rejected. Risks: looks like "IDE cosplay" next to Lexis,
Bidi contrast issues on dark theme, NER pipeline cost on 5000+ bilingual
articles, no evidence professionals want this. Do NOT revive without a
new signal (e.g. user demand data from GSC/RUM after b-059 ships).


Owner wording: «в тексте предусмотреть какой-то дополнительный слой для
визуального упрощения, например, цветовая (не навязчивая, слабым подсветом)
дифференциация каких либо сущностей, например субъектов/объектов нормы,
каких то действий или условий и т.д., аналогично тому как подсвечиваются спец
слова в коде программном, надо ресёрч провести того что можно было бы из
подсветки редакторов кода использовать или того как юридические тексты можно
было бы подсвечивать, обогащать и делать удобными для чтения, это применимо
к англ и араб текстам сразу, но чтобы это можно было включить и отключить
при просмотре».

What: an opt-in visual layer that colour-codes legal entities in the article
body — subjects (employer / taxpayer / authority), objects (contract / tax
period / sum), conditions ("if … then …"), temporal markers, penalty
amounts, cross-references. Subtle, not neon.

Open questions:
- Prior art: law-journal typography, Westlaw/Lexis highlighters, Casemine
  colour conventions, academic legal-text annotation research. What do
  professionals actually find usable vs decorative?
- NER pipeline: classical NER / spaCy Arabic / LLM structured extraction /
  manually-written regex. Cost of running on 5000+ articles twice
  (AR + EN).
- Toggle UI: per-article? Per-session (localStorage)? URL query param?
- Bidi issues in Arabic highlights — are span colours stable across RTL?
- Does it actually help a foreign-counsel skim, or does it look
  childish next to a Lexis document?
- Regression risk: contrast on the dark theme we already run.

### NZML-059 — Agent-ergonomic service layer ("make nizamlex good for AI agents") — ADOPTED AS SEQUENCE STEP (b)

**Triangulation verdict (Fable + Neon, 2026-12-22 + 2026-12-23):** TOP PICK,
static-only slice (JSON-LD complete + HTML provenance block + sibling
`.json`/`.md` twins + `/llms.txt` update; NO MCP, NO `?format=json`).
Full design and open questions in `docs/plan-2026-12-23-sequence-cab.md`
§ (b-059) Review outcome. Originally captured as idea below for context;
authoritative scope now lives in the plan doc.


Owner wording: «если это ещё не предусмотрено, подумать как сервис сделать
удобным для агентов, чтобы они не запутались в версиях, в нормах и т.д.,
чтобы понимали куда и как».

What: explicit affordances for LLM/agent consumers on top of what's already
there (schema.org/Legislation, per-article permalinks, AR-first disclosures):
- Machine-readable `/.well-known/nizamlex.json` with site capabilities,
  current corpus version, canonical URL patterns.
- `?format=json` on every article/decision URL returning the structured
  record (body_ar, body_en, amendments[], related_decisions[]).
- An MCP server exposing search / browse / cross-ref / point-in-time
  queries.
- Agent-focused docs on `/agents/` explaining how to disambiguate
  versions, how `snapshot_date` works, what "unofficial MT" means.

Open questions:
- Who's the actual consumer — code-pipe agents building RAG, or end-user
  AI assistants like Claude/ChatGPT responding to a KSA-law question?
  Design priorities differ.
- MCP vs REST vs just-well-marked-HTML: pick one and do it well, don't
  half-ship all three.
- Rate-limiting, attribution requirements, citation guidance if an agent
  reproduces our MT.
- Does MCP exposure improve our AI-cite rate (the actual KPI from
  NZML-021 llms.txt)? Measurable or theatre?

### NZML-060 — Legal calculators / outcome tools — DEFERRED / NEAR-KILLED

**Triangulation verdict (Fable + Neon, 2026-12-22):** DEFER (Fable) /
KILL (Neon). Both flagged: no clear "which calculator exactly" hypothesis;
risk of edging into regulated advice (KSA Law of Legal Profession) without
a licensed partner. Do NOT start without (a) an owner-written concrete
calculator spec, (b) a fresh triangulation on advice-vs-reference
boundary for that specific calculator.


Owner wording: «возможно нужно сделать какие то калькуляторы или
определяторы последствий при условии ввода исходных состояний, но тоже
лучше сначала проанализировать востребованность подобного и сложность в
реализации и поддержке».

What: given input state (employment duration, salary, termination reason;
or taxable supply value; or arbitration award size), compute statutory
outcomes (end-of-service gratuity, VAT amount, enforcement fees, appeal
deadlines).

Open questions:
- Legal exposure: calculator output *feels* authoritative, invites
  reliance, trips the KSA Law of Legal Profession. Even with disclaimers
  it is different from publishing statutory text.
- Audience validation: do foreign HR / tax / compliance teams actually
  want calculators from an independent reference, or do they already use
  Big-4 / in-house tools they trust more?
- Build cost: each calculator is ~weeks of work (rules, edge cases,
  tests, bilingual UI). Maintenance when the statute changes.
- Priority list: end-of-service gratuity (most-searched), VAT on supply
  (narrow but high-intent), notice periods, excise rates — in what order?
- Alternative shape: NOT calculators but interactive "what-article-
  applies-to-you" decision trees that pass readers to the real statute
  text we already host. Lower legal risk.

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
