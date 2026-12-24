"""Per-act renderer dispatcher (NZML-079 refactor step 8 stub).

When NZML-090 pit_viewer lands, this router dispatches per-act_id to
the right renderer (phase1_vat / phase2a / boe_consolidated /
pit_viewer) based on act registry metadata. Until then main() in
build.py keeps its explicit per-pipeline loops.

Planned API (NZML-090):

    dispatch(act_id: str) -> RendererSet

returning a bundle of (render_act_page, render_article_page,
render_group_landing) callables to invoke in the main loop. Routing
rule:
  - act registry entry has `pit_ready: true`  → pit_viewer
  - act_id in BOE_ACTS                         → boe_consolidated
  - act_id == VAT_LAW_ACT_ID                   → phase1_vat
  - act_id in PHASE2A_ACTS                     → phase2a

build.py main() is unchanged until the router ships; this stub holds
the design so new work doesn't rediscover it.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent))
# Future: wire dispatchers here.
