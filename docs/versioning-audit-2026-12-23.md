# Versioning audit — nizamlex corpus
_2026-12-23. Owner-flagged ключевой функционал; максимально ответственно._

## Summary (one-line verdict per act)

**Live BOE acts with per-article amendment timeline rendered (NZML-050):**
Labor M/51 · PDPL M/19 · Arbitration M/34 + IR · Bankruptcy M/50 + IR ·
Commercial Courts M/93.

**All other acts (VAT, CIT, Excise, RETT, Zakat, E-invoicing, TP, GCC, GSTC
Rules) currently publish consolidated text only — no version history
rendered.** Of these, sa-vat-ir has rich amendment data in a dormant
pipeline (invisible); sa-income-tax-law-boe is fully ready but not wired
into BOE_ACTS yet.

## Full catalog table

Legend: **Amend rendered** = per-article version timeline visible on prod
article pages. **Amend data** = amendment records present in extracted
JSON. **Source** = origin of the body text.

### Group A — BOE acts, amendments rendered

| Act | Code | Arts | Amend data | Amend rendered | Source | Versioning source of truth |
|---|---|---:|---:|:---:|---|---|
| Labor Law | sa-labor-law | 243 | 104 arts / 124 entries | ✓ | BOE popups | BOE viewer `08381293-...` |
| PDPL | sa-pdpl | 43 | 24 arts / 24 entries | ✓ | BOE popups | BOE viewer (no GUID pinned; SDAIA OTD for EN) |
| Arbitration Law M/34 | sa-arbitration-law | 58 | 3 arts / 3 entries | ✓ | BOE popups | BOE viewer `5535039e-...` |
| Arbitration IR | sa-arbitration-ir | 19 | 1 art / 1 entry | ✓ | BOE popups | BOE viewer `12752a60-...` |
| Bankruptcy Law M/50 | sa-bankruptcy-law | 231 | 2 arts / 2 entries | ✓ | BOE popups | BOE viewer `68204119-...` |
| Bankruptcy IR | sa-bankruptcy-ir | 98 | 1 art / 1 entry | ✓ | BOE popups | BOE viewer `a748e485-...` |
| Commercial Courts M/93 | sa-commercial-court-law | 94 | 1 art / 1 entry | ✓ | BOE popups | BOE viewer `38334008-...` |

**Sanity note:** low amendment counts on Arbitration/Bankruptcy/Commercial
Courts are honest — these acts are recent (2012/2018/2020) and have had
few amendments. Labor Law M/51 (2005) has ~20 years of amendment history
→ 124 entries is expected.

### Group B — BOE amendment data present but NOT rendered (easy wins)

| Act | Code | Arts | Amend data | Amend rendered | Why not | Fix |
|---|---|---:|---:|:---:|---|---|
| Income Tax Law M/1 | sa-income-tax-law-boe | 80 | 9 arts / 12 entries | ✗ | Not in BOE_ACTS; 0 body_en | (1) Haiku EN batch ≈ $2 (2) add to BOE_ACTS (3) wire group landing |

### Group C — Rich amendment data in a different shape, NOT rendered (needs adapter)

| Act | Code | Arts | Amend data | Rendered | Current source | Fix |
|---|---|---:|---:|:---:|---|---|
| VAT Implementing Regulation | sa-vat-ir | 82 | 48 arts / 181 entries | ✗ | ZATCA PDF via `inject_vat_ir_amendments.py` (sa-tax-ref origin); shape = `{before_ar, after_ar, text_ar, page_start, page_end, source_note}` | Option 1: adapter fn mapping (before/after) → (decree/effective_date/text_ar) and call `_article_history_html`. Decree + date info is NOT in current records; may need augmenting from ZATCA amendment PDFs. Option 2: fresh BOE re-ingest for sa-vat-ir (needs search + GUID pin) — gets canonical `{decree, date}` shape.  |

### Group D — Phase 1/2A acts with NO amendment data (needs re-ingest or backfill)

ZATCA PDF pipeline exported consolidated text only. BOE likely carries
amendment popups for all of these.

| Act | Code | Arts | Current source | Primary versioning source candidate | Known difficulty |
|---|---|---:|---|---|---|
| VAT Law M/113 | sa-vat-law-m113 | 53 | ZATCA PDF (vision transcribed) | BOE scrape via `نظام ضريبة القيمة المضافة` | Has weak `edition_history` (edition number only, no decrees) |
| Corporate Income Tax Law | sa-cit-law | 69 | ZATCA PDF | sa-income-tax-law-boe above already has this (same act) — **merge, not re-scrape** | Phase 2A `sa-cit-law` vs BOE `sa-income-tax-law-boe` are the SAME legal act — Phase 2A is the ZATCA snapshot, BOE is the amendment-bearing version. Decide which becomes canonical. |
| CIT Implementing Regulation | sa-cit-ir | 75 | ZATCA PDF | BOE search `اللائحة التنفيذية لنظام ضريبة الدخل` | likely available |
| Excise Tax Law | sa-excise-law | 30 | ZATCA PDF | BOE search `نظام الضريبة الانتقائية` | likely available |
| Excise Implementing Regulation | sa-excise-ir | 67 | ZATCA PDF | BOE search | likely available |
| RETT Law | sa-rett-law | 20 | ZATCA PDF | BOE search `نظام ضريبة التصرفات العقارية` | likely available |
| RETT Implementing Regulation | sa-rett-ir | 15 | ZATCA PDF | BOE search | likely available |
| Zakat Decree M/40 | sa-zakat-decree-m40 | 3 | ZATCA PDF | BOE search by RD `م/40` | likely available |
| Zakat Implementing Regulation | sa-zakat-ir | 128 | ZATCA PDF | Ministerial resolution — BOE may or may not have it as separate viewer | medium risk |
| E-Invoicing Regulation | sa-einvoicing-reg | 7 | ZATCA PDF | ZATCA board resolution; BOE unlikely | high risk — may not be on BOE |
| E-Invoicing Resolution | sa-einvoicing-res | 11 | ZATCA PDF | ZATCA | high risk |
| Transfer Pricing Bylaws | sa-tp-bylaws | 27 | ZATCA PDF | ZATCA Governor decision; BOE unlikely | high risk |
| GCC VAT Framework Agreement | gcc-vat-agreement | 79 | ZATCA PDF | **GCC-level multilateral — not amendable by a single state.** Versioning = Gulf Cooperation Council edition. BOE unlikely. | unique — skip, mark "no amendment history by design" |
| GSTC Rules | sa-gstc-rules | 9 | GSTC portal | Directly from gstc.gov.sa (Ministerial decision history) | medium — possible via MOJ laws portal |
| GSTC Committee Rules | sa-gstc-committee-rules | 51 | GSTC portal | gstc.gov.sa or MOJ | medium |

## Three levers for each act

For an act to show per-article version timeline on nizamlex, **three
things must line up**:

1. **Raw body text** — an authoritative AR body per article (we have this
   for all 23 acts today).
2. **Amendment records** — list of `{royal_decree_or_resolution,
   effective_date_hijri, text_ar, source_url, article_affected}`. BOE
   acts provide this via the popup structure. Phase 2A ZATCA PDF pipeline
   doesn't export this.
3. **Render wiring** — the article render function must call
   `_article_history_html(article, act, lang)`. Currently only
   `render_boe_article_page` does; `render_article_page` (VAT Phase 1)
   and `render_phase2a_article_page` do NOT.

**Any act is missing at least one of these three** until all three are
in place.

## Proposed execution plan (per owner approval)

The plan has 5 waves, ordered by cost / risk / payoff:

### Wave 1 — Group B quick win (≈ 1 hour, ≈ $2 Haiku)

**Promote `sa-income-tax-law-boe` to a live act.**
- 80 articles with amendment data already extracted.
- Needs Haiku EN batch (same script as NZML-067).
- Add to BOE_ACTS under group `income-tax` / slug `law`.
- Replaces current Phase 2A sa-cit-law (same act) — Phase 2A becomes a
  fallback snapshot or is retired.

### Wave 2 — Group C VAT IR adapter (≈ 1-2 hours, no cost)

**Render the already-extracted VAT IR 181 amendment entries.**
Two sub-options:
- (A) **Build adapter** mapping `{before_ar, after_ar}` → the
  `_article_history_html` shape. Low-risk because data exists; decree
  + date would be `"unknown / ZATCA inline"` — honest.
- (B) **BOE re-ingest sa-vat-ir** to get canonical
  `{decree, date, viewer_pdf_url}` shape. Higher-fidelity but 30-min
  scrape + parse.

Recommendation: (A) first (ships visible version history fast with the
data we already have), (B) as NZML-068b follow-up to upgrade shape.

### Wave 3 — Group D tax-stack BOE re-ingest (≈ 2-3 hours, ≈ $8-12 Haiku)

**Re-ingest via Jeddah VM, in order of likely BOE availability:**

Order by risk ascending (easier first, as proof of pattern):
1. VAT Law M/113 (`نظام ضريبة القيمة المضافة`) — high confidence it's on BOE
2. VAT IR (`اللائحة التنفيذية لضريبة القيمة المضافة`) — BOE scrape of
   same act handled in Wave 2 or here
3. Excise Law + IR
4. RETT Law + IR
5. Zakat M/40 Decree (search `م/40`) — small act
6. Zakat IR — medium risk (Ministerial resolution; may be absent)
7. CIT IR (CIT Law is Wave 1) — medium risk

### Wave 4 — Group D ZATCA-only acts (NO BOE path)

**E-Invoicing + TP Bylaws + GSTC Rules + GSTC Committee Rules.**

These are ZATCA Governor/Minister decisions or GSTC regulations. BOE's
scope is Royal Decrees + Umm Al-Qura publications; these likely aren't
indexed in BOE. Owner decision needed:

- (A) Accept "no amendment timeline" with a clear per-act disclaimer.
  Render consolidated text + a static note "Amendment history not
  tracked in this version — consult ZATCA / GSTC source".
- (B) Build a manual amendment registry by cross-referencing ZATCA's
  governor-decision index and GSTC's resolution list. Labor-intensive;
  produces authoritative data if done.
- (C) Hybrid — track MAJOR amendments (press release / decision ID) in
  a lightweight `data/amendments/<act>.yaml` file, render through same
  `_article_history_html` adapter.

### Wave 5 — GCC VAT Framework Agreement (special case)

The 2017 GCC VAT Agreement is a multilateral treaty between six Gulf
states. Amendments require a GCC Council decision, not a single state.
**By-design: no per-article amendment timeline.** Add an explicit "GCC
multilateral — see GCC Secretariat for version history" banner on the
act landing.

## Cross-check needed

- **Phase 2A `sa-cit-law` vs BOE `sa-income-tax-law-boe`**: are these
  BOTH the Income Tax Law M/1? If yes — which is canonical? The BOE
  version has amendment data; the Phase 2A version has the ZATCA
  consolidated text. Likely the correct call is: promote BOE as
  canonical (sa-income-tax-law-boe); retire sa-cit-law; migrate any
  decision cross-refs.
- **VAT Law M/113's `edition_history`**: the schema is `{n, effective_from,
  ...}`. Where does this come from? Probably sa-tax-ref ZATCA "edition"
  metadata (ZATCA republishes the law with new edition numbers when
  amendments land). This is a WEAKER signal than BOE popups but is
  consistent — can we augment it with BOE amendment data via re-ingest?
  Likely yes.

## Verification protocol per act (per owner's "responsible + re-checked" ask)

For every act we promote to a version-timeline-rendering state:

1. **Primary source verification** — BOE viewer GUID matches the AR
   title + royal-decree number. Checked via ingest_sanity gate.
2. **Amendment count sanity** — our extracted count vs BOE popup count
   (visible in BOE's `مادة معدلة` filter). Spot-check first 3 articles.
3. **Cross-validation with secondary source** — WIPO Lex, MOJ laws
   portal, or Umm Al-Qura primary. If BOE and secondary disagree on
   amendment count by > 10%, pause + investigate.
4. **Golden test** — one known-amended article from each act becomes
   a unit test fixture; its amendment timeline must render.

## What's needed from the owner now

1. **Wave 1 go/no-go** — promote `sa-income-tax-law-boe`?
2. **Wave 2 strategy** — VAT IR adapter (A) vs BOE re-ingest (B)?
3. **Wave 3 scope** — all 7 tax-stack acts, or just priority ones?
4. **Wave 4 policy** — accept "no timeline" disclaimer, or invest in
   manual amendment registry?

**Before executing any wave**, this plan goes through Fable + Neon
triangulation (consequential-plan gate, per project protocol). Each
wave's per-act procedure gets the ingest sanity gate; each release gets
the build sanity gate. Golden tests get added per act. No silent
promotion.

---

## Review outcome (Fable + Neon, 2026-12-23 late)

Reports: `~/reports/nizamlex-versioning-plan-2026-12-23/{fable,neon}.md`.
Prompt + plan copy there. Executed a physical audit (article-number
diff + raw HTML class inspection) during review to feed hard evidence
back into the convergence.

### Critical factual findings (evidence-verified)

**Income Tax Law M/1 actually has 81 articles** (confirmed: BOE raw HTML
contains `81 article_item divs`; our parser extracts 80, `skipped_unknown
_number: 1`). Phase 2A `sa-cit-law` has 69. The arithmetic that makes
sense of both: **81 total − 12 repealed (Arts 44-55, Chapter 10
Natural-Gas Investment Tax, repealed by M/70 of 1439 AH) = 69**.

- **ZATCA Phase 2A** publishes a post-M/70 consolidated snapshot: Arts
  44-55 absent, 61 present → 69 articles.
- **BOE** shows the pre-M/70 state: Arts 44-55 fully bodied as if live,
  no `revoked-article` CSS class, no `ملغاة` Arabic repeal marker in
  the raw HTML. BOE is **stale on M/70 integration**.
- **Our parser** correctly extracts all 80 of 81 live article_item divs
  from BOE; 1 is a legitimate parsing gap (likely Art 81 "Transitional
  Provisions" with an unusual title form). Not a corpus-wide bug.

**The "BOE scraper silently drops repealed-article markup" hypothesis
(Neon #8) is NOT confirmed by inspection.** BOE doesn't use a
`revoked-article` class or `ملغاة` text on Labor Law M/51 or Income Tax
M/1 raw HTML. What BOE does with repeals is embed the repealing decree
into the article's amendment popup (which our scraper DOES capture).
The scraper's `revoked_articles: 0` across all Group A acts is honest
for BOE — but it conflates "no repeal on BOE" with "no repeal legally".
**The real bug is model-level, not scraper-level**: BOE is not the
source of truth for repeal state; ZATCA + Umm Al-Qura are.

### Reinterpretation of the plan

1. **CIT = M/1** confirmed. Retire `sa-cit-law` (Phase 2A); promote
   `sa-income-tax-law-boe` to canonical. Keep ZATCA PDF snapshot in
   `data/archive/` (Fable) so we retain the post-M/70 consolidation
   view until BOE catches up. Retain repealed Arts 44-55 as
   `legislationLegalForce: NotInForce` addressable stubs so historical
   GSTC tax disputes can still cite them.

2. **Wave 1 first**, but preceded by **Wave 0 prerequisites** that
   both reviewers flagged independently:
   - **W0.1 Decouple `_article_history_html`** from
     `render_boe_article_page`. Unify the shape across all three
     renderers (Phase 1, Phase 2A, BOE) around one `amendments[]`
     schema with a `source_kind` discriminator
     (`boe_popup | zatca_diff | manual_registry`). Blocks (A)
     Group B promotion, (B) Group C adapter, (D) Wave 4 YAML registry
     — all three waves depend on this.
   - **W0.2 Audit the 1 skipped article** in Income Tax M/1 (parser
     fix) + **sanity-check Art 81 Transitional Provisions**.
   - **W0.3 Scraper repeal-handling** — write unit test asserting that
     a BOE act with popup-embedded repealing decrees produces
     `source_kind=boe_popup` amendment records with `kind=repeal`
     when the amendment popup text contains repealing language
     (`يلغى`, `ينسخ`, `يستعاض عن`). This upgrades the current scraper
     without changing BOE scrape surface.
   - **W0.4 Article-sequence completeness gate** in `ingest_sanity.py`:
     for every act, assert contiguous `1..N` (plus bis/ter `مكرر`)
     and warn on any gap or `skipped_unknown_number > 0`. Would have
     flagged Income Tax before promotion.

3. **VAT IR adapter: option (A) refined** (both reviewers converged):
   - Render under a visually distinct mode `source_kind: zatca_diff`,
     explicitly NOT the Royal-Decree timeline UI.
   - Label "Textual comparison from ZATCA consolidated edition
     (pp. X–Y). Amending Board Resolution number and effective date
     not yet verified against primary source."
   - Haiku pass over `source_note` + PDF footnotes at `page_start/
     page_end` to recover ZATCA Board Resolution references where they
     exist inline. Cost <$1 (Fable + Neon converged).
   - BOE re-ingest as upgrade when VAT IR appears on BOE with current
     Board resolution popups. Likely NOT available (Neon #3 flags
     ZATCA Board resolutions are unevenly indexed on BOE).

4. **Wave 4 ZATCA-only acts policy:** (C) hybrid YAML registry with
   fail-closed shape `{decision_id, date_hijri, date_gregorian,
   source_url, uqn_issue?, summary, affected_articles[]}`. Empty
   registry = automatic fallback to (A) disclaimer.
   - **Reclassify GSTC Rules out of Wave 4** (Neon #4): they're
     published under Royal Order 26040 (1441 AH) / 25711 (1445 AH),
     not Governor/Minister decisions. Move to Wave 3-track; model
     26040 → 25711 via the `historical-codes` supersession pattern
     (NZML-064).
   - E-Invoicing + TP Bylaws stay Wave 4. **TP Bylaws underwent a
     major 2023 overhaul** extending TP to Zakat payers — manual
     registry carries high value here.

5. **Wave 3 execution split** (Neon #5):
   - **3A Royal Decree Laws** (high BOE confidence): VAT Law M/113 →
     Excise Law M/86 → **RETT Law** (verify whether we have 2020 A/84
     or 2025 M/84 — **Neon Trap #1**) → Zakat Decree M/40.
   - **3B Implementing Regulations** (medium/high BOE risk;
     15-min-per-act probe then degrade to Wave 4 if absent): CIT IR,
     Excise IR, RETT IR, **Zakat IR** (verify MR 1007 2024 vs MR 2216
     2019 — **Neon Trap #2**).
   - Before promoting VAT Law M/113 via BOE: **do NOT display two
     timelines**. Reconcile with existing `edition_history` field or
     drop it.

6. **BOE load-bearing risk mitigations** (both reviewers converged):
   - **Cold-storage raw HTML + GUID + sha256 + fetched_at_utc** per
     ingest. Already partial (we keep `data/raw/boe/<slug>/`); add
     explicit sha256 of ar.html + en.html + manifest.json archive
     (tarball checkpoint per release).
   - **Portal-independent legal key** per act: `(royal_decree_or_
     resolution_id, hijri_date, uqn_issue_no)`. Allows re-anchoring
     to MOJ / Umm Al-Qura / ZATCA if BOE breaks or GUID changes.
   - **`verified_at` + `source_as_of` stamp** on every act page.

7. **Verification protocol — 5 new gates to add** (Neon converged +
   Fable converged):
   - (G1) **Article sequence completeness**: assert contiguous
     `1..N` plus bis/ter; warn on gaps or `skipped_unknown_number > 0`.
   - (G2) **Decree-register reconciliation**: each act carries a pre-
     compiled list of known amending decrees from Umm Al-Qura /
     ZATCA / WIPO; assert every known decree appears at least once
     in `amendments[]`. Catches BOE staleness (self-consistency with
     BOE never catches a stale BOE page).
   - (G3) **Chronology + body integrity**: monotonic dates, valid
     Hijri↔Gregorian conversion, `historical.text_ar != current.body_ar`
     (catches copy-paste scraper bugs), latest amendment aligns with
     current consolidated body.
   - (G4) **AR↔EN legal-fidelity parity**: numeric/date/percentage/
     decree-number parity between AR body and EN translation; dropped-
     negation check (`لا يجوز`, `غير خاضع`, `ملغاة`).
   - (G5) **Golden tests upgraded to 3 fixtures per act**: one
     amended article, one repealed article (if present) or multi-
     amended, one unamended (confirms no phantom history).
     Migration regression gate for Phase 2A → BOE retire: 0 broken
     internal links, 0 orphaned GSTC cross-refs, 301 coverage on all
     retired URLs.

### Divergences resolved

- **"Phase 2A parser is bugged"** (Fable #8, Neon #1 caveat): **Not
  confirmed by inspection.** The 69 vs 81 gap is ZATCA editorial
  (post-M/70). Phase 2A gets 1-43, 56-60, 62-81 cleanly with no
  internal gaps outside the 44-55 and 61 zones. Phase 2A doesn't need
  a parser fix for Income Tax.
- **"Scraper silently drops `ملغاة`"** (Neon #8 top correction):
  **Not confirmed**. BOE doesn't use `ملغاة` or `revoked-article`
  markup on the acts we audited. The gap is at a higher level (BOE is
  stale vs ZATCA for M/70 integration); the scraper is faithful to
  BOE. Mitigation is G2 decree-register reconciliation.
- **Neon's "81 − 12 = 69" model** is the correct legal reading;
  Fable's "parser bug" hypothesis is now downgraded to "parser gap
  on 1 article in Income Tax, not a corpus-wide issue".

### Top correction before Wave 1 (converged)

Both reviewers converge on **do Wave 0 before Wave 1**:
`unify _article_history_html` + `article-sequence completeness gate` +
`decree-register reconciliation` + `scraper repeal-popup unit test`.
After Wave 0, Wave 1 runs through the new validators from day one and
every subsequent wave inherits them. This is the exact pattern that
NZML-061 + NZML-065 b.5a validator chain now implements — Wave 0 adds
the version-specific layer.

### What still needs owner decision

1. **Wave 0 execution now or in new session?** It's bounded (~2-3
   hours), proven pattern, but non-trivial scope. Recommend new
   session with a fresh head given this session's volume.
2. **RETT Trap #1** verification — which RETT Law do we actually have?
   2020 A/84 Regulations or 2025 M/84 Law?
3. **Zakat IR Trap #2** — MR 1007 (2024) or MR 2216 (2019)?
4. **GCC VAT banner** approved by owner and shipped this session ✓
   (commit `af4dbd8`).
