# Incident 2026-12-23: boe-ingested acts served under wrong royal-decree labels

## TL;DR

**Three acts** published 2026-12-22 were in fact different documents than
their labels claimed:
- "Arbitration Law M/34 (2012)" → actually the Arbitration Implementing
  Regulations (19 arts, real M/34 has 58).
- "Commercial Court Law M/93 (2020)" → actually the 1931 Ottoman-era
  Commercial Code (633 arts, largely repealed; real M/93 has ~69).
- "Bankruptcy Law M/50 (2018)" → actually the Implementing Regulations
  of the Bankruptcy Law (98 arts, real M/50 Law has 231). **Discovered
  on 2026-12-23 while preparing OTD EN ingestion**, after the first two
  were already unpublished — the Bankruptcy OTD PDF had 231 articles
  vs our 98, which prompted re-inspection of Art 1 (which literally
  references "في المادة (الأولى) من نظام الإفلاس، الصادر بالمرسوم
  الملكي رقم (م/50)" — an IR referencing the Law it implements).

All three sat on prod for ~24h with false `schema.org/Legislation`
JSON-LD. Resolved via two sequential surgical unpublishes (same-day
Fable + Neon review; option C over A/B/D).

## Timeline

- **2026-12-22** — Wave 2 boe scrape via Jeddah VM. Scraper searched
  boe.gov.sa for `"نظام التحكيم"` and `"نظام المحكمة التجارية"` and took
  the first search hit for each. Commit `5280144` built 5 new acts (PDPL,
  Arbitration, Bankruptcy, Commercial Court, Income Tax) and deployed.
- **2026-12-22 evening** — owner approved Fable + Neon visual review; UI
  bugs fixed; deploy `4fbd8757`. No content-identity check in that pass.
- **2026-12-23 morning** — owner asked about remaining EN placeholders;
  research agent cross-checked article counts against WIPO Lex / MOJ /
  SDAIA; article count mismatch surfaced (Arb: 19 ≠ real 58; CC: 633 ≠
  real 69); independent verification against raw HTML + manifests
  confirmed the acts were not what we claimed.
- **2026-12-23 ~06:00 UTC** — surgical unpublish deployed as
  `0cea0a88.nizamlex.pages.dev`, CF cache purged. Homepage tiles for
  both acts replaced with disabled "Under re-scrape with sanity gate"
  placeholders. 652 article URLs + 2 group landings + 8 Royal Decree
  gallery pages removed from `site/` and `sitemap.xml`.
- **2026-12-23** — corpus-wide audit (`scripts/audit_corpus_mislabel.py`)
  confirmed no other mislabel on the remaining 19 published acts.

## Root cause

**One-line**: the scraper trusted boe.gov.sa's full-text search as a
proxy for identity. It queried `?q="нظам الشيء"` and picked search hit
index 0 without verifying that the returned document's preamble actually
contained the royal-decree number we expected.

**Why the first hit is wrong**:
- `"نظام التحكيم"` as a free-text query matches both the Arbitration Law
  (M/34) and its Implementing Regulations. BoE's ranking returned the IR
  first because its filename / metadata contains the exact phrase, while
  the Law has a longer title with the decree number.
- `"نظام المحكمة التجارية"` matches *both* M/93 Commercial Court Law and
  the 1931 "نظام المحكمة التجارية 1350AH" Ottoman commercial code. The
  1931 code is still catalogued at boe and matched the query literally.

**Why this wasn't caught earlier**:
- Our parser only emits an `article_hits` integer and `title_ar` string
  into manifest, both of which were *correct* for what was scraped
  (manifest said "Implementing Regulations of Arbitration Law" — which
  was accurate for what came back). We then rendered it under a
  BOE_ACTS key that said "sa-arbitration-law" and a label "Arbitration
  Law M/34" — a mapping that nothing in the pipeline validated.
- No external oracle (WIPO Lex / MOJ / SDAIA article counts) was
  consulted during Wave 2 build.
- No human eyeballed `manifest.title_ar` before deploy; the reviewer
  pass was UI-focused and screenshot-based (would have needed an
  Arabic reader who knows the law names to spot the title).
- Visual review spotted a different data bug (PDPL/CC/Arb rendering
  with Labor Law metadata — the `PER_ACT_META` dispatch dict issue) and
  that fix dominated the review attention.

## Blast radius

- Up to 652 mislabelled article URLs on prod for ~24h.
- `sitemap.xml` listed all 652 — Google may have begun discovery crawl
  (12–48h window). GSC not yet showing impressions on these URLs.
- AI crawlers (GPTBot, ClaudeBot, Perplexity): opaque; may have ingested
  during this window. Mitigation = purge CF edge cache + hope for best.
- No internal `decisions → article` cross-links pointed at these URLs
  (checked 0 of 1700 decision links hit `commercial-court/*` or
  `arbitration/*`). Internal link graph unaffected.
- 8 Royal Decree gallery pages referenced only by these acts were
  removed; 83 remain.

## What was NOT affected

**First-pass audit was itself incomplete** — it used a narrow
`IR_HALLMARK_OPENINGS` list (only `"لأغراض تطبيق النظام"`-style)
which missed Bankruptcy IR's opening (`"يكون للألفاظ والمصطلحات الواردة
في هذه اللائحة"`). Fixed after the second discovery by broadening to
include `"في هذه اللائحة"` + `"في هذه اللوائح"` variants and adding
an `ART1_REFS_PARENT_LAW` flag that fires when Art 1 references a
royal-decree-numbered parent law. The quarantined IRs (arb, 1931
code, bankruptcy) all trigger the broadened gate.

**Re-run of audit after broadening** (`audit_corpus_mislabel.py`,
2026-12-23 v2) on the 18 remaining published acts: zero mislabel
candidates.
- Labor M/51, PDPL M/19 — BOE-ingested, all counts match external
  sources, no IR hallmarks in law-claims, correct titles, correct
  identity.
- 15 ZATCA Phase 2A acts — all counts match, correct titles.
- VAT Law M/113 Phase 1 — clean.

Separate (benign) findings: 11 empty-AR articles in sa-excise-ir + VAT
IR art 32 where the EN body was populated from an EN-only ZATCA
amendments PDF. Not mislabel; passive incompleteness. Tracked as
NZML-062.

## Prevention — NZML-061 ingest sanity gate

The pipeline MUST NOT publish a boe-ingested act without passing a
hard-coded sanity gate. Spec:

### acts_registry.yaml (authoritative identity)

Owner-maintained YAML. Each entry pins:

```yaml
sa-arbitration-law:
  royal_decree: "M/34"
  hijri_year: 1433
  ar_name_must_contain: "نظام التحكيم"
  ar_name_must_not_contain: "اللائحة التنفيذية"
  en_name: "Saudi Arbitration Law"
  expected_article_count: 58
  tolerance: 2            # fail if |count - expected| > tolerance
  boe_viewer_guid: ""     # pinned after first verified scrape
  external_oracle:
    - "https://www.wipo.int/wipolex/en/text/498377"
    - "https://www.moj.gov.sa/Documents/Regulations/pdf/En/LawOfArbitration.pdf"
  status: "in_force"      # one of: in_force | partially_repealed | repealed
  notes: >
    First Wave 2 scrape (2026-12-22) hit the Implementing Regulations
    (19 arts) instead; re-scrape must pin GUID before trust.
```

Registry keys:
- `royal_decree` + `hijri_year`: must match preamble regex extraction.
- `ar_name_must_contain` / `ar_name_must_not_contain`: substring
  guard. The IR hallmark tokens must NOT appear in a `type=law` act.
- `expected_article_count` + `tolerance`: fail-closed count check.
- `boe_viewer_guid`: once we verify a GUID gives the correct act,
  pin it and NEVER rely on search again.
- `external_oracle`: at least two independent URIs (WIPO Lex, MOJ,
  SDAIA, ZATCA, Bureau of Experts direct PDF). Used both for human
  manifest review and for article-count sanity.
- `status`: explicit identity-and-force state; a "repealed" or
  "partially_repealed" act requires UI badging; if missing, build
  errors.

### Gate flow

1. Scraper fetches boe content. Writes manifest as today.
2. **Parse preamble**: extract `royal_decree`, `hijri_year`,
   detected type (`law` vs `lā'iḥah tanfīdhiyyah`), `title_ar`.
3. **Registry check**: cross-check parsed values against
   `acts_registry.yaml[act_id]`. Any mismatch → **build fail**, no
   publish.
4. **Count check**: `|arts_count - expected_article_count| <= tolerance`.
   Fail if out.
5. **Oracle sanity**: OTD PDF article count must be within tolerance
   of our count. (Once we have the OTD PDF, this is a cheap text-
   layer parse — reuse NZML-047 tooling.)
6. **Preamble-type guard**: if `type=law` act but parsed content has
   `"اللائحة التنفيذية"` as the opening-word or closing-clause
   (`تنشر هذه اللائحة`), fail.
7. **Archaic-marker guard**: if `"نائبنا العام"` present and `status
   != "repealed" / "historical"`, fail.
8. **Human sign-off**: build writes a 30-sec review card to
   `data/ingest-sanity/<act_id>-<scrape_date>.md`:
   - `title_ar` (parsed from preamble)
   - `royal_decree`, `hijri_year`
   - `article_count` and expected
   - `art_1` AR snippet (first 100 chars)
   - `art_last` AR snippet (first 100 chars)
   - External oracle URLs (two)
   - Big red flag if any of the above guards fired
   Build succeeds only when the file contains a line
   `verified: true  # by <owner>, <date>`.
9. **Build publishes** only if all gates pass.

### Golden-set test cases

Add to `tests/test_ingest_sanity.py` (NEW file):
- Case `arbitration_ir_as_law`: fixture = our 2026-12-22 wrong scrape.
  Must fail the gate with "opens_ir_like" + "count_mismatch -39".
- Case `1931_code_as_m93`: fixture = our 2026-12-22 wrong scrape.
  Must fail the gate with "count_mismatch +564" + "archaic_marker"
  + (if we add this) "name_marker_mismatch" (title contains "1350").
- Case `labor_m51_valid`: fixture = known-good Labor scrape. Must
  pass without any flag.

These tests must be part of CI and run before every build.

### Rollout

1. Create `acts_registry.yaml` with entries for the 3 published
   BOE-ingested acts (Labor, PDPL, Bankruptcy) + 2 quarantine acts
   (Arbitration IR, 1931 Commercial Code — status="repealed" for CC)
   + planned acts (M/34, M/93 — not yet scraped, so `boe_viewer_guid`
   empty, blocks publish until filled).
2. Extend `src/parse/parse_boe_popups.py` with a preamble extractor
   emitting royal-decree, hijri-year, type into the enriched JSON.
3. Add `src/validate/ingest_sanity.py` that loads registry + enriched
   JSON, runs every check, writes review card, exits non-zero on
   failure.
4. Wire `scripts/release.py` to call the validator before `build.py`.
5. Add golden-set tests.

**Hard rule from this point**: no new boe-ingested act goes to prod
without:
- An `acts_registry.yaml` entry.
- A green `ingest_sanity` build gate.
- A `verified: true` manifest sign-off from the owner.

NZML-048 (Companies Law) specifically is blocked on this gate landing,
and so is any re-scrape of M/34 / M/93.
