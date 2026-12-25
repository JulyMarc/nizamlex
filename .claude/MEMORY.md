# MEMORY — nizamlex.com

**2026-12-25:** Live deploy `24d23236`: VAT Law Art 49 (old text) corrected and re-signed, notes to Art 49 and VAT IR Art 10. NZML-106 (Income Tax Law) done in code, **not deployed: waits for the owner's word**. Current ZATCA text of that law: `data/raw/zatca/cit_law_zatca_ar.pdf` (October 2024); the GSTC copy of 2019 is out of date. Waiting for the owner: deploy of 106, RETT wording, a note on the numbering of GCC Agreement Arts 76-79 (`docs/gazette-gaps-results-2026-12-25.md`). Gazette issues are fetched from ncar.gov.sa/um-elqura through the Jeddah VM into `data/raw/uqn_issues/` (gitignored). Next: 100, 096, then 108-110.

**Status (2026-12-24 night, NZML-081 code-complete after post-impl review):**
Code HEAD = `bd524cf` on main (pushed). Prod = `0588ac5`, deployed as
`2ad9cc40.nizamlex.pages.dev` on 2026-12-24.

**Foundation phase DONE + hardened** (NZML-075 + 076 + 077 + 078 + 079 +
080 + 082). **NZML-081 code-complete** (v2 design `b630c2d` +
step 1 `8959335` + steps 2-7 `3f60f21` + post-impl critical fixes
`76b171c`). Earlier "DONE" claim after 3f60f21 was premature — Fable
+ Neon post-impl review found 5 convergent critical + 1 unique
critical + 3 convergent high bugs that would have broken the first
real VAT M/113 session. Those are now closed in 76b171c.

**NZML-081 post-impl fixes (commit 76b171c)**:
- CN1 canonicalise_body_ar idempotence (NFKC → strip → NFKC → line-norm)
- C1 pre-write validator + predecessor effective_to closure
- C2 reject/skip filter + ledger replay restores state across restarts
- C3 drop event.target_redaction_id dependency; staging indexed by source_amendment_event_ids
- C4 proposed_redaction_sha256 TOCTOU
- C5 §7.3 inv 5 predecessor-unsigned block
- H1 journal atomicity (ledger byte-size in journal, truncate on pre-crash)
- H2 deferred-commit visibility (failed_commits in state, UI red chip, "Queued" toast)
- H3 sig_recipe persistence (back-compat default, verifier dispatch)
- 182 → 199 → 204 tests green. Validator clean.

**NZML-081c med/low batch shipped (commit `a2c6146`):**
all 12 items closed — F8 token redact, F10 keyboard e.code, F11 regex
order, F12 char_pairs diff, N7 build-gate fail-on-corrupt + reverse FK,
N8 lockfile O_EXCL, N10 U+2028/U+2029 strip, N11 socket timeout, N12
adjudications allOf gaps, N13 fsync_dir, N14 compare_digest bytes +
URL token strip. +3 regression tests. **218/218 green.**

**NZML-083 registry shipped (commit `5c8507f`), UQN leg open:** three
instruments (M/113, M/52, A/638); M/26 excluded. M/113 commences 2018-01-01,
not 2017-07-29. Calendar rows and fixtures corrected in `e79fa20`. **227/227 green.**

**Site fix live (NZML-094):** M/26 notice → M/52 + A/638; neutral text on 14 acts.

**Short path for VAT (owner 2026-12-24, plan v2 top section):** VAT Law = 55
versions from the saved BOE page, no gazette OCR. NZML-084a, 086, 095, 099 done
2026-12-24, **live**. Data fix: `src/parse/apply_vat_law_corrections.py`;
versions: `src/pit/build_vat_law.py` (never rewrites signed records, stops on drift). NZML-085b gate CLEAR
(`scripts/presign_gate.py`; re-run after any change to versions or recipe). All 55 versions signed
2026-12-24 (NZML-088). NZML-090 (date field, version lists) live, deploy `59e0b223`. NZML-089, 103 (E-Invoicing Regulation) and 104 (GCC Agreement) signed and live, deploy `cab35446`. NZML-102 (E-Invoicing Resolution) and NZML-105 (easy acts) signed (144 versions) and live 2026-12-25, deploy `c8af7627`; the 2022 and 2023 e-invoicing editions re-dated by the Ministry of Justice monthly reports (NZML-107, deploy `56a6f5e8`): texts in `data/texts/`, applied with `src/parse/apply_official_text.py <act>`, versions with `build_single_version_act.py`, `build_excise_law.py`, `build_einvoicing_res.py`. ncar.gov.sa and laws.boe.gov.sa open only from the Jeddah VM (one-off opens allowed by the owner); ncar cards list the gazette issue, amendments and a scan of the original. NZML-098 (VAT IR): dated pairs and old editions saved, versions not built yet (see BACKLOG). Then NZML-106 (rest of the Income Tax Law); plan `docs/pit-vat-group-plan-2026-12-24.md`. Session brief: `docs/session-prompt-nzml-102.md`. uqn.gov.sa: open a page only when the owner names it.
Owner decisions 2026-12-24: the text of A/638 is not needed; BOE alone is enough for earlier texts if we can link to it;
no GSC/IndexNow indexing until PIT covers all acts. Order after the VAT Law: GCC, e-invoicing, then VAT IR.
Smoke tests share one fixture folder: never run their shards in the same checkout.
E-invoicing: Regulation never amended as far as found; the Resolution text is the May 2023 version (Decision 63631).
**NZML-097 live (`fe5e2c3`, deploy `c4fa67a9`):** VAT IR follows the ZATCA tenth edition (April 2025), AR + EN;
Fable and Neon approved. Amendment extracts are hidden until NZML-098 dates and verifies them.
Rebuild data: `src/parse/apply_vat_ir_tenth_edition.py` (English in `data/translations/`, tracked).
Do not use `vat_ir_ar_proof_ed10.json`: the transcription drops lines and has wrong figures.

**NZML-087a shipped (commit `37ac65a`):** `data/pit/act_prefix_map.json` +
validator check active. `VA-` is a forum, not a tax (27 of 100 are RETT/excise);
`V-246688-2024` is RETT despite its ID. Chamber prefixes audited on 2020-2021
only; 2025-2026 chambers also issue RETT. 223/223 green.

**NZML-083a shipped (commit `3f1a4d1`):**
Hijri→Gregorian precondition file + hijri.py lookup + validator hard
gate + effective_from_basis enum. 4-row seed with provenance; 3 flagged
needs_uqn_confirmation for primary-source confirmation during 084.

**Plan rewrite pending** (SUMMARY.md in `~/reports/nizamlex-081-postimpl-review-2026-12-24/`):
- scope correction: 3-4 statutory instruments for M/113, not 25-30
- Hijri calendar (data/calendar/uqn_hijri_gregorian.json) is a hard
  precondition for NZML-083, not a 083 deliverable
- vertical-slice ONE instrument (A/638, 5%→15%) end-to-end first
- NZML-085b pre-sign recipe-freeze gate on real staging proposals
- NZML-087a prefix map parallel with 083 (not Phase 2) — done
- NZML-086 G2 convergence in-loop per instrument, not at the end
- Dual-engine OCR arbitration rule + 10-page gold benchmark
- Pathfinder 1a DONE criterion + stratified NZML-092 (not 5-query)
- Realistic timeline reset: 12-16 wk (mar-apr 2027), not 8-10 wk;
  first-instrument vertical slice in 2-3 wk

**NZML-081 final deliverables** (all live on main):
- `src/pit/signing.py` + validator extension — crypto fundament (step 1,
  commit 8959335): canonicalise_body_ar (NFKC + Tatweel/BOM/ZWSP/bidi),
  canonicalise_body_en (NFC), compute_signature, verify_signature,
  RECIPE_VERSION="nizamlex-redaction-v1", strict timestamp regex on
  signed_at/verified_at, live verify_signature on every signed redaction.
- `data/pit/schema/adjudications.schema.json` + fixture
  `adjudications.example.jsonl` covering all record_types
  (amendment_event_verify, redaction_sign, event_reject, revocation, skip).
- `scripts/review_server.py` (~720 LOC) — ThreadingHTTPServer + per-
  session CSRF token + Host-header check + threading.Lock + write-ahead
  journal (§3.3 + §3.4 reconciliation) + deferred-commit manager (3-s
  undo) + N:1 events→redaction signing trigger. Server-side SequenceMatcher
  diff (autojunk=False) with two-layer normalise-match/render-original.
  Routes: GET / /api/state /api/next /api/event/{id} · POST /api/adjudicate
  /api/undo /api/shutdown.
- `scripts/review_amendment.html` (~300 lines) — vanilla JS, dark two-pane,
  A/R/N/U/? bindings (Space intentionally unbound, F11 trap), highlight
  regex overlay (digits/dates/%/decree/repeal verbs).
- `tests/independent_verifier.py` — separately-written sha256 verifier
  that does NOT import src/pit/signing.py; used by smoke scenario 4
  (tampering detection). Cross-validates all 3 fixture signatures.
- `tests/test_g6_smoke.py` — 9 §9 scenarios (happy-approve, happy-reject,
  idempotency, tampering, predecessor-signed, concurrent-POST, N:1 signing,
  crash-recovery, Arabic-normalisation idempotence) + revocation CLI smoke
  + build-gate smoke + diff-sanity = 12 tests. Fixtures under
  `tests/fixtures/g6_synth/` (setUp/tearDown handles cleanup).
- `scripts/revoke_adjudication.py` — §13 CLI; clears signature, demotes
  coverage_status, optional --unverify-events, appends `record_type:
  revocation` ledger entry referencing target_sha256_signed +
  target_adjudication_id; post-write validator pass.
- `src/render/pit_viewer.py::pit_build_gate()` — §11.3 build-time gate.
  Iterates every `coverage_status: verified` redaction; verify_signature
  recomputation + source_amendment_event FK + ledger-vs-redaction sha
  drift check; **exit code 7** on any failure (deploy-blocking).
- **182 → 194 tests green** (+10 §9 smoke +1 revocation +1 build-gate).

**NZML-081 round-7 triangulation** (2026-12-24 afternoon):
- Fable (claude-fable-5) — 18 findings, $2.46, focus: UX/keyboard/diff/stdlib
- Neon (gemini-4-neon-high) — 13 findings, ~$7 est, focus: architecture/scale/crypto/integration
- Zero overlap between prompts; **7 convergent critical/high findings**:
  effective_to_gregorian in hash breaks immutability / N:1 events→redaction
  deadlock / NFC vs NFKC Arabic error + timestamp drift + no recipe
  versioning / 3-file write torn commit / adjudications.yaml brittle →
  JSONL / CSRF drive-by signing via localhost / /api/next ordering
- Total cost ~$10 of $20 budget. v2 doc 405→721 lines addresses all 31
  findings. No further review before impl.
- Review artefacts: `~/reports/nizamlex-g6-tool-design-review-2026-12-24/`
  (prompt-fable.md 505 · prompt-neon.md 568 · fable.md 101 · neon.md 82 ·
  SUMMARY.md with convergence/divergence/verdicts)

**Key v2 design decisions** (owner-confirmed):
- body_en OUT of sha256_signed (future additive sha256_en_signed)
- Single JSONL ledger file v1 with polymorphic envelope (not sharded;
  shard eval at >10k entries)
- NFKC at write-time + strip Tatweel/BOM/ZWSP/bidi (NOT NFC); hash
  verbatim bytes
- Deferred-commit + 3s undo toast (NOT 1-sec confirm dialog)
- SequenceMatcher(autojunk=False) + two-layer normalise-match/render-
  original + char-level second pass (NOT CAMeL Tools)
- Revocation CLI + acts.json pit_render_mode toggle included in v1 scope
- Space key UNBOUND (rebound to N); browser-hostile scroll+click trap

- **NZML-079 refactor** — build.py 3885→659 lines, 7 target modules
  (core 1900 / decisions 389 / phase1_vat 350 / phase2a 492 /
  boe_consolidated 424 / pit_viewer stub 36 / router stub 29). Byte-
  identical verified at every step (9036 sha256 diff = 0). 41/41
  tests stayed green. Commits 27c1973, 0f64454, 1f31c38, 336456e.
- **NZML-080 schema v2** — data/pit/ + 7 JSON Schemas + 7 fixtures +
  pure-Python validator + 58 unit tests. Enforces 22 invariants;
  3 explicitly deferred to OUTSIDE validator (git immutability hook,
  decision prefix map at NZML-087p, instrument↔redaction warn gap).
  **Three review rounds**: self-audit (3 gaps), Fable round-6 ($3.60,
  11 fixes — implementation detail), Neon round-6 ($~8, 11 fixes —
  architectural + production + scale). Zero overlap between Fable &
  Neon findings. Total 25 fixes committed. Commits 3a7c951 →
  3673f78 (self-audit) → 38c0d41 (Fable round-6) → d940dee (Neon
  round-6 C1-C2 + H1-H5).
- **NZML-082 body_en policy** — docs/body-en-policy.md Option C + 3
  provisos (latest-EN provenance, is_landmark_en instrument flag,
  UI-asymmetry banner). Schema enforces proviso 1 (body_en + verified
  requires body_en_source non-null). Commit 27c1973.
- **NZML-078 owner-queue** — 4/4 closed (OCI PAYG, GSC Request Indexing,
  naliev 301 closed-by-deletion, cf-write R2 scope + service enabled).

**Validator surface (22 invariants, pure-Python, zero jsonschema dep)**:
required fields per entity + enum values + ID uniqueness + monotonic
effective_from + no gap/overlap + transitional_note coupling + body_ar
coverage_status conditional + en_delta_summary for null body_en +
procedural discipline + low-confidence → act_only + A/638 → royal_order
+ pending_1b requires target_instrument + resolved+substantive+period
requires redactions + sha256_signed coupling + redaction_id composition
+ binding redaction prefix match + target_act matches provision prefix
+ disputed_period_end >= start + provision_id prefix matches act_id +
predecessor != successor + is_landmark_en requires reason + act_id in
canonical registry + FK amendment_events→instruments + binding redaction
FK + binding/redaction interval overlap + signed redactions can't cite
unverified events + الفقرة guard only on enacting clause.

**Canonical act registry**: `data/pit/acts.json` — 13 acts with
canonical_id + legacy_ids. Resolves silent `sa-vat-law-m113` vs
`sa-vat-law` drift between production code and PIT schemas.
`_resolve_act_id()` helper normalizes both forms.

**Known safe limitations** (documented OUTSIDE validator):
- Signed-redaction immutability: git commit-hook work (planned, not
  implemented; enforced by convention until hook ships).
- Act-resolution from decision_id prefix: data-driven map at NZML-087p.
- Instrument-effects↔redaction cross-check: warn-level deferred until
  real data populates.

**PIT Pivot v2 plan committed** after Fable round-5 critique (round-4
Fable aborted at 2-line IOU; Neon round-4 full 247-line architectural
review stood). v2 doc: `docs/pit-pivot-master-plan-v2-2026-12-23.md` —
508 lines. BACKLOG.md rewritten to NZML-075..093 + reconciled existing
tasks. Headline change: PDPL Pathfinder #2 **dropped**; replaced by
`small`-effort NZML-047 SDAIA sync in Phase 1. Full 543 GSTC binding
descoped to 30-50-decision pilot (NZML-087p); full set is post-checkpoint.
Instruments GLOBAL with `effects[]` (not per-act — M/113 itself amends
CIT Art 67). kind enum extended for A/638 (Royal Order for 5%→15%).
Checkpoint NZML-092 has explicit no-go branch: stop backfill, keep
consolidated+decisions moat.

**Reviews this session**:
- `~/reports/nizamlex-pit-pivot-review-2026-12-23/{prompt,neon,fable}.md`
  (round-4: Neon full, Fable IOU)
- `~/reports/nizamlex-pit-pivot-review-round5-2026-12-23/{prompt,REVIEW,fable-raw}.json`
  (round-5: Fable 25KB repo-grounded, 10 structural deltas, $3.93)

**Realistic 1a timeline** (Fable round-5): 8-10 weeks to mid/late-Feb
2027 with NZML-087p pilot scope; 12-16 weeks if full 543 binding kept
inside Phase 2.

**Prior session state (PIT pivot v1 context)**: Wave 0 shipped
(NZML-068 — unified _article_history_html, repeal-popup classifier,
Income Tax 81/81, article-sequence gate). 41/41 tests green. Wave 1
superseded by PIT pivot — NZML-072 (BOE popup grafting for CIT Arts
44-55) kept as display layer AFTER NZML-093 fixes canonical source.

**Status (2026-12-23 end of day):** LIVE at https://nizamlex.com,
latest deploy `a9421c43.nizamlex.pages.dev`, commit `d3c48a4`, 16
successful releases today. ALL 5 BOE Laws now bilingual AR + EN on
prod — Labor M/51 (243, Haiku NZML-043c), PDPL M/19 (43, SDAIA OTD),
Arbitration M/34 (58, Haiku NZML-067), Bankruptcy M/50 (231, Haiku
NZML-067), Commercial Courts M/93 (94, Haiku NZML-067) — PLUS 2 IRs
also bilingual: Arbitration IR (19, NZML-063b) + Bankruptcy IR
(98, NZML-063b). Plus 53-art VAT Law M/113 + 22 Phase 2A acts +
543 verified GSTC decisions. Historical-codes status model (NZML-064)
registered as infra; 1931 Code sits in `historical_codes:` section
awaiting owner publication decision (NZML-064b).

**Day's shipped stack (owner-approved sequence c → a → b-059):**
- **NZML-061 ingest sanity gate** — fail-closed on registry, wired into
  release.py before build, 25/25 tests green.
- **(c) NZML-053 citation gate CLOSED** — operative clause corrected
  from (wrong) M/41 Art 7 to **M/169 Art 4 ¶2** (M/41 was repealed in
  2026 by Royal Decree M/169 of 14/08/1447 AH; within M/41 the exclusion
  was Art 4/1, not Art 7). SSOT entry in `data/acts_registry.yaml
  .references.copyright_exception_official_texts` carries verbatim AR
  text + SHA-256 + Umm Al-Qura primary-source URL. Policy doc renamed
  to `docs/decision-policy-m169.md`. 4 hardcoded M/41 strings in
  build.py patched. CLAUDE.md gate block closed.
- **(a) NZML-063 re-scrape DONE** — three real Laws live via Jeddah VM:
  Arbitration M/34 (58 arts, GUID `5535039e-...`), Bankruptcy M/50
  (231 arts, GUID `68204119-...`), Commercial Courts M/93 (94 arts,
  GUID `38334008-...`). Alt-GUIDs for Arbitration & Bankruptcy were the
  second hits in Wave 2 search that the first-hit-wins scraper ignored;
  M/93's real GUID was found via Google (Wave 2 query returned only the
  1931 code). Parser `parse_boe_popups.py` title_ar fixed to the 2020
  plural form. Registry `planned:` section now empty.
- **(b) NZML-059 static agent layer, PARTIAL:**
  - b.1 crawler reachability audit: robots.txt already allows all major
    AI bots (GPTBot, OAI-SearchBot, ClaudeBot, PerplexityBot,
    Google-Extended, Applebot, DuckAssistBot, etc.). No change needed.
    CF Bot Fight Mode state not re-checked this session.
  - b.2 corrections feed: `/updates/` expanded from 1-line launch stub
    into a 7-entry reverse-chronological log, bilingual EN+AR,
    including the full 2026-12-23 incident+restore write-up.
  - b.3 JSON-LD Legislation fixes: `legislationJurisdiction` upgraded
    from bare "SA" to a Country object, added `legislationLegalForce:
    InForce`, renamed `publisher` → `sdPublisher` across all page
    types. Still TODO in b.3: `isBasedOn` → pinned BOE viewer URL,
    `@id` canonical, Hijri-including identifier, DigitalDocument for
    decision pages.
  - **Deferred: b.4 sibling `.json`/`.md` twins + llms.txt rewrite,
    b.5 IndexNow + CF 20k file-ceiling check in release.py.**

## 2026-12-23 INCIDENT — 3 Wave 2 mislabels (NZML-INC1)

Wave 2 scraper (2026-12-22 commit `5280144`) trusted boe.gov.sa search
first-hit as act identity. Hit 3 wrong acts under wrong royal-decree labels:
- "Arbitration Law M/34 (2012)" → actually Arbitration IR (19 arts; real
  M/34 = 58).
- "Commercial Court Law M/93 (2020)" → actually the 1931 Ottoman-era
  Commercial Code (633 arts, largely repealed; real M/93 = ~69).
- "Bankruptcy Law M/50 (2018)" → actually Bankruptcy IR (98 arts; real
  M/50 = 231). Discovered during NZML-047 OTD prep when the Bankruptcy
  EN PDF had 231 arts vs our 98.

~24h on prod with false `schema.org/Legislation` JSON-LD. Two sequential
**surgical C** unpublishes same day (Fable+Neon review, option C over
A/B/D). Raw + extracted quarantined as `arbitration-ir/`,
`commercial-code-1931/`, `bankruptcy-ir/`. 652 + 141 article URLs + 3
group landings + 8 Royal Decree galleries removed. Homepage shows all
three as disabled "Under re-scrape with sanity gate" placeholders.

**Root cause**: scraper picked boe search hit #0 without preamble
verification. First-pass audit missed Bankruptcy because narrow
IR_HALLMARK_OPENINGS list (only `لأغراض تطبيق النظام`-style) didn't
match its `يكون للألفاظ ... في هذه اللائحة` opening.

**Postmortem**: `docs/incident-2026-12-23-boe-mislabel.md`.
**Prevention (NZML-061, shipped 2026-12-23 same day — owner override of
Fable+Neon "sleep on it" rec after surgical-C's stabilised prod)**:
`data/acts_registry.yaml` (schema v1: 2 in_force + 3 quarantined + 3
planned, each with royal_decree, hijri_year, ar/en name hints,
expected_article_count ± tolerance, pinned boe_viewer_guid, external
oracles). `src/validate/ingest_sanity.py` fail-closed loader with a
preamble inferrer (law / ir / historical) combining broadened IR
openings, closing-clause hallmarks, Art 1 cross-RD guard, and archaic
pre-1953 markers; also cross-checks `build.py` BOE_ACTS ↔ registry so
no quarantined/planned id can leak into publish. Wired into
`scripts/release.py` BEFORE build (new exit code 5, no `--skip` flag
by design). `tests/test_ingest_sanity.py` 16/16 green including 5
synthesised failure modes (RD swap, forbidden title substring, count
drift, Art 1 citing different parent decree, archaic marker). The 30s
human `verified: true` sign-off step from the original spec is
deferred to a follow-up (NZML-065 if needed) — the structural fail-
closed gate covers the 2026-12-23 failure mode by itself, and a
human-signature step adds friction without extra coverage until the
next IR mislabel variant appears.
**Deviation logged**: `docs/DEVIATIONS.md`.
**Audit script**: `scripts/audit_corpus_mislabel.py` (broadened after
P0-2). Re-run on 18 remaining acts: **0 mislabel**. Benign finds:
sa-cit-law gaps 44-55 (repealed natural-gas tax), Labor gaps 240/242
(renumbered), 11 empty-AR articles in sa-excise-ir + VAT IR 32
(EN-only ZATCA amendment PDFs — NZML-062).

## Reviews from 2026-12-23 session

- **P0 mislabel review** (3 acts): `~/reports/nizamlex-p0-mislabel-2026-12-22/`
  fable.md + neon.md. Both: surgical C.
- **Sequencing review** (NZML-061 today vs tomorrow + OTD parallel vs after):
  `~/reports/nizamlex-sequencing-2026-12-23/` fable.md + neon.md.
  Both: gate B tomorrow. Fable X / Neon Y on OTD — went with X (OTD
  produces gate oracle inputs, not downstream).
- **Ideas review** (NZML-057..060): `~/reports/nizamlex-ideas-review-2026-12-22/`
  fable.md + neon.md. Verdict: 057 BUILD pilot (Labor+VAT, ≤50 ch
  catchlines, hash-coupled), 058 KILL, 059 BUILD static-only slice
  (HTML provenance + JSON-LD + `/llms.txt` + static `.json`/`.md`
  twins; no MCP, no `?format=json`), 060 DEFER (Fable) / KILL (Neon).
  Open for owner to pick direction after P0 settles.


## STRATEGIC PIVOT 2026-12-22 — Path 1 (Fable supply-chain reframe)
Discovered 2026-12-21 via Oracle Jeddah Free Tier VM (NZML-041, Always Free x86 Micro
on `me-jeddah-1`, geo-verified SA via ipinfo.io): `laws.boe.gov.sa` is a full-fledged
public KSA legal portal — 538+ acts, 6 languages, per-article amendment tracking
(`مادة معدلة`/`ملغية` popups with decree + Hijri effectiveness date + full
amendment text + PDF link), historical editions (`الإصدارات`), full-text search
with filters, status pills (ساري/لاغي), 8M+ views on Labor Law. Geo-blocked from
non-KSA IPs (karab Europe gets TCP timeout, zero Wayback), hence invisible in our
SERP competition — Fable's reframe: **this is a supply-chain change, not a demand-side
threat**. Our SERP competitors are stale Mondaq/Lexology/WIPO 2005 PDFs, not boe.

**Path 1 committed (owner 2026-12-22):** nizamlex pivots to 10-15 priority commercial/
tax acts fed from boe via Jeddah VM + decisions corpus as unique moat + current
consolidated EN layer for foreign-business audience. Decisions = moat (not in boe).
Phase 2B/3 original roadmaps **cancelled** (NZML-015, NZML-016). Labor pilot
(NZML-038) reframed to pull from boe URL, blocker now NZML-043 (ingestion pipeline).

**Fable+Neon triangulation reports** (all 2026-12-21 dir timestamps):
`~/reports/nizamlex-rethink-2026-12-21/` (the pivot decision review),
`-versioning-2026-12-21/`, `-labor-source-2026-12-21/`, `-expansion-2026-12-21/`,
`-nontax-demand-2026-12-21/sa-demand.csv`.

**Google Ads non-KSA EN demand (US+GB+IN+DE+AE)**: saudi labor law 720/mo, saudi
income tax 720, saudi employment contract 480, saudi vat law 50, saudi companies
law 50, decisions/PDPL/enforcement = 0. Confirms Fable thesis: Labor + Income Tax
= the draw; decisions = value-add after landing, not SEO entry.

**Shipped afternoon of 2026-12-22 (post-pivot):**
- NZML-039 closed: Fable QA (77 samples, 49% MAJOR) + Fable retranslate 38
  MAJOR ($23.14) + redeploy — real MAJOR issues (Hijri month conversions,
  AM/PM flips, GAZT→ZATCA confusion, hallucinations). Owner chose Path C
  (fix sample MAJORs, publish, stop re-QA); loop would never converge on
  49% rate within sane budget.
- Second boe recon from Jeddah VM found: 4/6 boe languages are 12986-byte
  Error 500 pages (only AR real + EN abstract-only); historical editions
  `الإصدارات` tab is a label without data; amendment popups per article
  are genuinely real (106 articles / 65 Royal Decree PDFs for Labor Law).
- Neon web-research correction: official EN translations DO exist as
  scattered PDFs from boe's Official Translation Department (OTD) +
  ministry mirrors. Resolution No. 483 (1445-06-20) mandates BOE to
  translate existing laws to EN by Jan 2026. Fable+Neon triangulated
  value stack: cross-refs + decisions corpus > OTD-fed EN > point-in-time.
- NZML-043a shipped (commit `617f149`): `src/parse/parse_boe_popups.py`
  parses boe LawDetails HTML → {act, articles, amendments} JSON.
  Labor Law baseline: 243/245 articles parsed, 124 amendments, 95
  decrees extracted.
- NZML-043b shipped (commit `e77f2dc`, deploy `fe1877b6`): Labor Law live
  at /sa/labor/ (new group) + /sa/labor/law/ (single-page) + 243 per-
  article permalinks. Status pills (amended/revoked/current), sticky nav
  with amendment dots, inline amendment timelines with Source PDF links
  back to boe. 2409 HTML pages total (was 1919, +486 from Labor).
- NZML-043c running: Haiku MT batch 241 Labor articles → EN body.
  Projected $5-6, ~15 min. Watcher `bujrohxz8` on `logs/mt_labor-*.log`.
- NZML-044 dropped: 3 "empty" boe acts (VAT IR, Excise, GCC VAT) aren't
  on boe at all — they're ZATCA or multilateral, and we already have
  VAT Law + GCC VAT via sa-tax-ref.

**Outstanding (visible in BACKLOG):**
- NZML-043d: homepage group tile for Labor (code edit staged, awaits
  MT batch completion so the tile links to populated EN pages).
- OTD PDF ingestion (post-043 follow-up, not yet task-captured): fetch
  Labor Law official OTD EN PDF from hrsd.gov.sa/misa.gov.sa, use as
  canonical EN base, keep Haiku delta only for post-OTD amendments.

**Owner-queue:** NZML-006 (naliev.com 301), NZML-034 (GSC request-indexing),
NZML-010 (revoke old vatqa token).

## Phase (legacy — kept for context)
Phase 1 shipped and hardened (`NZML-018`, `NZML-013` complete and live).
Phase 2A shipped 2026-12-21 (`NZML-014`): 7 text-layer acts, 192 articles,
URL hierarchy `/{lang}/sa/{vat,rett,disputes}/{slug}/`. Decisions moved
`/sa/vat/decisions/` → `/sa/disputes/decisions/` with 301 via CF Zone Redirect
Rules (rules 3+4 in ruleset `3159eb7e...`).

## Hosting / architecture
- **Serving**: Cloudflare Pages project `nizamlex` (Direct Upload via
  `scripts/deploy_pages.py` — wrangler-free blake3-hashed client using cf-write).
- **DNS**: `nizamlex.com` and `www.nizamlex.com` are CNAMEs → `nizamlex.pages.dev`,
  both proxied (orange cloud).
- **Caddy block** in `/etc/caddy/Caddyfile` for nizamlex.com is orphaned since
  2026-12-20 (not in DNS path). Decom tracked as NZML-032 (owner root).
  `/var/www/nizamlex.com/` also orphaned. No urgency to remove; harmless.
- **TLS/HSTS**: Universal SSL via CF Pages. HSTS enabled zone-level
  (`/zones/{id}/settings/security_header`) — `max-age=31536000; includeSubDomains; preload`.
- **Cert renewal (karab Caddy)**: moot now that DNS no longer points to karab.

## Zone Redirect Rules (NZML-035, 2026-12-21)
- Ruleset `3159eb7e3ea740b890f49a87463f6a5a`, phase `http_request_dynamic_redirect`.
- Rule 1: `www.nizamlex.com/*` → 301 `https://nizamlex.com/<path>` (preserves query).
- Rule 2: apex `/` → 302 `https://nizamlex.com/en/` (default language).
- CF Pages Direct Upload does not reliably process `_redirects` either (same quirk as `_headers`),
  so Zone rules are authoritative. The `_redirects` file in `site/` is kept as a belt-and-suspenders
  defense but is not relied on.
- cf-write token scope expanded 2026-12-21 with `Zone:Single Redirect:Edit` (UI label; same phase as
  Dynamic URL Redirects at API level). NZML-035 closed.

## Security headers (all 5 live, verified 2026-12-20)
- HSTS — zone-level setting (see above).
- Content-Security-Policy + Permissions-Policy — zone Transform Rules
  ruleset `d8926d803448483a86303adeb6071483`, phase `http_response_headers_transform`.
  CF Pages Direct Upload API serves `_headers` as a static asset instead of
  processing it as config, so Transform Rules is the active mechanism — do not
  rely on `_headers` for header policy on this site.
- CSP allows CF Web Analytics beacon: `script-src 'self' static.cloudflareinsights.com`,
  `connect-src 'self' cloudflareinsights.com static.cloudflareinsights.com`.
- X-Content-Type-Options + Referrer-Policy — CF Pages default response headers.

## Analytics
- **Cloudflare Web Analytics**: enabled 2026-12-20. Beacon token
  `53d750ba97a44411b53c78697f8afdab` (site tag, not a secret), snippet inlined
  in `<head>` by `build.py`. RUM POSTs to `cloudflareinsights.com/cdn-cgi/rum`
  verified via Playwright; 0 CSP violations on live.
- **Google Search Console**: `sc-domain:nizamlex.com` verified via TXT
  `google-site-verification=fkYAbadUIGQa6bxvaS_-cI_AU1w_BiCKP6Q-6gz6kSQ`.
  Service account `vatqa-gsc-reader@gtrendsapi-509219.iam.gserviceaccount.com`
  granted Restricted role. Sitemap submitted (270 URLs, 0 warnings/errors).
  Ad-hoc queries via `scripts/gsc_query.py` (reads `~/.config/vatqa/gsc-key.json`).

## Build & deploy pipeline
- `src/render/build.py` → `site/` (273 HTML, static css/js, favicon,
  sitemap, robots.txt, llms.txt, `_redirects`, `_headers` placeholder).
  Content-hash cache-busting on `/static/*.css`/`*.js`.
- `scripts/deploy_pages.py` → Direct Upload to Pages via cf-write.
- `scripts/smoke.py` → Playwright-based 18-check gate (9 page types ×
  desktop/mobile): overflow, empty containers, broken anchors, title brand,
  clipped text.
- `scripts/release.py` wrapper: build → deploy → smoke → optional TG notify.
  25 s end-to-end measured. `--skip-smoke` triggers TG "unverified" warning.
- Required for any UI/CSS change per project CLAUDE.md UI-discipline rule.

## GSTC decisions policy flip (NZML-037, shipped 2026-12-21)
- **New**: 543 verified GSTC decisions (VAT) live at `/{lang}/sa/disputes/verified-decisions/`
  with full verbatim AR body (median 5.6 KB, max 58 KB).
- Source: `~/projects/sa-tax-ref/data/corpus/gstc/verified_vat_decisions.jsonl`
  (VERIFIED_OFFICIAL, PDPL-redacted at source via `sa_tax_ref.pdpl_redactor`;
  mean redactions 0, max 1 across 543). Transformed to nizamlex format by
  `src/parse/enrich_verified_decisions.py` → `data/extracted/gstc-verified-decisions.json`.
- Each page carries attribution (Source link, SHA256, decision number, date),
  tag pills, EN short summary + explicit "unofficial machine translation not
  yet published" notice, appellate principle (AR verbatim with accent border),
  decision text (AR verbatim), and policy-rollback footer.
- Old 154 truncated-summary decisions kept at `/{lang}/sa/disputes/decisions/`
  (labelled "abstracts (older)"); not deleted. The disputes group landing links
  both — "Verified decisions (full text) · 543" and "Abstracts (older) · 154".
- Policy basis: `docs/decision-policy-m41.md` (KSA Copyright Law M/41
  exclusion for administrative-committee decisions; exact article number not
  independently re-verified online — Fable gate). Rollback triggers codified
  in root `CLAUDE.md`.
- EN full-text MT is NZML-039 (open, needs owner's ~$10-20 API-budget OK via
  Haiku 4.5: 543 decisions × ~5.6 KB AR ≈ 500 K tokens).

## Phase 2A content (shipped 2026-12-21)
- **Pivot**: pdftotext extraction attempted first; comparison vs sa-tax-ref AR
  showed sa-tax-ref is **already clean** for these text-layer acts (proper
  lam-alif, titles, no BiDi mangling — unlike VAT Law M/113 where pypdf
  broke it). Phase 2A uses `src/parse/enrich_phase2a.py` → sa-tax-ref directly;
  pdftotext stays as a validator option (`src/parse/pdftotext_extract.py`).
- 7 acts × 192 articles × 2 langs rendered via `render_phase2a_act_page` and
  `render_phase2a_article_page` in `build.py`. No chapters, no related-decisions
  for these acts (procedural rules don't have decision cross-refs in sa-tax-ref).
- URL hierarchy: `/{lang}/sa/<group>/<slug>/` with 3 groups:
  - `vat`: `law` (Phase 1), `gcc` (79), `einvoicing-reg` (7), `einvoicing-res` (11)
  - `rett`: `law` (20), `ir` (15) — new group landing `/sa/rett/`
  - `disputes`: `gstc-rules` (9), `gstc-committee-rules` (51), `decisions` (154)
    — new group landing `/sa/disputes/`; decisions moved from `/sa/vat/decisions/`
    with 301 via CF Zone Redirect Rules (rules 3 + 4 in ruleset `3159eb7e...`).

## Content pipeline (VAT Law M/113 as shipped)
- AR extracted from ZATCA PDF via vision transcription (each page → PNG → vision
  transcription), verified with automated BiDi linters and `pdftotext` numeric-diff;
  no human legal review. Public About / Updates / `llms.txt` wording updated
  2026-12-20 to remove internal codenames (`Fable`/`Neon`) and inaccurate
  "every article cross-checked" claims.
- EN translations from `~/projects/sa-tax-ref/` enriched data (sa-tax-ref itself
  frozen; nizamlex is the publication target, not authoring).
- Numeric-diff validator (`src/validate/numeric_diff.py`, `NZML-018` closed
  2026-12-20): handles pdftotext lam-alif reversals (`األ`, `الثالثون`),
  strips page footers and ZATCA editorial amendment footnotes, and normalizes
  Arabic thousands separator `٫` (U+066B). Result: **53/53 articles parsed,
  0 flagged (53/53 clean)**.
- BiDi linters (`src/validate/bidi_linters.py`) — 9 rules; 51/53 clean on
  VAT Law; 2 lam-alif false positives on words like «الالتزامات».
- Unit tests (`tests/test_build.py`, `NZML-013` closed 2026-12-20): 9 tests
  covering sitemap URL resolution, canonicals, hreflang, zero placeholder hrefs,
  zero internal codename leaks, `_redirects` syntax, Art 2/3/53 fidelity
  regressions, and numeric-diff validator.
- Fidelity fixes applied 2026-12-20 (caught by `NZML-018` numeric-diff):
  - **Art 2 AR**: restored omitted `الفقرة (2) من` in para 1, fixed `على التوريد ذاته(1)`,
    stripped leaked Chapter 2 heading, un-garbled BiDi footnote.
  - **Art 3 AR**: replaced hallucinated deregistration para 3 (from Art 5) with the
    real registration-certificate para 3 from ZATCA PDF, restored missing final clause
    of para 5(أ), un-garbled BiDi footnote.
  - **Art 53**: footnote previously split from body (`9432b06`); fixed 3 transcription
    errors inside `footnote` (`25771`→`25711`, `1441/04/26`→`1445/04/08`, `26540`→`26040`).
- `_redirects` cleaned 2026-12-20: removed misplaced `naliev.com` rules (those belong
  on `naliev.com`, `NZML-006`) and fixed leading-slash typo `/www.nizamlex.com/*` →
  `https://www.nizamlex.com/*`. Still track `NZML-035` to enforce `www → apex` via
  CF Zone Redirect Rule since Direct Upload may ignore `_redirects`.

## Decisions log
| Date | Decision | Why |
|---|---|---|
| 2026-12-20 am | Variant A (Caddy on karab, not GH Pages) for first launch | Same pattern as vat.qa; owner permission already in hand |
| 2026-12-20 am | Option 1 (migrate sa-tax-ref content, not re-author) | Content already validated; naliev becomes 301 |
| 2026-12-20 pm | Migrate to CF Pages immediately (reverse am decision) | Fable architecture review called karab-Caddy a category error for static content; owner confirmed migrate-now |
| 2026-12-20 pm | Drop NZML-010 (weekly CF analytics report) | Fable: ritual on zero traffic; GSC manual check sufficient |
| 2026-12-20 pm | Drop NZML-019 (BibTeX/APA cite variants) | Legal readers don't cite BibTeX; plain-text + copy is enough |
| 2026-12-20 pm | Transform Rules instead of `_headers` for CSP + Permissions-Policy | CF Pages Direct Upload doesn't process `_headers`; owner expanded cf-write with Zone:Transform Rules:Edit |

## Hard constraints (do not violate without owner re-approval)
- Not legal/tax advice. KSA Law of Legal Profession.
- Not affiliated with any gov body (disclaimer on every page).
- No PII capture; read-only reference.
- No automated republishing of GSTC decision full text beyond fair-use
  citation + direct source link.
- Deploy only from interactive session; cron never deploys.
- Any UI/CSS change needs `scripts/smoke.py` pass + screenshots reviewed
  before declaring done (CLAUDE.md UI-discipline section).
- Grep-on-HTML is not visual verification.

## Cross-project links
- Authoring repo: `~/projects/sa-tax-ref/` (frozen; nizamlex consumes enriched
  data from there, does not write back).
- Pattern reference: `~/research/qatar-vat/` (vat.qa — original Caddy pattern;
  nizamlex has diverged to Pages).
- Reports:
  - `~/reports/nizamlex-architecture-review-2026-12-20/` (Fable, migrate-to-Pages)
  - `~/reports/nizamlex-ux-review-2026-12-20/` (Fable, UX feedback validation)
  - `~/reports/nizamlex-backlog-review-2026-12-20/` (Fable, backlog priorities)
  - `~/reports/nizamlex-week1-fable-2026-12-20/` (Fable, week-1 artefact review)
- Owner queue pointer: `~/.claude/projects/-/memory/OWNER-QUEUE.md`
  section "Nizamlex Week-1 (20.12)".
