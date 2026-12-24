# Point-in-Time Pivot — Master Plan v2

_Authored 2026-12-23 evening, after Fable round-5 critique of v1
(`~/reports/nizamlex-pit-pivot-review-round5-2026-12-23/REVIEW.md`).
v1 (`pit-pivot-master-plan-2026-12-23.md`) stays as historical anchor.
This v2 is the authoritative plan going into BACKLOG._

## Short path (owner decision 2026-12-24) — overrides the sections below for VAT

**Why:** NZML-083 found that only 2 of the 53 VAT Law articles were ever
amended: Art 49 (M/52) and Art 2 (A/638). The BOE page saved in
`data/raw/boe/vat-law/ar.html` holds the old and new text of both. The scan/OCR
pipeline was designed for acts with many amendments and is not needed here.

### Pathfinder 1a — VAT Law: 55 versions

| Articles | Versions | Text source |
|---|---|---|
| 51 unamended | 1 each, from 2018-01-01 | BOE, compared with ZATCA |
| Art 2 | until 2020-06-30; from 2020-07-01 | BOE old + new text |
| Art 49 | before and after M/52 | BOE old + new text |

1. Script parses the BOE page and compares all 53 current texts with ZATCA.
   Differences beyond spelling go to the owner (NZML-086).
2. Build events and versions from it (NZML-084a).
3. Owner reviews Arts 2 and 49 in the NZML-081 tool. The 51 unamended articles
   are approved as one batch on the comparison report (NZML-088). Batch approval
   is not supported by the tool yet.
4. Viewer, binding pilot, checkpoint: unchanged (NZML-090, 087p, 089, 092).

- **Gazette:** checked by hand, 3 issues. Only the M/52 effective date depends on
  it (2020-01-10 is provisional). Until checked, the page must label that date
  as provisional. It does not block the build.
- **Dropped for 1a:** NZML-085 (OCR extraction), G3 dual-engine OCR, the Jeddah
  VM scan campaign. **Kept:** G2, G4, G5, owner sign-off, recipe freeze (085b).
- **Rate history:** the old Art 2 states no 5% rate; it refers to the GCC
  agreement. Show the rate history together with that agreement, never as a
  quote from the old Art 2.

### Pathfinder 1b — VAT Implementing Regulations: no gazette OCR either

ZATCA's consolidated PDF carries an official before/after annex, and `sa-tax-ref`
has already extracted it. Measured 2026-12-24:

| Item | Result |
|---|---|
| Articles in current text | 82; 48 have annex pairs, 34 have none |
| Before/after pairs | 181 |
| Pairs reversed by the existing script | 156; 25 not placed |
| Articles with every pair reversed | 34 of 48 |
| Pairs with a confirmed resolution | 35; page footnotes give one candidate for 75, several for 86, none for 20 |
| Full earlier text usable as a control | October 2021 edition, 79 articles |

Reversal uses fuzzy matching, so "reversed" does not mean verified. The remaining
work is **dating the pairs** and placing the 25, not finding text. Steps:

1. Put the current text on the site (NZML-097). Done locally 2026-12-24 from the PDF
   text layer; deploy pending. The page transcription in `sa-tax-ref` proved unreliable,
   so the annex pairs must be checked against the PDF text layer before use.
2. Date pairs using page footnotes, their position relative to the October 2021
   text, and the ZATCA guide to the 2024 amendments (NZML-098).
3. Rebuild the October 2021 text by reversal and compare it with the real one.
   This measures the error rate before anything is signed.
4. Undated pairs are shown as "date not established", not guessed.

Most effective dates of the 12 editions are the resolution date used as a
stand-in; they must be labelled that way. Order after the checkpoint is unchanged.

## Relationship to v1

v1's architectural spine survived Fable+Neon round-4+5 unchanged:
materialized redactions + opaque `provision_id` + bi-temporal + 6 gates +
`act_successions` + materialized human-signed snapshots. **v2 keeps all of
that.** v2 adds what v1 missed or dropped:

- Global instrument registry (not per-act) because instruments like M/113
  amended cross-act (VAT M/113 amended CIT Art 67 — verified in every
  GSTC decision's legal-basis recital).
- Expanded `kind` enum: pathfinder's own 5%→15% hike used **Royal Order
  A/638 + CoM decision**, not a Royal Decree.
- Decision-binding schema with period-range + null period + IR targets
  and `pending_1b` status, after corpus inspection showed none of these
  cases is edge-case.
- `body_en` policy (Option C): full EN on latest + rate-change points;
  AR + `en_delta_summary` on historical. Codified now, not deferred.
- AI-cite static layer (same-origin HTML changelog + `.json`/`.md` twins,
  **not** client-side JS-only from R2).
- G6 review tool as foundation infrastructure, scheduled in Phase 1.
- Explicit no-go branch on the checkpoint gate.
- PDPL SDAIA sync (NZML-047) moved to Phase 1 (was deferred in v0.1).
- CF Pages file-count projection as Phase 0 acceptance criterion.
- Four strategic warnings Neon surfaced in round-4 and v1 silently
  dropped — explicitly answered in v2.

## Scope decision (unchanged from v1)

**Full tax compliance timeline**, not Royal-Decree-statute-only. Covers
per-article redactions sourced from Royal Decrees + Royal Orders + CoM
decisions + Implementing Regulations + ZATCA Board Resolutions +
Governor Decisions + transitional/fiscal-year applicability clauses.
Umm Al-Qura is primary gazette; ZATCA consolidated editions are the
canonical oracle for IRs (not reconstructed gazette δ).

**Non-scope v1 kept**: non-tax acts (Labor, PDPL, Arbitration, Bankruptcy,
Commercial Courts) do not ship as PIT in v1/v2. They stay on
"As-enacted + amendments" with the corrected label. PDPL **no longer**
functions as pathfinder #2; PDPL AR/EN contradiction fixed via dedicated
Phase 1 task (NZML-047 SDAIA sync) without running G1-G6.

## Pathfinder decision

- **Pathfinder #1 (ships live PIT): VAT Law M/113 only** — 53 articles,
  3 instruments (M/113 1438H, M/52 1441H, A/638 1441H Royal Order for
  5%→15%; M/26 removed 2026-12-24, no evidence). Clean ZATCA consolidation oracle. Direct link
  to the 543 verified GSTC VAT decisions corpus (the main moat).
- **Pathfinder #2 dropped.** PDPL AR/EN contradiction fixed via NZML-047
  (SDAIA V2 PDF resync), not via G1-G6 pipeline. Rationale: Fable round-5
  showed Pathfinder #2 as full-G6 on PDPL produces no live PIT while
  consuming the scarcest resource (owner review hours). NZML-047 is
  `small` effort and fixes the actual live contradiction.

## Execution order (unchanged intent, split sharpened)

One act fully to completion before the next begins. No shallow passes.
Tax corpus order:

1. **VAT Pathfinder 1a** — M/113 Law only (this plan's scope).
2. **Checkpoint gate** — Phase 3, explicit go/no-go per thresholds below.
3. VAT 1b — IR + Board Resolutions + Circulars (via ZATCA edition
   milestones, NOT gazette δ reconstruction).
4. Excise M/86 Law + IR + Board Resolutions.
5. CIT / Income Tax Law M/1 + IR + M/70 Chapter 10 repeal + M/131
   silent-omission catch.
6. RETT A/84 → M/84 act-succession model.
7. Zakat M/40 + MR 2216 → MR 1007 succession; **pre-2019 gap-banner**
   (reconstructing 1370H/1951 scans ruled unrealistic).
8. E-invoicing / TP Bylaws / GSTC Rules + Committee Rules.

Non-tax acts deferred to v3 pending tax demand signal.

## Pre-authorization gates (new, must land in Phase 0)

Before Pathfinder 1a execution begins:

1. **NZML-078 owner-queue, extended**: OCI Jeddah VM → PAYG + $1 alert
   (NZML-055); GSC request-indexing on all nizamlex URLs (NZML-034,
   10 min owner); naliev.com 301 redirects (NZML-006); **cf-write
   token scope expansion to include R2:Bucket:Write** (NZML-090 depends
   on R2; current token has no R2 permission).
2. **NZML-075 state hygiene**: commit `data/last_release_file_count.json`;
   sync `.claude/MEMORY.md` + `.claude/BACKLOG.md` to HEAD d1def91;
   smoke 6 label-corrected pages on prod.
3. **NZML-047 PDPL SDAIA sync** (`small` effort): resync AR body from
   SDAIA V2 PDF to match the post-M/148 EN already on prod. Eliminates
   live AR/EN contradiction. Non-skippable; cannot wait for PIT queue.

GSC indexing clock starts at NZML-034 execution; checkpoint GSC signal
latency note below depends on this.

## Architecture (unchanged from v1)

Materialized LLM-propose + human-sign redactions; no automated text
patching. End-to-end flow retained verbatim from v1 §Architecture:

1. Instrument Register (triangulated).
2. Gazette acquisition (SHA-256, immutable).
3. LLM-assisted extraction + proposal (Haiku 4.5 vision; Sonnet/Opus
   escalation on pre-2015 scans).
4. Deterministic diff + HITL gate (owner signs every diff; SHA-256 lock).
5. Backward anchor check against regulator consolidation (NFC +
   Arabic-punctuation normalisation).
6. Delivery: one canonical HTML per article (latest, SEO-indexed) +
   per-act PIT JSON bundle on CF R2 OR same-origin `/data/pit/` +
   static HTML changelog on each article + `<link rel="alternate">`
   twins to `.json`/`.md` on the **same origin** (same-origin for twins
   is non-negotiable — see AI-cite layer below).

## Data model v2

Entities, in `data/pit/` as JSON-on-disk (SQLite overhead not justified
at 23-act scale; JSON greps + diffs in git well).

### `instruments` (GLOBAL, not per-act)

```yaml
instrument_id: RD-M113-1438   # or RO-A638-1441 or BR-24-02-12-1445
kind: royal_decree | royal_order | com_resolution | ministerial_resolution
      | board_resolution | governor_decision | circular
decree_number: "M/113" | "A/638" | "6-02-21"
hijri_date: "1438/11/02"
gregorian_date: "2017-07-25"
gazette:
  uqn_issue_no: 4681
  pub_date_hijri: "1438/11/05"
  pub_date_gregorian: "2017-07-28"
effective_from_hijri: "1439/04/14"
effective_from_gregorian: "2018-01-01"
effective_to:               # usually null; set for sunsetted instruments
  hijri: null
  gregorian: null
is_retroactive: false
applicability_note: ""      # free text; populated for retroactive/fiscal-year
source_pdf_sha256: "..."
source_url: "https://uqn.gov.sa/..."
effects:                    # GLOBAL CROSS-ACT LIST
  - act_id: sa-vat-law
    kind: enacts            # enacts | amends | repeals | supersedes
  - act_id: sa-cit-law
    kind: amends
    provision_ids: [sa-cit-m1:prov-067]   # specific if known
is_landmark_en: false       # true = full EN on redactions this instrument produces
landmark_reason: ""         # e.g. "VAT 5%→15% rate change; cross-border practitioner lookup"
```

**Why global**: VAT M/113 is both the VAT Law enactment and a CIT Art 67
amendment (verified in every GSTC decision's legal-basis recital). A
per-act register silently drops the CIT effect, surfacing as mysterious
G2 convergence failure in month 3. Per-act views are derived from the
global list via `effects[].act_id` filter.

### `provisions` (permanent opaque IDs)

```yaml
provision_id: sa-vat-law:prov-002
act_id: sa-vat-law
display_number: "2"         # may change over time ("79 مكرر", etc.)
display_number_history: []
```

### `amendment_events` (immutable ledger)

```yaml
event_id: ev-00042
instrument_id: RD-M113-1438
provision_id: sa-vat-law:prov-002
operation: replace | insert | delete | renumber
amended_scope: whole | para:a | def:worker
quoted_amendment_text_ar: "..."   # verbatim Umm Al-Qura quote
```

### `redactions` (materialized snapshots)

```yaml
redaction_id: sa-vat-law:prov-002@1441-11-05
provision_id: sa-vat-law:prov-002
effective_from_hijri: "1441/11/05"
effective_from_gregorian: "2020-07-01"
effective_to_hijri: null
effective_to_gregorian: null
body_ar: "..."
body_en: "..."              # see body_en policy below
en_delta_summary: "..."     # 1-2 paragraphs when body_en is null
source_amendment_event_ids: [ev-00042]
coverage_status: verified | gap_unreconstructed | not_yet_enacted | repealed
has_transitional_rules: true
transitional_note: "Applies to supplies invoiced on or after 2020-07-01; long-term contracts under Art 4 of A/638 retain 5% through 2021-06-30."
sha256_signed: "..."
signed_at: "2027-01-15T10:30:00Z"
signed_by: owner
```

**Transitional**: `has_transitional_rules` bool + `transitional_note`
text; the viewer renders substance, not just a ⚠. Covers VAT 5%→15%
long-term contracts and CIT M/70 fiscal-year applicability.

### `circular_bindings` (new; interpretive layer, NOT redactions)

```yaml
circular_id: ZATCA-GUID-2021-05
provision_id: sa-vat-law:prov-033
effective_from: "2021-05-10"
effective_to: "2024-02-01"  # if superseded
summary_en: "ZATCA interpretation of Art 33 input-tax recovery for mixed supplies."
source_url: "https://zatca.gov.sa/..."
```

ZATCA circulars are interpretive positions, not amendments. They do NOT
create new redactions. Keeping them separate protects G2 (convergence to
official consolidation text).

### `decision_provision_bindings` (new; main moat)

```yaml
binding_id: bind-00001
decision_id: gstc-tvac-vt-2025-270990
target_act: sa-vat-law | sa-vat-ir | sa-cit-law | ...
target_status: resolved | pending_1b | act_only
target_provision_ids: [sa-vat-law:prov-033, sa-vat-ir:prov-040]
target_instrument: null | BR-24-02-12-1445   # for IR-level cases
disputed_period_start: "2019-01-01"
disputed_period_end: "2021-06-30"
applicable_redaction_ids:   # LIST — for boundary-crossing disputes
  - sa-vat-law:prov-033@1438-11-02    # 5% period
  - sa-vat-law:prov-033@1441-11-05    # 15% period
binding_confidence: high | med | low
binding_method: regex_v1 | llm_v1 | manual
validated: false
validated_by: null
case_class: substantive | procedural
```

**Schema design rationales** (all validated against GSTC corpus):
- Decisions can bind to IR provisions, not just Law provisions
  (VT-2025-270990 adjudicates ZATCA Board Decision 24-02-12 + MR 1754).
  `target_status: pending_1b` flags these for post-1b completion.
- Disputed periods frequently span the July 2020 5%→15% boundary;
  `applicable_redaction_ids` must be a **list**, not a single value.
- Procedural decisions (V-114985-2022 on bank-guarantee admissibility)
  have no tax period; `disputed_period_start/end = null` +
  `case_class: procedural` is a legitimate class.
- `target_act` resolution must come from decision-number prefix
  (V/VT/VA/VD), NOT body-text matching. Every VAT decision
  jurisdictionally recites "نظام ضريبة الدخل" in its preamble; body
  regex would misroute all 543 to CIT.

### `act_successions` (unchanged from v1)

Predecessor → successor relation with `article_correspondence` mapping.
MR 2216 → MR 1007 (Zakat IR); A/84 → M/84 (RETT).

## Validation — 6-gate protocol (sharpened)

G1–G6 as v1, with corrections:

- **G1 Instrument-register completeness**: triangulated across BOE
  popups + ZATCA consolidated footnotes + Umm Al-Qura search + Big-4
  alerts. Re-run as G2 precondition (gazette publishes weekly;
  snapshot at Phase 2 start goes stale by week 4-6).
- **G2 Endpoint convergence**: normalised R_final = normalised ZATCA
  consolidation for ≥98% articles / 100% substantive tokens.
- **G3 Dual-engine OCR**: two independent extractors on **every
  amending clause** (not just critical fields); 100% parity on numbers,
  dates, percentages, decree-numbers, and Arabic negations
  (`لا/غير/إلا/دون/ملغاة`). Zero silent tolerance.
- **G4 Bi-temporal sanity**: strictly monotonic `effective_from`;
  Hijri↔Gregorian via official Umm Al-Qura calendar table (replaces
  linear ±2-day converter in `build.py:2395-2435`).
- **G5 3rd-party spot-check**: 100% of high-litigation redactions (VAT
  5%→15%, CIT Arts 2/7/66/67, Labor Arts 74/75/77) verified against at
  least one Big-4 alert OR a GSTC decision quoting the historical
  wording verbatim. **The 543 verified GSTC decisions are the free
  oracle.**
- **G6 Human review**: 100% owner diff review of every non-trivial
  amendment event via the review tool (NZML-081). SHA-256 lock on
  approve. Not sampled.

Abstention banner for unverified intervals unchanged from v1.

## `body_en` policy (Option C, codified)

**Rule**: historical redactions carry verified `body_ar` + an
`en_delta_summary` (1-2 English paragraphs on what the amendment
substantively changed, Haiku-generated, Fable-QA'd). `body_en` is full
English ONLY on:

1. The latest redaction of every article (SEO surface).
2. Instrument redactions flagged `is_landmark_en: true` — specifically
   rate-change / threshold / fiscal-year boundary points
   (VAT 5%→15% July 2020; CIT M/70 fiscal years starting 2018).

**Three provisos** (NZML-082 acceptance):
1. **Latest-EN provenance**: full EN on latest MUST come from existing
   verified sources (sa-tax-ref enriched for VAT; OTD PDFs where they
   exist). Haiku generates ONLY `en_delta_summary`, never the canonical
   latest EN. Prevents "full EN" from silently meaning "Haiku EN" on
   new acts.
2. **Landmark enumeration**: `is_landmark_en` is a flag on instruments
   (not prose). Avoids per-act "is this one important enough" scope
   creep.
3. **UI honesty**: PIT viewer (NZML-090) renders an explicit banner
   when historical redaction shows AR body + EN summary: *"Historical
   versions: Arabic authentic text + English editorial summary of
   changes. Full English text verified only on the latest redaction
   and landmark instruments."*

**Rejected alternative**: EN-only for all historical redactions.
Rationale: 49% MAJOR translation rate on NZML-039 with a convergence
oracle; historical redactions have no OTD oracle (OTD translates
current law only), so errors would be both more likely and
undetectable. Editorial-negligence exposure per Neon round-4 §Q8.

## AI-cite static layer (new)

PIT delivery via R2 + client-side JS alone fails AI crawlers (they
don't click date pickers). Mandatory on every PIT article page:

1. **Static HTML changelog** — compact reverse-chronological timeline
   of redactions with dates, decree IDs, Umm Al-Qura issue links,
   rendered server-side in the HTML.
2. **`<link rel="alternate">`** to same-origin `/data/pit/<act>/<provision>.json`
   and `.md` (bilingual twins per redaction). **Same-origin is
   non-negotiable** — cross-origin `rel=alternate` is ignored by AI
   crawlers; R2-hosted bundles are fine for the client-side date-picker
   but cannot be the twin targets.
3. **`llms.txt`** updated with PIT paths and semantic hints.
4. **IndexNow** pushed on all new PIT URLs — ownership is NZML-089 (not
   NZML-065 b.5b, which is now deprecated in this flow).

The client-side date picker + word-level diff continues to use R2 for
the compact PIT JSON bundle. But the SEO/AI surface is server-rendered.

## G6 review tool (new; foundation, not detail)

The 100% owner-signoff policy makes review throughput, not API cost,
the dominant bottleneck. NZML-081 ships a local static HTML + minimal
Python HTTP server:

- **Left pane**: Umm Al-Qura scan image or text layer + link to source
  PDF + decree ID.
- **Right pane**: word-level diff `prev_redaction → proposed_redaction`
  with red/green token highlighting and special emphasis on changed
  numbers / dates / percentages / decree-numbers / Arabic negations.
- **Controls**: `A` approve → SHA-256 + append to `adjudications.yaml`
  + `signed_at` + redaction locked; `R` reject → prompt reason, stop
  chain, raise gap-banner; `Space` advance.
- **Keyboard-first**: 10-30 hour review sessions require keyboard
  navigation.

Smoke-test criterion: synthetic amendment event → full approve cycle →
artefact verification before any production diffs land.

## Maintenance commitment

Weekly Friday Umm Al-Qura ritual, activated **after** Pathfinder 1a
ships (not before — no PIT to maintain). Owner review SLA: 72 hours.
**Alert-on-fetch-failure**: ritual depends on Jeddah VM; a silent skip
is unacceptable. Cron sends `send_tg.py` on any fetch-channel failure.

## CF Pages file-count budget (new; design-time projection)

Current: 9,037 files (warn 14,000 / fail 18,000).

NZML-080 acceptance includes a projection table:

| Layer | Files | Cumulative | vs warn (14k) |
|---|---|---|---|
| Current | 9,037 | 9,037 | 64% |
| NZML-065 b.4 twins (per-article + per-decision) | ~+4,000 | ~13,000 | 93% |
| Full-corpus PIT twins (23 acts × ~N provisions × 2 lang × 2 formats) | TBD | TBD | TBD |

**Decision rule**: if projected 23-act PIT twins push past warn (14k),
twins migrate to R2 with same-origin via Cloudflare Workers edge proxy
(preserves AI-cite requirement) rather than Pages. Design placement
before NZML-083 starts.

## Immediate P0 fixes (ship before Phase 2 starts)

Updated from v1:

1. **Label truth-correction** — DONE in commit d1def91.
2. **NZML-070 `_DECREE_RE`** — DONE in commit d1def91.
3. **`/ar/about/` M/41 leak** — DONE in commit d1def91.
4. **NZML-047 PDPL SDAIA sync** — NEW. AR body resync to post-M/148
   from SDAIA V2 PDF. Fixes live AR/EN contradiction (prod shows pre-
   enforcement `كتابية` AR + post-M/148 `صريحة` EN on same page).
   Phase 1 scheduling, `small` effort.

## Checkpoint gate (new; sharpened from v1 "no ship dates committed")

**NZML-092 Phase 3 gate** after Pathfinder 1a ships. Metrics and
thresholds:

- **Throughput** (engineering): actual hours/article inc. G6 review;
  actual API cost vs projected $150-600 band.
- **Demand signals** (primary): AI-cite probe — ChatGPT/Claude/Perplexity
  tested with 5 "Saudi VAT historical rate" queries; count citations.
  Direct feedback from any practitioner.
- **Demand signals** (secondary, directional only): GSC impressions on
  new PIT URLs. **Weight low at checkpoint** — indexing lag + NZML-034
  only recently started mean raw GSC = structural zero at week 7-9.
  Re-read GSC at checkpoint +4 weeks.

**Go branch**: throughput reasonable (≤2× Neon estimate); AI-cite or
direct feedback positive. Proceed to 1b (VAT IR via ZATCA editions) +
rest of tax queue.

**No-go branch (explicit)**: throughput >2× Neon estimate OR AI-cite
zero after +4 week re-read OR owner review hours unsustainable.
Action: **stop historical backfill. Keep the consolidated-current
engine + the 543 GSTC decisions moat (binding at act-level, no
redaction binding). Preserve NZML-091 ritual for 1a only.** Non-tax
PIT never gets scheduled.

**Writing the kill branch in advance is non-negotiable** — a gate run
by the person who built the thing has no no-go unless written.

## Moat strategy (unchanged intent; decision-binding sharpened)

Four parallel layers:
1. **Data** — reconstructed redactions.
2. **GSTC decision binding** — the strongest moat. Sharpened scope:
   Pathfinder 1a ships a **binding pilot (30-50 rate-boundary VAT
   decisions)** + binding validation gate (sample audit + abstention
   default to `act_only` when confidence low). Full 543 binding moves
   post-checkpoint as its own workstream (NZML-087p). Rationale:
   543-full binding is a multi-week curation project with its own
   validation discipline — NZML-073 showed 40-86% contamination on
   automated cross-referencing. Shipping a broken binding is worse
   than shipping no binding.
3. **Brand / first-mover**.
4. **AI-cite network effect** — static layer per above.

Failure mode to avoid: 6-12 months of redaction reconstruction without
parallel visible moat shipping. Addressed by the pilot binding + AI-cite
static layer in Pathfinder 1a (not after it).

## Build.py refactor — sequencing

NZML-079 and NZML-080 touch overlapping surfaces. Sequence:

1. **NZML-079 first**: `build.py` 3,885 lines → `src/render/{core,
   decisions, phase1_vat, phase2a, boe_consolidated, pit_viewer, router}.py`.
   Acceptance: **byte-identical** dry-run output; 41/41 tests green
   without modifying test code.
2. **NZML-080 second (after NZML-079 ships)**: Hijri↔Gregorian
   calendar swap (replace linear `±1-2 days` with official Umm
   Al-Qura table). Separate acceptance: diff-review of legacy page
   dates (may shift ±1-2 days on affected articles); expected diffs
   logged.

Doing both in one PR violates NZML-079's byte-identical acceptance.

## Reconciliation: NZML-072 ↔ NZML-093 (CIT)

Both touch CIT. Overlap ~80%. Explicit split:

- **NZML-093** (Phase 2A stale fix, parallel to Pathfinder 1a): refresh
  the 12 stale phase2a files to current ZATCA consolidations. For CIT:
  update `sa-cit-law.phase2a.json` to post-M/70 ZATCA edition + fix
  flipped-negation Art 77(b)(1).
- **NZML-072** (ready, owner-approve): the BOE-popup grafting +
  NotInForce stubs for Arts 44-55. **Keep separate from NZML-093**:
  NZML-072 is the display layer (how CIT renders on prod); NZML-093 is
  the canonical-source refresh. NZML-093 ships first (canonical source
  must be correct before display tweaks).

## Open questions deferred to Month 1

- Granular ZATCA circular ingest format (web + PDF, no single feed).
- GSTC Working Rules RO 26040 → RO 25711 — act-succession pattern;
  pattern applies, implementation detail post-1a.
- GCC VAT Agreement: by-design no amendment timeline. Already banner'd.
  Stays current-consolidated.
- `coverage_status` UI wording for non-lawyer readers.

## Reviews preserved

- `~/reports/nizamlex-pit-pivot-review-2026-12-23/{prompt,neon,fable}.md`
  — round-4: Neon full (247 lines, architectural spine); Fable aborted
  (2-line IOU, $2.93 wasted — diagnostic for round-5).
- `~/reports/nizamlex-pit-pivot-review-round5-2026-12-23/{prompt,REVIEW}.md`
  — round-5: Fable 25KB, repo-grounded, 10 structural deltas. **Primary
  input to this v2.**
- `~/reports/nizamlex-wave1-inversion-critique-2026-12-23/` — Wave 1
  "grafting" critique, superseded by this pivot.
- `~/reports/nizamlex-wave1-3-review-2026-12-23/` — Waves 1-3 round 2.
- `~/reports/nizamlex-versioning-plan-2026-12-23/` — versioning audit
  round 1.

## What's NOT in this plan

- Timeline guarantees. Realistic estimate Fable round-5: Pathfinder 1a
  live in 8-10 weeks (mid-to-late Feb 2027) with NZML-087 descoped to
  pilot. Full-corpus timeline post-checkpoint.
- Monetisation / pricing / B2B channel.
- Non-tax acts PIT (Labor, Arbitration, Bankruptcy, Commercial Courts).
- Full 543-decision binding inside Pathfinder 1a (pilot only; full set
  is post-checkpoint).
- Zakat pre-2019 reconstruction (gap-banner by design).
