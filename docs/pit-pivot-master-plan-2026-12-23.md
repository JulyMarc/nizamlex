# Point-in-Time Pivot — Master Plan

_Authored 2026-12-23, after Fable+Neon round-4 architectural review.
Owner (`JulyMarc`) committed; superseded "current consolidated + amendment
list" model._

## Scope decision (owner, 2026-12-23)

**Full tax compliance timeline**, not Royal-Decree-statute-only.
Covers per-article redactions sourced from:
- Royal Decrees (Umm Al-Qura primary)
- Implementing Regulations (parent Royal Decree + ZATCA Board Resolutions)
- Governor Decisions (ZATCA Governor's decisions on IR amendments)
- Transitional / fiscal-year applicability clauses (e.g. VAT 5%→15% July 2020,
  M/70 1439H effective "for fiscal years starting 2018-01-01")
- ZATCA Circulars where they bind legal interpretation of a specific article

Neon round-4 flagged this is 5× harder than Royal-Decree-only.
Owner accepts the scope.

## Non-scope

- Non-tax acts (Labor, PDPL, Arbitration, Bankruptcy, Commercial Courts,
  etc.) do NOT ship as PIT in v1. They stay on the current consolidated
  model with the corrected "As-enacted + amendments" label until the tax
  stack is complete and a decision is taken on demand expansion.
- PDPL M/19 is used as **pipeline pathfinder** (Pathfinder #2) for schema
  + validation + diff UX because it's small, modern, has 1 clear major
  amendment (M/148), and fixes a P0 live AR/EN contradiction. PDPL does
  NOT ship as live PIT — once validated, it stays on the current model.

## Pathfinder pair (Days 15-45)

Pathfinder #1 (ships live PIT): **VAT Law M/113** — 53 articles, 3-4
instruments, clean ZATCA consolidation oracle, direct connection to the
543 verified GSTC VAT decisions (unlocks the killer "decision → historical
5% vs 15% redaction" UX).

Pathfinder #2 (pipeline validation only, not shipped as PIT): **PDPL M/19**
— 43 articles, 1 major M/148 amendment touching 24 articles, exercises
partial word-swap (`كتابية`→`صريحة`), paragraph insertion (Art 6(4)), full
article rewrites. Fixes the P0 live AR/EN contradiction on prod against
SDAIA V2 PDF as oracle.

## Execution order (owner directive, 2026-12-23 evening)

**One act fully to completion before the next begins.** No shallow-pass.

Tax corpus order:
1. VAT (Pathfinder #1) — M/113 Law + IR + Board Resolutions + Circulars
2. Excise — M/86 Law + IR + Board Resolutions
3. CIT / Income Tax Law — M/1 + IR + M/70 Chapter 10 repeal
4. RETT — A/84 → M/84 act-succession model
5. Zakat — Decree M/40 + MR 2216 → MR 1007 succession
6. E-invoicing / TP Bylaws / GSTC Rules + Committee Rules

Non-tax acts deferred to v2, pending GSC traction and demand signal on
tax PIT.

## Architecture (Neon round-4 verdict: no automated text patching)

**Rejected**: delta-patch engine that reconstructs R_N from R_0 by
applying parsed amendments in order. Legal amendments are not
`git apply` diffs; one OCR miss cascades through downstream redactions.

**Adopted**: hybrid LLM-propose + human-sign materialized redactions.

End-to-end flow:

1. **Instrument Register** (triangulated BOE + ZATCA + Umm Al-Qura +
   Big-4 trackers → every amending instrument accounted for, including
   BOE silent omissions like M/131 on CIT).
2. **Gazette acquisition** — Umm Al-Qura issue PDFs + BOE viewer PDFs,
   immutable raw storage, SHA-256 per file.
3. **LLM-assisted extraction + proposal** — Haiku 4.5 vision for modern
   PDFs; Sonnet/Opus for pre-2015 scans. LLM emits BOTH structured
   change record AND a proposed materialized post-amendment `body_ar`
   for each touched article (not a parser-brittle delta).
4. **Deterministic diff + human-in-the-loop gate** — word-level diff
   `prev_redaction → proposed_redaction` highlighted against the
   verbatim Umm Al-Qura quote. **Owner signs off on every diff.**
   SHA-256 locks on signoff.
5. **Backward anchor check** — assert final materialized redaction
   matches current regulator's official consolidation (ZATCA / SDAIA /
   HRSD) after Unicode NFC + Arabic punctuation normalisation.
6. **Delivery** — one canonical HTML page per article (latest text,
   SEO-indexed, preserves CF Pages file budget); per-act PIT JSON
   bundle (~200-800 KB gzipped) on Cloudflare R2 (10 GB free, zero
   egress); client-side JS renders date picker + version banner +
   word-level diff.

## Data model (Neon round-4 verdict: materialized redactions, not patches)

Three linked entities, authored in SQLite or JSON-on-disk:

```
provisions (permanent opaque IDs):
  provision_id        # e.g. "sa-cit-m1:prov-044"
  act_id              # e.g. "sa-cit-m1"
  display_number      # e.g. "44", "79 مكرر"

instruments:
  instrument_id       # e.g. "RD-M153-1441"
  kind                # royal_decree | board_resolution |
                      #   governor_decision | ministerial_resolution
  decree_date_hijri
  gazette_pub_date_hijri
  uqn_issue_no
  effective_from_hijri
  effective_from_gregorian
  is_retroactive: bool
  applicability_note  # e.g. "Applies to fiscal years starting 2018-01-01"
  source_pdf_sha256

amendment_events (immutable ledger):
  event_id
  instrument_id
  provision_id
  operation           # replace | insert | delete | renumber
  amended_scope       # whole | para:a | def:worker
  quoted_amendment_text_ar  # verbatim Umm Al-Qura quote

redactions (materialized snapshots):
  redaction_id        # e.g. "sa-cit-m1:prov-002@1441-11-05"
  provision_id
  effective_from_hijri / gregorian
  effective_to_hijri / gregorian  # null if current
  body_ar
  body_en
  source_amendment_event_ids: list
  coverage_status     # verified | gap_unreconstructed |
                      #   not_yet_enacted | repealed
  sha256_signed       # owner signature lock
  signed_at           # ISO timestamp

act_successions:
  predecessor_act_id
  successor_act_id
  article_correspondence: list[{old_provision_id, new_provision_id}]
```

Rationales:
- Keys are `provision_id`, never `article_number` — survives renumbering.
- Bi-temporal: `instrument_date` ≠ `gazette_pub_date` ≠ `effective_from`
  ≠ `effective_to`. All four required for retroactive + transitional
  clauses to render correctly.
- Partial amendments stay article-granularity; paragraph-level diff
  computed dynamically between two materialized redactions. Paragraph
  renumbering/merge/split is common in KSA; paragraph-level versioning
  explodes edge cases.
- Act succession is a separate relation, not an amendment. MR 1007
  (1445H) and M/84 (1446H) are NEW acts that repeal their predecessors.
- GSTC decisions bind to `(act_id, provision_id, disputed_tax_period_
  or_decision_date)`, NOT `decision_date`. A 2024 decision on a 2019
  VAT assessment binds to the 2019 redaction (5% VAT), not the 2024
  redaction (15% VAT).

## Validation — 6-gate acceptance protocol (owner accepted 2026-12-23)

Before any act is labelled **✅ Gazette-reconciled (editorial verification —
not certified by a KSA-licensed lawyer)**, all six gates must pass:

**G1 — Instrument register completeness.** Every decree / resolution
appearing in any of {BOE popups, ZATCA consolidated footnotes, Umm
Al-Qura search, Big-4 tax alerts} is accounted for in `instruments[]`
(applied or marked `out_of_scope_omnibus`).

**G2 — Endpoint convergence.** Normalised `R_final` = normalised
official regulator consolidation for ≥ 98% of articles, 100% of
substantive tokens. Every residual diff manually adjudicated and
logged in `adjudications.yaml`.

**G3 — Dual-engine OCR agreement.** Two independent extractors on every
amending clause; 100% numeric, date, percentage, decree-number, and
Arabic negation (`لا`, `غير`, `إلا`, `دون`, `ملغاة`) parity.
Zero silent tolerance. Catches the kind of bug that flipped
`sa-cit-law.phase2a.json` Art 77(b)(1) negation.

**G4 — Bi-temporal sanity.** Strictly monotonic `effective_from`
intervals per provision, zero unintended overlaps, zero unintended
gaps. Hijri↔Gregorian via official Umm Al-Qura calendar table
(not the linear ±2-day approximation currently in `build.py`).

**G5 — Independent 3rd-party spot-check.** 100% of "high-litigation /
rate / deadline / penalty" redactions (VAT 5%→15%, CIT Arts 2/7/66/67,
Labor Arts 74/75/77) verified against at least one Big-4 alert
(EY/PwC/KPMG/Deloitte) OR a GSTC decision quoting the historical
wording verbatim. (Our 543 verified GSTC decisions are a FREE
authoritative primary-source oracle already on disk — use them.)

**G6 — Human review.** 100% owner diff review of every non-trivial
amendment event. Not sample. For an act with ~50-120 amendments,
reviewing highlighted word-diffs is 10-30 hours — not weeks.

Abstention: when an interval is unverified, render the exact gap
banner: *"Historical text between \[date A\] and \[date B\] is not
reconstructed due to unverified instrument \[ID\]. Consult Umm
Al-Qura Issue \[X\]."* Never interpolate across a missing instrument.

## Legal framing (EUR-Lex battle-tested disclaimer)

Every PIT page carries:

> *"Unofficial editorial consolidation reconstructed from published
> Umm Al-Qura Gazette instruments. Not legally binding; not reviewed
> by a Saudi-licensed lawyer. Only the official Arabic texts published
> in the Umm Al-Qura Gazette are legally authentic. Do not rely on
> this text for filings, disputes, or tax assessments without
> verifying the primary gazette scans linked below."*

Covered under KSA Copyright M/169 Art 4 ¶2 (republishing official
texts), NOT advice-giving under M/38 Law of Legal Profession.

## Maintenance commitment (owner, 2026-12-23)

**Weekly Friday Umm Al-Qura ritual** (non-skippable):
1. Fetch every Umm Al-Qura issue published since last ritual.
2. Diff-match against watched decree patterns for every live PIT act.
3. For any match, run the ingest pipeline to produce a proposed
   amendment event + proposed new redaction.
4. Owner reviews + signs within 72 hours.
5. Ship.

**Continuous monitoring**: ZATCA site changelog, GSTC publication feed,
MOJ laws portal. Alerts via `send_tg.py`.

Stale PIT is worse than static PDF because the UI implicitly promises
"pick today's date, get today's law." Non-maintenance =
reputational suicide.

## Cost (Neon round-4 estimates, owner accepted)

- API: $150-600 for full 23-act backfile (Haiku 4.5 vision + Sonnet/Opus
  QA on pre-2015 scans).
- Infra: $0-6/mo (CF R2 for JSON bundles; CF Pages free tier; Jeddah
  OCI VM must flip to PAYG per NZML-055).
- Solo time: 6-12 months calendar for the 23-act tax stack. UK National
  Archives reference point — 19 FTE + 70+ external editors with a
  160k-effect backlog — argues against "faster".

## Moat strategy (addresses owner's copyability concern 2026-12-23)

Four layers; execute all four in parallel:

1. **Data** — reconstructed redactions. Replicable by competitor with
   3-5 editors + budget in 3-6 months. Medium moat.
2. **GSTC decision binding** — verbatim-quote binding of 543+ decisions
   to specific redactions. Expensive to copy; requires tax-law
   expertise + manual editorial curation. **Strongest moat; prioritise.**
3. **Brand / first-mover** — nizamlex.com as the known reference.
   Reinforced by AI citations. Medium moat; depreciates on competitor
   LinkedIn push.
4. **AI-cite network effect** — ChatGPT / Claude / Perplexity stably
   citing nizamlex. Build via NZML-065 b.3-b.5 (llms.txt, IndexNow,
   structured metadata, `.json`/`.md` twins). Moderate moat with lock-in
   potential.

**Failure mode to avoid**: spending 6-12 months on redaction
reconstruction without parallel decision-binding + AI-cite push →
launched engine, no audience, copied before monetisation.

## Build.py refactor (Neon round-4 landmine #2)

`build.py` is 3,877 lines. Adding a 4th rendering paradigm (PIT
redactions + diffs + act successions + bilingual twins) without
refactor stalls velocity by Month 2-3.

**Plan**: before VAT pilot starts, extract into modules:
```
src/render/
  __init__.py
  core.py              # head, masthead, footer, disclaimer, t()
  decisions.py         # GSTC decision rendering
  phase1_vat.py        # legacy
  phase2a.py           # legacy
  boe_consolidated.py  # legacy label-corrected
  pit_viewer.py        # NEW — materialized-redaction renderer
  router.py            # dispatches per act_id → appropriate renderer
```

Keep legacy renderers intact; new PIT work goes into `pit_viewer.py`.
Migration per act as it reaches PIT-verified status.

## Immediate P0 fixes (ship before pivot starts)

These fix misleading prod state. Not pivot work — truth gates.

1. **Label truth-correction** — Labor / PDPL / CIT / Arbitration /
   Bankruptcy / Commercial Courts pages currently read "Current
   consolidated text (shown above)". Change to "As-enacted text +
   subsequent amendments listed below". AR equivalent.
2. **NZML-070** — `_DECREE_RE` NBSP/colon regex fix. 9 of 12 CIT
   popups currently emit `decree: null`.
3. **`/ar/about/` M/41 leak** — Arabic About page still cites repealed
   M/41, should read M/169 per NZML-053 closure.

These three are the gate before pivot infrastructure work begins.

## Open questions deferred to Month 1

- ZATCA circular ingest format (ZATCA publishes via web + PDF; no
  single feed). Needs separate research.
- GSTC Working Rules succession RO 26040 → RO 25711 — same
  act-succession pattern as RETT.
- GCC VAT Agreement: by-design no amendment timeline. Already banner'd
  2026-12-23. Stays as current-consolidated.
- `coverage_status` display UI: how to communicate partial / verified /
  gap states to non-lawyer readers without legal-risk language.

## Reviews preserved

- `~/reports/nizamlex-pit-pivot-review-2026-12-23/{prompt,neon,fable}.md`
  — this plan's primary architectural inputs.
- `~/reports/nizamlex-wave1-inversion-critique-2026-12-23/` —
  prior Wave 1 "grafting" critique, now superseded.
- `~/reports/nizamlex-wave1-3-review-2026-12-23/` — Waves 1-3 open
  questions round 2.
- `~/reports/nizamlex-versioning-plan-2026-12-23/` — original versioning
  audit review round 1.

## What's NOT in this plan

- Timeline guarantees. Owner thinks faster than 6-12 months is possible;
  Neon math + UK National Archives reference point argues against.
  Reality will test this; no ship dates committed.
- Monetisation / pricing / B2B channel. This plan is content + pipeline.
  Distribution is a separate track.
- Non-tax acts coverage. Deferred until tax stack ships and demand
  signal justifies expansion.
