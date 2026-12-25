# VAT Implementing Regulations: earlier texts (NZML-098)

Research scripts, run in this order: fn.py, fn2.py (footnotes), annex.py, merge.py (before/after pairs from the
table lines), glyph_lines.py (editions 4 and 7), rewind.py (undo the changes and compare with the real editions).
They still use scratch paths; the results are in `data/texts/vat-ir-history/`. annex.py and glyph_lines.py need PyMuPDF.

Then: gazette_glyphs.py (decodes gazette issues whose fonts have no Unicode table; not OCR), earlier_texts.py (writes
`data/texts/sa-vat-ir.ar.txt`, `sa-vat-ir.earlier.ar.txt` and `current-text-starts.json`), check_earlier_texts.py
(compares with four independent editions). Versions: `src/pit/build_vat_ir.py`.

Result 2026-12-25: 177 pairs. 176 come from ZATCA's annex and are dated by its footnotes. Article 15(1) is missing from the
annex; it was found by comparing editions and dated by ZATCA's guide to Resolution 01-06-24. The rebuilt texts agree with the
2017 gazette and with the editions of June 2020, October 2020 and October 2021, apart from spelling and the slips of the
annex listed in earlier_texts.py (SLIPS, by_the_gazette, first_article_33).

Sources (untracked): `data/raw/vat_ir/` gstc_ar.pdf (edition 4, 2020-06-09), saudieng.pdf (edition 6, 2020-10-28, with text),
zatca_ar_ed7.pdf (2021-10-03), zatca_ar_6.pdf (edition 6, scan without text); `data/raw/uqn_issues/` 4689, 4789, 4851, 4857, 4960.
Gazette pages: uqn.gov.sa/details?p=18406, 18580, 23145, 23146.
