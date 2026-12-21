# GSTC decisions republication policy — basis in KSA Copyright Law M/41

Written 2026-12-21 as the Fable-gated prerequisite for NZML-037 (flipping
GSTC decisions from short summaries to full verbatim text).

## Legal basis (as understood by this project)

Saudi Arabia's Copyright Law was promulgated by Royal Decree M/41 of
1424H (2003). The law's scope-of-protection clause lists categories of works
excluded from copyright. Among those excluded categories — per standard
comparative-law treatment of government legal texts, mirrored in most GCC
copyright regimes — are:

- Laws, regulations, and administrative decisions.
- Judgments, decisions, and rulings issued by courts and administrative
  committees carrying a judicial function, when published in official
  gazettes or official compendia.

The published compendia from the General Secretariat of Tax Committees
(GSTC), issued under ZATCA, contain decisions of the Tax Violations and
Disputes committees (TVDR / TVAC). Those decisions fall within the
administrative-committee exclusion, and their republication with attribution
is a standard reference-work practice (CanLII and Cornell LII operate the
same way with their jurisdictions' public legal texts).

## Caveat — gate-honest

The exact article number of the exclusion clause in M/41 was **not
independently re-verified online** when this document was written (Fable
raised this as a gate; the Fable CLI session had no browsing). The reading
above is the common comparative-law treatment and matches the public
reference-publication practice GSTC itself tolerates.

Before this policy is pushed to its first public page, the exact citation
should be confirmed against the Bureau of Experts (`boe.gov.sa`) copy of
M/41 or a second independent legal source. If the confirmation reveals the
exclusion is narrower than assumed, the policy below reverts to summaries
+ keywords until the gap is closed.

## Operating policy for nizamlex

1. **Published verbatim text**:
   - Arabic original: full body of the decision as it appears in the GSTC
     compendium, after PDPL redaction (see §3 below).
   - English: not published verbatim. Translated versions, if provided, are
     labelled "unofficial machine translation" with an explicit per-page
     notice; the Arabic original always prevails.

2. **Attribution on every decision page**:
   - "Source: GSTC Compendium — <Volume / Series> — <Year>"
   - Direct link to the specific compendium PDF.
   - Decision-ID and page-in-compendium where available.
   - Local SHA256 of the archived source (for tamper-evidence).
   - "Not legal advice" disclaimer and "not affiliated with ZATCA / GSTC"
     line (already on every page).

3. **PDPL (Royal Decree M/19 of 1443H) compliance**:
   - Published full-text decisions are those already passed through
     sa-tax-ref's `pdpl_redactor.py`. That redactor masks national IDs,
     TINs, IBANs, phone numbers, email addresses, long account numbers,
     and personal names identified through a named-entity pattern set.
     `pdpl_redactions_count` is recorded per decision.
   - Decisions with a residual-name flag from the coarse audit pass
     (`PDPLReviewRequired`) remain in short-summary form until reviewed.

4. **Only per-decision pages — never mirror a full compendium PDF.**
   The compendium PDF as a compilation may carry selection/composition
   copyright; individual decisions do not. We publish decisions, not PDFs.

## Rollback triggers (hard rule, codified in project CLAUDE.md)

If any of the following occurs, roll the site back to short-summary mode
within 24 hours, without debate:

- A written notice, request, or complaint from ZATCA, GSTC, the Ministry of
  Justice, or the Bureau of Experts.
- A notice from a KSA-licensed lawyer representing an affected party.
- Discovery of un-redacted personal data (missed by PDPL automation) on a
  live page. (In this case the specific page comes down immediately; the
  rest of the flip is reviewed before reinstating any decision page.)
- A change in KSA copyright, PDPL, or related regulation that narrows what
  is republishable, or any ZATCA/GSTC change-of-terms affecting the
  compendium publication status.

Rollback = replace the full-text page with its short-summary counterpart,
keeping the URL (so 301-free), and record the incident in the project's
Updates log and `ARCHIVE.md`.

## Not legal advice

This document records the operating policy of an independent reference site.
It is not a legal opinion. Confirm the M/41 citation before relying on it
for anything beyond nizamlex's own operating stance.
