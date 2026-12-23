# DEVIATIONS — nizamlex.com

Append-only log of deviations from preregistered plans / triangulated priorities.
Required by owner-wide rule: do not silently weaken a preregistered threshold.

## 2026-12-22 — Wave 2 corpus expansion during Labor GSC gate

**Preregistered plan** (Fable + Neon triangulation, 2026-12-22 earlier in day):

> "Do NOT expand corpus until Labor pilot shows non-branded non-KSA EN
> impressions (6–8 wk gate)."

**What happened**: Same-day Wave 2 scrape added 5 more acts (PDPL,
Arbitration, Bankruptcy, Commercial Court, Income Tax) and published
them on prod (commit 5280144). Rationale at the time: "quick wins to
expand breadth while waiting for the Labor gate; cost ~1 day of scrape
+ render work."

**Observed value / cost**: the 3 correct acts (PDPL, Bankruptcy, Income
Tax) are benign content additions, but 2 of 5 scrapes were silently
wrong (Arbitration IR instead of M/34 Law; 1931 Commercial Code instead
of M/93) and sat on prod for ~24h with false `schema.org/Legislation`
JSON-LD. Fix cost: ~2h surgical unpublish + Fable + Neon review + this
incident doc.

**Interpretation impact**:
- The Labor GSC-gate signal is unaffected (Labor URLs untouched).
- One-time reputational hit if AI crawlers ingested the false labels
  during the 24h window; no way to measure.
- The incident validates Fable + Neon's "don't expand until gate"
  rule, not from a traction-signal angle (which was the original
  reason) but from a quality-gate angle.

**Compensating action**: NZML-061 ingest sanity gate (hard-coded
pre-publish check against `acts_registry.yaml`). Blocks ANY further
boe-ingested act from publish, including re-scrape of real M/34 / M/93
and NZML-048 Companies Law.

**Decision**: deviation accepted as recoverable (surgical C executed),
rule upgraded to a hard gate rather than relying on triangulated
agreement. Future boe expansions require registry entry + sign-off,
not just "owner approves scrape".
