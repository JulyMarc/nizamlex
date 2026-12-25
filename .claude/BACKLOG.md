# BACKLOG — nizamlex.com

Open work only. Done tasks → `.claude/ARCHIVE.md`.

## Current objective (2026-12-23 evening)

**PIT Pivot v2 plan executing** (`docs/pit-pivot-master-plan-v2-2026-12-23.md`),
authored after Fable round-5 critique
(`~/reports/nizamlex-pit-pivot-review-round5-2026-12-23/REVIEW.md`).

Target of this phase: ship **Pathfinder 1a (VAT Law M/113 only)** live with
PIT viewer + binding-pilot (30-50 rate-boundary GSTC decisions) + AI-cite
static layer, then checkpoint gate (NZML-092). **Short path since 2026-12-24**
(see plan v2): no gazette OCR; the earlier week estimates no longer apply. Full 23-act tax corpus is post-checkpoint, gated on
AI-cite + practitioner-feedback signal (NOT GSC alone — indexing lag).

Labor GSC pilot (NZML-038) runs in parallel but is **not** this phase's gate.

## Active plan (v2) sequence

| Phase | Tasks | Est |
|---|---|---|
| **0 — State sync + Master Plan v2 + pre-auth gates** | 075, 076 (done), 077 (done), 078 | ~1 day + owner |
| **1 — Foundation (parallel)** | 079, 080, 081, 082, 047, 093 | 1-2 wk |
| **2 — Pathfinder 1a: VAT Law M/113** | 084a, 086, 085b, 088, 087p, 090, 089, 091 (084 by hand, in parallel) | re-estimate after 084a |
| **3 — Checkpoint gate** | 092 | 1 wk |
| Post-checkpoint | 1b (VAT IR via ZATCA editions) + rest of tax stack | TBD |

## New tasks (v2 plan)

Summary first; full H3 blocks below for the critical-path items.

| ID | Task | Priority | Status | Effort | Auto |
|---|---|---|---|---|---|
| NZML-075 | State hygiene — commit last_release_file_count.json; sync MEMORY/BACKLOG to HEAD d1def91; smoke 6 label-corrected pages | high | todo | tiny | true |
| NZML-076 | Fable round-5 review | — | done 2026-12-23 | — | — |
| NZML-077 | Master Plan v2 drafted (docs/pit-pivot-master-plan-v2-2026-12-23.md) | — | done 2026-12-23 | — | — |
| NZML-078 | Owner-queue extended — NZML-055 ✅, NZML-034 ✅, NZML-006 ✅ (closed by deletion), cf-write R2 scope + service enabled ✅ | — | done 2026-12-24 | — | — |
| NZML-079 | build.py refactor → src/render/{core,decisions,phase1_vat,phase2a,boe_consolidated,pit_viewer,router}.py; byte-identical verified at every step; 41/41 tests green no test code changes. build.py 3885→659 lines. Done in 8 steps across commits 27c1973, 0f64454, 1f31c38, 336456e. | — | done 2026-12-24 | — | — |
| NZML-080 | PIT schema v2 — data/pit/ + 7 JSON Schemas + 7 fixtures + validator + 58 unit tests + canonical acts.json. 22 enforced invariants. Hardened via 3 review rounds (self-audit 3 + Fable round-6 11 + Neon round-6 11 = 25 fixes). Commits 3a7c951 → 3673f78 → 38c0d41 → d940dee. | — | done 2026-12-24 | — | — |
| NZML-081 | G6 review tool — v2 design `b630c2d` + step 1 `8959335` + steps 2-7 `3f60f21` + post-impl critical fixes `76b171c` (round-7 Fable + Neon review found 5 convergent critical + 1 unique critical + 3 convergent high; all closed). 204/204 tests green. Medium/low batch (token-leak, keyboard e.code, regex order, diff char_pairs, lockfile race, build-gate reverse-FK, JCS cross-parser, non-ASCII compare_digest, etc.) deferred to NZML-081c. **Code-complete for real run; still medium-batch TBD.** | critical | code-complete 2026-12-24 (med/low batch pending as NZML-081c) | medium | false |
| NZML-082 | body_en Option C policy — docs/body-en-policy.md; 3 provisos (latest-EN provenance, is_landmark_en instrument flag, UI-asymmetry banner) — commit 27c1973 | — | done 2026-12-23 | — | — |
| NZML-081c | NZML-081 med/low batch (12 items from post-impl review) — F8 token redact in log + F10 e.code keyboard + F11 regex order + F12 char_pairs diff rendering + N7 build-gate fail-on-corrupt + reverse FK + empty source check + N8 lockfile O_EXCL + N10 U+2028/U+2029 strip + N11 socket timeout + N12 adjudications schema allOf + N13 fsync_dir + N14 compare_digest bytes + URL token strip. +3 regression tests. Commit `a2c6146`. 218/218 green. | medium | done 2026-12-24 | small | partial |
| NZML-083 | G1 Instrument register (VAT M/113) — registry shipped `5c8507f`: `data/pit/instruments.json` = M/113, M/52, A/638 (M/26 excluded, no evidence). BOE + ZATCA cover all three; Big-4 covers M/113 and A/638, none found for M/52. **UQN leg open** → closes in NZML-084 via each entry's `verification.open_points` | high | review (UQN leg in 084) | medium | partial |
| NZML-083a | Hijri→Gregorian calendar precondition — shipped 2026-12-24 `3f1a4d1`: `data/calendar/uqn_hijri_gregorian.json` seeded with 4 rows (3 `needs_uqn_confirmation`), `src/pit/hijri.py` lookup/provenance helpers, validator hard-fails on unknown or disagreeing date, `effective_from_basis` enum added. 11 new tests. **Primary-source UQN confirmation during NZML-084 Jeddah fetch is remaining work; validator allows the seeded dates for now.** | critical | mostly done 2026-12-24 (pending primary-source UQN confirmation during 084) | tiny | false |
| NZML-085 | OCR extraction from gazette scans — **not needed for VAT Law or VAT IR** (short path 2026-12-24). Reconsider only for an act without official old text | low | parked | large | false |
| NZML-087a | GSTC decision prefix → target_act map — shipped `37ac65a`: 543/543 IDs enumerated, 8 prefixes; 7 → VAT, `VA-` unresolved (forum hears VAT + excise + RETT); 28 non-VAT overrides (12 RETT, 16 excise); validator compares tax group (VAT Law/IR both pass), unknown prefix warns | — | done 2026-12-24 | — | — |
| NZML-087p | GSTC binding PILOT — 30-50 rate-boundary VAT decisions (5%↔15% boundary 2020-07); PRE-REGISTERED STOP conditions: act_only ≤20% AND resolved ≥50% AND audited precision ≥95% on ≥20% sample. Pending_1b allowed for `target_act: sa-vat-ir` with `target_instrument: "sa-vat-ir:base"` when IR articles named. OCR-noise normalisation pass. Depends on 087a prefix map | high | blocked (080, 087a) | medium | false |
| NZML-091 | Weekly Friday Umm Al-Qura ritual — split: **091a** lightweight VAT-keyword alert (ship right after 084) + **091b** full extraction + 73h watchdog (ship with 090). Cron + user systemd; alert-on-fetch-failure via send_tg.py (not silent skip) | medium | blocked (090 ship for 091b; 084 for 091a) | medium | true |
| NZML-092 | Checkpoint gate — **20-25 stratified queries** (rate change + historical wording + GSTC period lookup), run T+2wk AND T+6wk; edge-log tracking of AI bot fetches on /data/pit/ twins. Pathfinder 1a DONE criterion: all 53 M/113 articles live; ≥95% verified; 100% rate-change articles verified; ≥30 pilot bindings live. **No-go branch**: stop backfill, keep consolidated engine + decisions moat | high | blocked (089, 090, 091) | small | false |
| NZML-093 | Phase 2A STALE fix (parallel to Pathfinder 1a) — refresh 12 stale phase2a files to current ZATCA consolidations; CIT: flipped negation in Art 77(b)(1) fixed, live 2026-12-25 + post-M/70 ZATCA edition (**subsumes canonical-source half of NZML-072**; NZML-072 keeps the BOE-popup display layer) | high | todo | medium | partial |
| NZML-100 | GCC VAT Agreement: check whether the 2026 amendments entered into force (Arts 78-79: second ratification deposited) and whether ZATCA replaced its 2017 PDF; then replace the text of Arts 12(4), 13, 25(1), 64, 71(4) and keep both versions. Full text: decreesa.com/p/516204 (M/280); amendment wording identical to the gazette page of CoM Decision 887 (`uqn.gov.sa/decisions-and-regulations/4001105`, published 2026-06-05, compared 2026-12-24, no commencement date in it). On the next deploy: link the notice to the gazette page and add that Article 78 requires the approval of all member states. Check monthly; also the excise twin, CoM Decision 442 of 2025-12-23 (decreesa.com/p/513602) | medium | todo | small | false |
| NZML-112 | Gazette pages: six of seven seen 2026-12-25 (4681, 4667, 4672, 4813, 5080, 5082; dates confirmed, register updated). Left: (a) done: old Article 49 of the VAT Law re-signed with «العلم به», live in deploy `24d23236`; (b) owner's word on RETT Regulations Arts 1-5, 10, 11: the gazette (5080) corrects grammar slips of ZATCA's file, no change of meaning, exact word list to be made article by article first; (c) A/638 is not among the decisions in 4835-4838, issue still unknown; (d) resolutions missing from ZATCA's lists: not searched yet. Google's answer checked 2026-12-25: nothing new for (c) and (d). GCC Agreement compared with the gazette: Article 76 is missing there and Arts 77-79 are numbered 76-78; note on Arts 76-79 live, deploy `01aaab8e`. Fable and Neon checked too: both choose the gazette wording for (b); the gazette-website PDF of 16 June 2020 is gone (404), and the Internet Archive kept only the viewer page of 21 June 2020, not the file: closed unless a copy turns up. Word list for (b), 12 articles, reviewed by Fable and Neon: `docs/rett-gazette-wording-2026-12-25.md`, waits for the owner's word to re-sign. All in `docs/gazette-gaps-results-2026-12-25.md`. Exact start day of 9-3-19 stays open | medium | in_progress | small | false |
| NZML-096 | Verify amendment lists for the 14 acts now marked "being verified", CIT done 2026-12-25 (cover of ZATCA's edition of October 2024: M/113, M/131, M/70, M/52, M/153). Next: Excise (M/113, M/52), Income Tax Regulations | medium | todo | medium | false |
| NZML-108 | `/SKILL.md` for AI agents: one static file with URL scheme, `.json`/`.md` twins, how to read a text as of a date, Arabic prevails. Accept: a clean agent given only this file answers 3 control questions ("article X on date Y") with the right version and URL. Helps NZML-092. After 098, 106, 100, 096. Fable and Neon: take (`~/reports/nizamlex-gtm-ideas-review-2026-12-25/`) | medium | todo | small | true |
| NZML-109 | Static change feed: `changes.json` + Atom built with the site (act, article, in-force date, links to both versions), linked from llms.txt; no webhooks. Accept: a new version adds an entry, the feed validates. After the law queue (Neon: only once the site is opened to indexing) | low | todo | small | true |
| NZML-110 | Hijri date beside the Gregorian one for the start and end of each version, in HTML and `.json` (instruments already show Hijri). Only from the official calendar table, no computed dates. Accept: every version shows both dates or says the Hijri one is not confirmed; 20 random ones match the source | medium | todo | small | false |

### NZML-075 — State hygiene

```yaml
id: NZML-075
priority: high
status: todo
created: 2026-12-23
effort: tiny
auto_ok: true
acceptance:
  - data/last_release_file_count.json committed
  - .claude/MEMORY.md current to HEAD d1def91
  - .claude/BACKLOG.md (this file) matches v2 plan
  - 6 label-corrected pages smoke-pass on prod (Labor, PDPL, CIT,
    Arbitration, Bankruptcy, Commercial Courts)
```

### NZML-078 — Owner-queue extended

```yaml
id: NZML-078
priority: critical
status: todo (owner)
created: 2026-12-23
effort: tiny
auto_ok: false
blocks: [NZML-083, NZML-084, NZML-090, NZML-092]
acceptance:
  - NZML-055: OCI account → PAYG + $1 alert (keeps Jeddah VM alive)
  - NZML-034: GSC request-indexing on 10-12 priority URLs (starts
    indexing clock during build; without this NZML-092 GSC signal is
    structurally blank)
  - NZML-006: naliev.com/studies/sa-tax → nizamlex 301
  - cf-write token scope expansion: R2:Bucket:Write (NZML-090 depends)
notes: >
  5 min total owner work. Non-skippable. Each sub-item resolves a
  live NZML-0xx ticket in the owner queue.
```

### NZML-079 — build.py refactor

```yaml
id: NZML-079
priority: critical
status: todo
created: 2026-12-23
effort: large
auto_ok: false
blocks: [NZML-083, NZML-090]
acceptance:
  - src/render/build.py 3885 lines decomposed into:
    src/render/core.py (head, masthead, footer, disclaimer, t())
    src/render/decisions.py (GSTC rendering)
    src/render/phase1_vat.py (legacy)
    src/render/phase2a.py (legacy)
    src/render/boe_consolidated.py (legacy label-corrected)
    src/render/pit_viewer.py (new, stub only here — populated in NZML-090)
    src/render/router.py (dispatches per act_id)
  - scripts/release.py --dry-run produces byte-identical output vs HEAD d1def91
  - 41/41 existing tests green WITHOUT modifying test code
  - CF file-count projection added (feeds NZML-080 acceptance)
notes: >
  Sequencing: NZML-079 ships first (byte-identical). NZML-080's Hijri
  calendar swap (replacing linear ±2-day converter in current
  build.py:2395-2435) is SEPARATE and ships after, with its own
  diff-review of affected legacy pages.
```

### NZML-080 — Data schema finalization

```yaml
id: NZML-080
priority: critical
status: todo
created: 2026-12-23
effort: medium
auto_ok: false
blocks: [NZML-083, NZML-087p, NZML-090]
acceptance:
  - data/pit/ layout per Master Plan v2 §Data model v2
  - entities: provisions, instruments (GLOBAL with effects[]),
    amendment_events, redactions, act_successions, circular_bindings,
    decision_provision_bindings
  - kind enum: royal_decree, royal_order, com_resolution,
    ministerial_resolution, board_resolution, governor_decision, circular
  - redactions: has_transitional_rules (bool) + transitional_note (text)
  - instruments: is_landmark_en (bool) + landmark_reason (text)
  - decision_provision_bindings: target_act, target_status (resolved |
    pending_1b | act_only), disputed_period_start/end (nullable),
    applicable_redaction_ids (list), case_class (substantive | procedural)
  - Hijri↔Gregorian via official Umm Al-Qura calendar table (replaces
    build.py:2395-2435 linear converter)
  - CF file-count projection table (current + b.4 twins + full-corpus
    PIT twins vs 14k warn / 18k fail); R2-vs-Pages placement decided
  - fixtures + unit tests for sanity (monotonic effective_from,
    no unintended overlaps, serialisation roundtrip)
```

### NZML-081 — G6 review tool

```yaml
id: NZML-081
priority: critical
status: design-done, impl todo
created: 2026-12-23
updated: 2026-12-24
effort: medium
auto_ok: false
blocks: [NZML-088]
design_doc: docs/nzml-081-g6-review-tool-design.md (v2, 721 lines)
review_artefacts: ~/reports/nizamlex-g6-tool-design-review-2026-12-24/
acceptance:
  - src/pit/signing.py — single-source NFKC+Tatweel/BOM/ZWSP strip pipeline + canonical JSON + strict timestamp + RECIPE_VERSION "nizamlex-redaction-v1"
  - scripts/review_server.py — ThreadingHTTPServer + per-session CSRF token + threading.Lock on adjudicate + write-ahead journal + startup reconciliation
  - static review_amendment.html — vanilla JS, A/R/N/U keyboard (Space UNBOUND), deferred-commit 3s undo toast, SequenceMatcher(autojunk=False) + two-layer normalisation + char-level second pass
  - Highlight regex: Arabic-Indic + Extended Arabic-Indic digits, spelled-out percents (خمسة بالمائة), extended repeal verbs (يلغى/تلغى/ليس/باستثناء)
  - adjudications.jsonl — polymorphic envelope (record_type: amendment_event_verify | redaction_sign | event_reject | revocation | decision_binding | skip)
  - scripts/revoke_adjudication.py — appends revocation record, clears sig fields, demotes coverage_status
  - acts.json.pit_render_mode: "full"|"summary_only" + NZML-090 respects toggle
  - Build-time hash gate in src/render/pit_viewer.py (exit 7 on verify_signature mismatch; FK integrity check)
  - 9 smoke scenarios in tests/ incl. tampering via independent verifier (NOT importing canonical_json); fixture path unified tests/fixtures/g6_synth/
  - Session git protocol: preflight pit_validator + dirty-tree warn; postflight commit template
  - Telemetry ~/logs/nzml-081-stats.jsonl v1-mandatory (idle-cap 5min)
  - body_en NOT in sha256_signed (future additive sha256_en_signed); effective_to_gregorian NOT in hash (single permitted null→date transition)
notes: >
  v2 design hardened via round-7 triangulation (Fable $2.46 + Neon ~$7 =
  ~$10 of $20 budget). 31 findings, 7 convergent critical/high. No
  further review before impl — diminishing returns curve confirmed.
  Highest-leverage task in Phase 1; owner-hours bottleneck dominates
  API cost 10×.
```

### NZML-087p — GSTC binding PILOT (sharpened)

```yaml
id: NZML-087p
priority: high
status: todo
created: 2026-12-23
effort: medium
auto_ok: false
blocked_by: [NZML-080]
acceptance:
  - Scope: 30-50 VAT decisions, filtered to disputes with disputed
    period crossing or adjacent to July 2020 5%→15% boundary
  - Act resolution via `data/pit/act_prefix_map.json`, NOT body
    text (all 543 decisions recite "نظام ضريبة الدخل" jurisdictionally
    → body regex would mis-route to CIT)
  - Exclude the 28 non-VAT decisions in act_prefix_map.json
    `decision_overrides`; for `VA-` IDs confirm the tax from the header
    docket (V/VT/RVT = VAT, RET = RETT, ST = excise)
  - OCR-noise normalization pass on body_ar before any period/number
    regex (token splits like "المستأنِ فة", "رقمVA" — Fable round-5 §Q6.3d)
  - disputed_tax_period: {start, end, null for procedural}
  - applicable_redaction_ids: LIST (period can cross July 2020 boundary)
  - target_status: resolved | pending_1b (IR-level) | act_only
  - Binding validation gate: sample audit (N ≥ 10%) vs decision body
    text; abstention default = act_only when confidence < threshold
notes: >
  Full 543 binding is a post-checkpoint workstream (NZML-087-full),
  NOT inside Phase 2. Rationale: NZML-073 showed 40-86% contamination
  on automated cross-referencing; shipping broken binding harms moat.
```

### NZML-092 — Checkpoint gate

```yaml
id: NZML-092
priority: high
status: todo
created: 2026-12-23
effort: small
auto_ok: false
blocked_by: [NZML-090 live on prod]
acceptance:
  - Measured: actual hours/article inc. G6 review; API cost vs $150-600
    projected band
  - Primary signals: AI-cite probe (5 Saudi VAT historical-rate queries
    across ChatGPT, Claude, Perplexity → count nizamlex citations);
    direct practitioner feedback
  - Secondary signal: GSC impressions on PIT URLs — DIRECTIONAL ONLY at
    checkpoint date (indexing lag; NZML-034 clock only just started);
    re-read GSC at checkpoint +4 weeks
  - Go branch: throughput ≤2× Neon estimate AND (AI-cite >0 OR direct
    feedback positive) → proceed to 1b (VAT IR via ZATCA editions) +
    tax queue
  - No-go branch: throughput >2× Neon estimate OR AI-cite zero after
    +4wk re-read OR owner review hours unsustainable → STOP historical
    backfill. Keep consolidated-current engine + 543 GSTC decisions
    moat (act-level binding only, no redaction binding). Preserve
    NZML-091 ritual for Pathfinder 1a only. Non-tax PIT never schedules.
notes: >
  No-go branch MUST be written before Phase 2 starts. A gate run by
  the person who built it has no no-go unless pre-committed.
```

## Pre-existing tasks (reconciled with v2)

| ID | Task | Priority | Status | Effort | Auto |
|---|---|---|---|---|---|
| NZML-047 | **MOVED TO PHASE 1**: PDPL SDAIA sync — AR body resync to post-M/148 from SDAIA V2 PDF; fixes live AR/EN contradiction. No longer a Pathfinder #2; just a sync task. | high | todo | small | true |
| NZML-068 | Versioning audit — W0 shipped; Waves 1-5 remain but **largely superseded by v2 PIT plan** (materialized redactions replace popup grafting). Keep OPEN for Wave 0 post-work (test coverage, parser edge cases). | medium | in_progress | medium | partial |
| NZML-069 | Parser: bis-article (مكرر) + naked-ordinal support (Labor 79bis/229bis; Commercial Courts 19, 26). Removes `max_skipped_unknown: 2` tolerance. | medium | todo | small | true |
| NZML-071 | Phase 2A metadata audit — **SUBSUMED by NZML-093 for the re-stamp half**. This ticket now tracks only secondary-source migration (4 files on gstc.gov.sa → ZATCA-direct) after NZML-093 lands. | medium | blocked (NZML-093) | small | partial |
| NZML-072 | Wave 1 BOE-popup grafting + NotInForce stubs for CIT Arts 44-55. **Keep separate from NZML-093**: 093 fixes canonical AR source; 072 is the display layer graft. 072 ships AFTER 093 (canonical source must be correct first). | medium | ready, blocked (NZML-093) | small | false |
| NZML-073 | GSTC cross-ref corruption audit — 605/1487 flagged. Triage per act POST-Pathfinder-1a (not inside 1a scope; VAT-only portion is 5.2% already clean). | medium | blocked (post-1a) | medium | partial |
| NZML-063b | Fresh IR re-scrape — DONE for Arbitration + Bankruptcy IR. **Move to ARCHIVE.** | — | done | — | — |
| NZML-064 | Historical-codes status model — infra shipped; 1931 Code publication is NZML-064b (owner-gated, parked). | low | parked | — | — |
| NZML-062 | 11 empty-AR articles (sa-excise-ir, VAT IR Art 32) — EN-only ZATCA amendments source. Hand-reconstruct AR OR add "AR counterpart pending" badge. **Not in 1a scope.** | low | todo | small | true |
| NZML-046 | Cross-agency unification (Labor↔HRSD, VAT↔ZATCA IR, CIT↔ZATCA circulars) — Qanoniah selling point. **Blocked by tax queue post-checkpoint.** | medium | blocked (post-1a) | large | partial |
| NZML-048 | Companies Law M/132 — second BOE act. **Blocked by Labor GSC gate AND v2 checkpoint.** | medium | blocked (GSC + 1a) | medium | true |
| NZML-049 | Delegation links parser (تحدد اللائحة / يحدد النظام cross-refs). **Not in 1a scope.** | low | todo | medium | true |
| NZML-050 | Point-in-time text viewer / diff — **superseded by v2 PIT plan**. | — | superseded | — | — |
| NZML-054 | OCR + EN summary on decree galleries — **blocked by Labor GSC gate**; separate from v2 PIT (v2 uses vision on Umm Al-Qura issues, not decree galleries). | medium | blocked (GSC gate) | medium | true |
| NZML-056 | Click tracking on "View gazette scan" / "boe viewer" — Labor GSC gate dependency. | low | blocked (GSC gate) | tiny | true |
| NZML-065 b.5b | IndexNow + KPI probe — IndexNow ownership MOVES to NZML-089 (v2 AI-cite layer). KPI probe remains here. | low | todo | small | true |
| NZML-009 | Multi-URL tripwire (BOE/ZATCA/GSTC/MISA/HRSD daily cron). Owner has NZML-091 ritual as the PIT-specific equivalent; this one covers content changes outside PIT corpus. | low | todo | small | true |
| NZML-020 | Decisions landing — client-side year + substring filter (>400 count). | low | todo | small | true |
| NZML-022 | Custom 404 page. | low | todo | tiny | true |
| NZML-006 | naliev.com 301 (owner) — **CLOSED 2026-12-23**: target content `/studies/sa-tax/` deleted entirely (julymarc.github.io commit `7c6f559`, -1598 files). No redirect needed; old pages 404; canonical pointed to nizamlex. | — | done 2026-12-23 | — | — |
| NZML-034 | GSC Request Indexing. **Postponed by the owner 2026-12-24: only after PIT is done for all acts.** Do not remind | low | blocked (all acts) | tiny | false |
| NZML-055 | OCI PAYG (owner) — **now in NZML-078 bundle; non-skippable**. | critical | todo (owner) | tiny | false |

## Ideas (owner 2026-12-22, not scheduled)

- **NZML-057** — Article TOC summaries. Fable+Neon verdict: BUILD pilot
  (Labor+VAT, ≤50 chars, hash-coupled). Post-1a.
- **NZML-058** — Legal-entity syntax highlighting — KILLED.
- **NZML-059** — Agent-ergonomic static layer — ADOPTED, shipped as b.1-b.4
  of NZML-065. Remainder (b.5b IndexNow) moved into NZML-089.
- **NZML-060** — Legal calculators — DEFERRED/near-KILLED (M/38 risk).
- **NZML-064b** — Publish 1931 Commercial Code under /sa/historical-codes/
  with NotInForce model — owner-gated, parked.

## Still-active workstreams

- **NZML-038 Labor Law pilot** — AR + EN live on `/sa/labor/`. Awaits
  NZML-034 (in NZML-078) and 60-90 day GSC gate. Parallel to v2 PIT work;
  not blocking.

## Do NOT do without a new signal

- Selling, partners and commissions, pilots, pricing, mada/WhatsApp, MCP server, REST API, webhooks (Fable + Neon 2026-12-25,
  `~/reports/nizamlex-gtm-ideas-review-2026-12-25/`). Needed first: all acts done and indexing open, NZML-092 passed or
  inbound requests from practitioners, KSA legal audit (incl. Commercial Transactions Law, reported in force from May 2027),
  a paid product beyond the free pages. Then the first step is 5-10 letters asking practitioners to check accuracy, not a pitch.
- Multilingual FR/DE/RU/ES acts.
- Fresh vision OCR pipeline for text-layer acts (sa-tax-ref AR is clean).
- BibTeX / APA cite variants.
- Weekly CF Analytics ritual.
- Expand BOE scraping to the other 14 acts (Commercial Court 210 etc.) —
  overreach per Neon until Labor pilot shows GSC traction AND v2
  checkpoint says-go.
- vat.qa strategic re-review — parked until nizamlex pivot settles.
- Full 543 GSTC decision binding inside Pathfinder 1a (pilot of 30-50
  only; full set is post-checkpoint).
- PDPL Pathfinder #2 (full G1-G6) — dropped; replaced by NZML-047 sync.
