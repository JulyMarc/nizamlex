# Naming and KSA reserved-word audit — NizamLex

Audited 2026-12-20. Review when adding any product-facing name, headline, or SKU that
could read as a KSA state/institutional term, or before registering a new domain or
app in the Saudi market.

## 1. Brand name

`NizamLex` (نظام لكس / النظام لكس in informal transliteration).

| Part | Analysis | Verdict |
|---|---|---|
| `Nizam` (نظام) | Arabic dictionary word, "system/order/regulation". Used in Saudi legal language to mean a *statute* (as distinct from a `qanun` — civil code — which KSA avoids). The word is in common commercial use (`Nizam Al-Haramain`, `Nizam Online`, `Nizam Capital`). | Not a reserved term in isolation. |
| `Lex` | Latin stem, "law". Common in global legal-tech (Lexis, LexisNexis, Lex Machina, LexAtlas). No KSA reading. | Not a KSA term. |
| `NizamLex` compound | No government body, ministry, or court uses this exact combination. Does not imply affiliation with the Bureau of Experts (هيئة الخبراء), ZATCA, GSTC, Ministry of Justice (وزارة العدل), or Ministry of Commerce (وزارة التجارة). | Safe — independent brand. |

## 2. Hard-rule reserved words (KSA Ministry of Commerce, trade-name & company-name rules)

The Saudi MCI publishes rules for commercial/trade names; the categories below are
the ones most likely to trip up a product targeting KSA tax/legal content. These are
**not exhaustive** — before any paid KSA activity (vendor registration, VAT/GAZT
filing under the brand, or commercial advertising in-kingdom), re-check against the
current MCI list:
<https://mc.gov.sa/en/eServices/Pages/eCommerce.aspx> and `moj.gov.sa` for legal-
profession words.

| Category | Examples | Why it's a trap | NizamLex action |
|---|---|---|---|
| Government / ministry terms | `Wizara` (وزارة), `Hay'ah` (هيئة) in "Hay'at X", `Wakala`, "Amir/Amri" in official contexts, `Majlis Al-Wuzara` | Implies government status; MCI/MOJ blocks | Never use in product names; use in article body only as reference to actual bodies (e.g. "ZATCA"). |
| Judicial / royal terms | `Mahkamah`, `Al-Diwan`, `Marsum Malaki`, `Nidham Asasi` (Basic Law) | Reserved for state use | Use only as factual reference in article citations. |
| Legal-profession terms | `Muhami` (محامي, lawyer), `Istisharat Qanuniyah` (legal consultation) | KSA Law of Legal Profession restricts to licensed advocates | NEVER market NizamLex as "consultation" or "advice" — site copy stays strictly reference-informational. |
| Religious authority terms | `Ifta`, `Mufti`, `Shariah Court`, `Fatwa` | Reserved for religious establishment | Do not use. Even citing `Shariah` as a product concept is risky — use only when quoting statute text. |
| Monetary / banking terms | `Bank`, `Masraf`, `Takaful` with financial product implication | SAMA reservation | Not applicable for reference content. |
| ZATCA-specific | `Zakat`, `Dakhl`, `Dharibah` in commercial brand | Not formally reserved, but trading on authority name is a dispute magnet | Never use as brand/subdomain; fine as article subject headings. |

## 3. Site copy audit (current)

Checked against `site/` as of 2026-12-20:

- **All article pages**: carry the "Not legal or tax advice" + "Independent reference"
  disclaimer and the translation-status badge (EN). ✓
- **About page**: declares no affiliation with ZATCA / GSTC / Bureau of Experts /
  "any Saudi government authority". ✓
- **Brand `NizamLex`**: used as a neutral reference brand with the explicit "Not
  affiliated with ZATCA, GSTC, Bureau of Experts, or any KSA authority" line on
  every page. ✓
- **Footer**: "© 2026 NizamLex · Independent Saudi tax reference". No governmental
  styling. ✓
- **Email**: `corrections@nizamlex.com` was proposed but dropped by owner; no contact
  channel is published. ✓ (Lower risk: no `info@mof.gov.sa`-adjacent wording.)

## 4. Red lines (do not cross without owner re-approval + new audit)

- Do NOT add a paid-advice tier, consultation form, or "licensed KSA advisor"
  language. KSA Law of the Legal Profession requires a licensed advocate.
- Do NOT use the Saudi coat of arms, flag, or any visual element of a KSA
  government body in logos, favicons, or marketing.
- Do NOT describe NizamLex as "official", "authoritative", "government-endorsed",
  "verified by ZATCA", or similar. "Independent reference" is the precise framing.
- Do NOT register a KSA domain (`.sa`) or `.com.sa` under this brand without
  first checking SaudiNIC name rules — they are stricter than `.com`.
- Do NOT add Arabic brand variants that include `رسمي` (official), `حكومي`
  (governmental), `معتمد` (approved/certified), or `ذكاة` (lit. zakat/Zakat
  authority).

## 5. Phase 2 triggers for re-audit

Re-run this audit before shipping each new category:

- **Regulated-activity gap** — the trade-name/MOJ frame above covers reserved
  *words*, not reserved *activities*. The KSA Press & Publications Law and the
  General Commission for Audiovisual Media (GCAM) e-media licensing regime
  treat systematic publication of legal content targeted at the Saudi market as a
  licensed activity, independent of what the brand is called. Risk is low while
  nizamlex stays a foreign `.com` with no KSA entity, no paid tier, no in-kingdom
  advertising spend, no AR newsletter to KSA emails. Re-check before: `.sa`
  domain registration, any paid product, any KSA-targeted ad spend, any Saudi
  entity formation.
- **Zakat content** — bigger reputational risk than VAT. Owner should confirm
  before launch that no page claims to compute obligatory zakat.
- **Excise tax** on tobacco/energy drinks — moral/public-health framing avoidances.
- **Personal income tax** — N/A in KSA for residents, but non-resident withholding
  is active. Confirm wording when added.
- **Royal-decree citations** — always cite by number + Hijri date, never paraphrase
  as policy stance.
- **English-language marketing** — if the site starts ranking in Arabic, add an AR
  review of marketing copy by a native speaker (owner queue, not CLAUDE).

## References

- KSA Ministry of Commerce — <https://mc.gov.sa/en/eServices/Pages/eCommerce.aspx>
- KSA Ministry of Justice — <https://moj.gov.sa/en/Pages/default.aspx>
- Saudi Law of the Legal Profession (نظام المحاماة), Royal Decree M/38 of 1422H
- ZATCA — <https://zatca.gov.sa/en/Pages/default.aspx>
- Bureau of Experts (هيئة الخبراء بمجلس الوزراء) — <https://boe.gov.sa/>
