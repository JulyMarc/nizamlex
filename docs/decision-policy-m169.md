# GSTC decisions republication — legal basis under KSA Copyright Law M/169

**Status (2026-12-23):** citation gate closed. Previous version of this
document was named `decision-policy-m41.md` and relied on the repealed
Royal Decree M/41 of 1424 AH (2003). That version was correct in spirit
(same categorical exemption) but **doubly imprecise**: M/41 itself was
repealed in 2026, and within M/41 the exclusion sat in Article 4(1), not
Article 7. See `## Changelog` at the bottom of this file.

The current governing instrument is **Royal Decree No. M/169 of
14/08/1447 AH** (published 13 Feb 2026, entered into force 12 Aug 2026).

The structured, machine-readable form of this citation lives in a single
source of truth: `data/acts_registry.yaml`, under
`references.copyright_exception_official_texts`. Any change to the
citation flows through that YAML file; this doc and the build-time
templates read from it.

## Legal basis

Under M/169 Article 4 (المادة الرابعة), two categories of material are
excluded from the scope of copyright protection. The **operative
paragraph for nizamlex's republication practice is Article 4 Paragraph 2
(المادة الرابعة، الفقرة الثانية)**:

**Arabic (verbatim, Umm Al-Qura primary source):**

> الأنظمة، واللوائح، والأحكام والأوامر القضائية، والقرارات والأوامر
> الصادرة من اللجان الإدارية وشبه القضائية، والقرارات الإدارية،
> والاتفاقيات الدولية، وسائر الوثائق الرسمية، والترجمة الرسمية لكل منها.

**English (unofficial translation by nizamlex; Arabic prevails on
discrepancy):**

> Laws, regulations, judicial rulings and orders, decisions and orders
> issued by administrative and quasi-judicial committees, administrative
> decisions, international agreements, official documents, and their
> official translations.

**Why this covers GSTC decisions directly.** The General Secretariat of
Zakat, Tax and Customs Committees (GSTC, `gstc.gov.sa`) is a quasi-
judicial committee of the KSA tax-dispute system. Its decisions fall
literally within *"القرارات والأوامر الصادرة من اللجان الإدارية وشبه
القضائية"* — "decisions and orders issued by administrative and
quasi-judicial committees". The new M/169 drafting is explicitly
stronger than the repealed M/41 on this point: M/41 Article 4(1) used
the narrower formulation *"الأنظمة، والأحكام القضائية، وقرارات الهيئات
الإدارية"* ("regulations, judicial rulings, administrative-body
decisions") which already covered GSTC decisions as a matter of
practice, but M/169 now names "quasi-judicial committees" outright.

**Scope boundary: editorial compilation.** The exemption covers the
underlying decision text and its official translation. It does **not**
exempt whatever editorial content — selection logic, section headnotes,
summary paragraphs, commentary — the compendium publisher adds on top of
that text. nizamlex therefore ships only the decision body, with our
own neutral taxonomy and our own unofficial English translation; no
imported GSTC/MOJ headnotes or commentary.

**Proviso in the clause itself.** The article ends with a general
*"subject to the rules governing the circulation of these documents"*
proviso. That proviso means PDPL (Royal Decree M/19), GSTC redaction
rules, and any portal terms still apply. nizamlex's PDPL-redactor
pipeline (inherited from sa-tax-ref) satisfies that proviso for
personal data; the per-decision provenance footer discloses the
compendium source.

## Operating policy

1. **Published verbatim text**:
   - Arabic original: full body of the decision as it appears in the
     GSTC compendium, after PDPL redaction (see §3 below).
   - English: not published verbatim. Translated versions, if provided,
     are labelled "unofficial machine translation" with an explicit
     per-page notice; the Arabic original always prevails.

2. **Attribution on every decision page**:
   - "Source: GSTC Compendium — &lt;Volume / Series&gt; — &lt;Year&gt;"
   - Direct link to the specific compendium PDF.
   - Decision-ID and page-in-compendium where available.
   - Local SHA256 of the archived source (for tamper-evidence).
   - "Not legal advice" disclaimer and "not affiliated with ZATCA /
     GSTC" line (already on every page).
   - Citation footer referencing M/169 Art 4 ¶2 (sourced from
     `data/acts_registry.yaml.references.copyright_exception_official_texts`).

3. **PDPL (Royal Decree M/19 of 1443 AH) compliance**:
   - Published full-text decisions are those already passed through
     sa-tax-ref's `pdpl_redactor.py`. That redactor masks national IDs,
     TINs, IBANs, phone numbers, email addresses, long account numbers,
     and personal names identified through a named-entity pattern set.
     `pdpl_redactions_count` is recorded per decision.
   - Decisions with a residual-name flag from the coarse audit pass
     (`PDPLReviewRequired`) remain in short-summary form until reviewed.

4. **Only per-decision pages — never mirror a full compendium PDF.**
   The compendium PDF as a compilation may carry selection/composition
   copyright; individual decisions do not. We publish decisions, not
   PDFs.

## Rollback triggers (hard rule, codified in project CLAUDE.md)

If any of the following occurs, roll the site back to short-summary mode
within 24 hours, without debate:

- A written notice, request, or complaint from ZATCA, GSTC, SAIP, the
  Ministry of Justice, or the Bureau of Experts.
- A notice from a KSA-licensed lawyer representing an affected party.
- Discovery of un-redacted personal data (missed by PDPL automation) on
  a live page. (In this case the specific page comes down immediately;
  the rest of the flip is reviewed before reinstating any decision
  page.)
- A change in KSA copyright, PDPL, or related regulation that narrows
  what is republishable, or any ZATCA/GSTC change-of-terms affecting
  the compendium publication status.

Rollback = replace the full-text page with its short-summary
counterpart, keeping the URL (so 301-free), and record the incident in
the project's Updates log, `ARCHIVE.md`, and the public changelog.

## Verification trail

- Primary source (Arabic full law text): [Umm Al-Qura — نظام حقوق
  المؤلف](https://www.uqn.gov.sa/details?p=28845).
- Royal decree announcement: [Umm Al-Qura — مرسوم ملكي رقم (م/169) بتاريخ
  1447/08/14هـ](https://www.uqn.gov.sa/decisions-and-regulations/4000304).
- Implementing regulations: [Umm Al-Qura — اللائحة التنفيذية لنظام حقوق
  المؤلف](https://www.uqn.gov.sa/decisions-and-regulations/4001498).
- Secondary summaries (triangulation): Baker McKenzie, Trowers &
  Hamlins, A&O Shearman, cwbip, Legal500/Mondaq.
- SHA-256 of Article 4 ¶2 Arabic text (NFC-normalised, trimmed):
  `f92a39f44fb714542d14202c10105a1787ac16838d8092c9b5d8dec368e5a484`.
  Recipe: `sha256(utf8(nfc(strip(body_ar))))`. Independent agents can
  verify tamper-evidence by hashing the quoted paragraph above.
- Pending: verbatim re-fetch from `laws.boe.gov.sa` via the Jeddah VM.
  Deferred — not blocking the policy update, since Umm Al-Qura is the
  official gazette of record and four law-firm summaries agree on the
  substance. Tracked under the `pending_jeddah_confirmation: true` flag
  in `data/acts_registry.yaml`.

## Not legal advice

This document records the operating policy of an independent reference
site. It is not a legal opinion. Confirm the M/169 Art 4 ¶2 citation
against Umm Al-Qura and SAIP before relying on it beyond nizamlex's
own operating stance.

## Changelog

- **2026-12-23** — NZML-053 closed. Replaced M/41 Art 7 citation (both
  the royal decree AND the article number were wrong: M/41 was repealed
  in 2026; Art 7 of M/41 governed folklore, not official texts) with
  the verified M/169 Art 4 ¶2 citation, pulled verbatim from the Umm
  Al-Qura primary source. Single-source-of-truth entry added to
  `data/acts_registry.yaml`. Direct lesson from the 2026-12-23 BoE
  mislabel incident applied to the citation layer: one file to edit,
  not thousands of pages.
- **2026-12-21** — Original version written (NZML-037). Cited M/41 but
  flagged the exact article as unverified (Fable gate). This gate
  remained open for two days; incident response surfaced it as the
  cheapest and most pressing of the three post-incident priorities
  (sequencing c → a → b-059).
