# BACKLOG — nizamlex.com

| ID | Task | Priority | Status | Effort | Auto |
|---|---|---|---|---|---|
| NZML-001 | Add CF A-records for nizamlex.com (owner action) | critical | blocked | tiny | false |
| NZML-002 | Create CF API token + hand to Claude | critical | blocked | tiny | false |
| NZML-003 | Build `scripts/build.py` to rewrite sa-tax-ref URLs → nizamlex root | high | todo | small | true |
| NZML-004 | Caddy block for nizamlex.com (owner installs with root) | high | blocked | tiny | false |
| NZML-005 | Deploy script `scripts/deploy.sh` (rsync to /var/www) | high | todo | small | false |
| NZML-006 | 301 redirects naliev.com/studies/sa-tax/* → nizamlex.com/* (julymarc.github.io edit) | high | todo | small | false |
| NZML-007 | GSC: register nizamlex.com property, grant service account | medium | todo | tiny | false |
| NZML-008 | Submit sitemap.xml to GSC | medium | blocked | tiny | false |
| NZML-009 | `scripts/tripwire.py` — daily ZATCA/GSTC change watch, TG alert | medium | todo | small | true |
| NZML-010 | `scripts/weekly_cf_report.py` — Monday CF analytics to TG | medium | todo | small | true |
| NZML-011 | Private GitHub repo `JulyMarc/nizamlex` + initial push | medium | todo | tiny | false |
| NZML-012 | `docs/naming-and-reserved-words.md` — KSA MCI policy audit | low | todo | small | true |
| NZML-013 | Tests: build pipeline regression (URL rewrites, canonical, sitemap) | medium | todo | small | true |

## Blocked by

- NZML-003, NZML-005, NZML-008, NZML-010 — blocked by NZML-001 and NZML-002.
- NZML-006 — blocked by NZML-004/005 (first live site, then redirects).

## Done

(none yet — fresh project 2026-12-20)
