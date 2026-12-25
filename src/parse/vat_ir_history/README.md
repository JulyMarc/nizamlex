# VAT Implementing Regulations: earlier texts (NZML-098)

Research scripts, run in this order: fn.py, fn2.py (footnotes), annex.py, merge.py (before/after pairs from the
table lines), glyph_lines.py (editions 4 and 7), rewind.py (undo the changes and compare with the real editions).
They still use scratch paths; the results are in `data/texts/vat-ir-history/`. annex.py and glyph_lines.py need PyMuPDF.

Result 2026-12-25: 176 pairs, every one dated by a footnote of the document. Undoing them gives the October 2021 and
June 2020 editions word for word, apart from spelling. One change is missing from ZATCA's annex: Article 15(1).

Sources (untracked, `data/raw/vat_ir/`): gstc_ar.pdf (edition 4, 2020-06-09), zatca_ar_ed7.pdf (2021-10-03),
zatca_ar_6.pdf (edition 6, scan without text). Gazette pages: uqn.gov.sa/details?p=18406, 18580, 23145, 23146.
