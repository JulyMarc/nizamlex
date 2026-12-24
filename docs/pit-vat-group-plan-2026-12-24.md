# PIT for the rest of the VAT group: plan (2026-12-24)

Goal: every article of the four remaining VAT acts shows a correct Arabic text, its
in-force dates and all known earlier versions. Same model, signing and pages as the
VAT Law (NZML-084a to 090). No new storage, no gazette OCR.

## What was measured first

| Act | Source | State of our Arabic text | Known versions |
|---|---|---|---|
| E-Invoicing Regulation, 7 articles | ZATCA PDF, 6 pages | Words complete, but list numbers, brackets and line ends are out of place (Arts 3, 5, 7 at least). Live on the site | 1 |
| GCC VAT Agreement, 79 articles | ZATCA PDF of 2016, 27 pages, broken text layer | 27 articles equal in two extractions, 52 differ; sampled differences are mostly OCR noise and lost lines in the second one | 1 in force; 2026 amendments to Arts 12, 13, 25, 64, 71 approved, entry into force not confirmed |
| E-Invoicing Resolution, 9 clauses + 2 annexes | ZATCA PDF, 61 pages | Same damage as the Regulation; both of our copies come from one extraction, so their agreement proves nothing | 3 (2021, 2022, 2023) |
| VAT Implementing Regulations, 82 articles | ZATCA 10th edition | Corrected and live (NZML-097) | 12 editions, 181 changes in 48 articles, 36 with a confirmed resolution |

BOE has no page for the GCC Agreement or the Implementing Regulations (searched 2026-12-22).
The page image of the official PDF is therefore the reference, not a text layer.

## Steps for each act

1. **Text.** Read every page image, correct our text, keep the corrections in a committed
   script. Compare with the PDF text layer by letters; each difference is settled on the image.
2. **Dates.** Entry into force from the act itself plus one official or two independent sources.
   A date that cannot be established is shown as "date not established", never guessed.
3. **English.** Fix only where the Arabic correction changes the meaning.
4. **Versions.** Build unsigned versions and events in `data/pit/<act>/`.
5. **Independent check.** Fable and Neon compare with the page images; the pack contains
   planted errors, and a reviewer who misses them does not count.
6. **Owner signs** (or tells the agent to), per act.
7. **Page.** Date field only where an act has more than one version. Otherwise the page says
   since when the text is in force and when amendments were last checked.
8. **Release** after the owner's yes. No GSC or IndexNow until all acts are done (owner, 2026-12-24).

## Order

1. E-Invoicing Regulation (NZML-103): small, and wrong text is live.
2. GCC Agreement (NZML-104).
3. E-Invoicing Resolution (NZML-102): corrected text first, then a search for the official
   2021 and 2022 texts. Not found after one bounded search: show the known dates without the texts.
4. VAT Implementing Regulations (NZML-098): first date the changes from ZATCA documents and
   report how many got a date; estimate the rest only then.

## Stop rules

- A page image that cannot be read with certainty: mark the place, do not guess.
- Fable and Neon disagree with the text after one round of fixes: show the owner.
- VAT IR: if fewer than half of the 181 changes get a date, stop and decide with the owner.
