"""Point-in-Time viewer renderer (NZML-079 refactor step 8 stub; NZML-090 target).

Planned contents for NZML-090 (Pathfinder 1a VAT Law M/113):
  - render_pit_act_page(act_id, lang) — latest redaction consolidated HTML
    (SEO surface) + static HTML changelog + static `<link rel="alternate">`
    to same-origin `/data/pit/<act>/<provision>.json` and `.md` twins.
  - render_pit_article_page(provision_id, lang) — latest redaction's text,
    full EN/AR pair where `body_en` present per NZML-082 Option C, plus
    date-picker JS loading PIT JSON bundle from R2 (CORS-free; R2 bucket
    `nizamlex-pit` provisioned per NZML-078).
  - render_pit_diff_fragment(prev_redaction_id, next_redaction_id, lang) —
    word-level diff (red/green tokens; emphasize numbers / dates /
    percentages / decree-numbers / Arabic negations) consumed by
    client-side JS; no server round-trip.
  - gap_banner(start_date, end_date, instrument_id, lang) — abstention
    banner for unverified intervals per Master Plan v2 §6 G-protocol.
  - transitional_note_banner(redaction, lang) — Warning for redactions
    with `has_transitional_rules: true`.
  - en_delta_summary rendering for historical redactions with
    body_en == null (per NZML-082 Option C + UI-asymmetry banner proviso).

Stays a stub until NZML-079 final build.py reduction ships (this file),
NZML-080 schema finalized (data/pit/ layout), NZML-081 G6 review tool
captures first signed redaction, and NZML-083-088 produce the VAT Law
pathfinder corpus.

NOT invoked by main() yet — router.py dispatch picks pit_viewer only
for acts carrying `pit_ready: true` in their registry entry.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent))
# from core import (...)  # populated in NZML-090
