# NZML-081 G6 Review Tool — Design Doc

Status: **DRAFT v2 (post-triangulation)** · Author: Claude Opus 4.7 · Date: 2026-12-24
Repo HEAD at draft time: `fd89873` (prod `b5d8febd` deploy earlier today)
Related plan: `docs/pit-pivot-master-plan-v2-2026-12-23.md`
Schemas: `data/pit/schema/amendment_events.schema.json`, `redactions.schema.json`
Review artefacts: `~/reports/nizamlex-g6-tool-design-review-2026-12-24/SUMMARY.md` (31 findings, 7 convergent critical/high; cost $9-11)
Target consumers: owner (review), Haiku extractor (NZML-085), binding pilot (NZML-087p), PIT viewer (NZML-090), weekly ritual (NZML-091).

v1→v2 diff: hash recipe rewritten (NFKC + versioning + drop `effective_to_gregorian`/`body_en`); write-ahead journal added; CSRF defence + session token; `SequenceMatcher(autojunk=False)` + two-layer normalisation; deferred-commit undo toast replaces 1-sec confirm; Space→`N`; extended regex (Arabic-Indic digits, spelled-out percents, repeal verbs); N:1 events→redaction sign trigger; supersession transition; revocation CLI + 24h rollback-to-summary; NZML-085 supersedence model; NZML-090 build-time gate; NZML-091 staleness watchdog.

---

## 1. Problem statement

NZML-080 shipped a validator enforcing 22 invariants including:

- `coverage_status == verified` requires `sha256_signed` non-null
- `sha256_signed` non-null requires `signed_at` + `signed_by` non-null
- `verified == true` on events requires `verified_by` + `verified_at` non-null
- Signed redactions cannot cite unverified events

But nothing populates those signed fields. NZML-081 is that writer.

**Tool responsibilities**:

1. Read amendment_events with `verified: false` produced by NZML-085 (Haiku vision extraction) and let the owner promote them to `verified: true`.
2. Compute a canonical SHA-256 signature over a redaction's substantive content and lock it (`sha256_signed` + `signed_at` + `signed_by`), after confirming the diff from the previous redaction is faithful to the amendment event. Signing a redaction requires **all** `source_amendment_event_ids` to be verified (N:1 safe).
3. Append an atomic record to `data/pit/adjudications.jsonl` (append-only JSONL ledger with polymorphic envelope) tying every action to reviewer + timestamp + decision rationale.
4. Produce redactions in `coverage_status: verified` state so downstream (binding pilot, PIT viewer) can treat them as canonical.

**Bottleneck**: owner-hours dominate API-cost by ~10×. Neon's Phase 2 estimate is 10-30 hours of review per act; 3-5× throughput here cascades through NZML-088 (initial VAT M/113 review) + NZML-091 (weekly Friday Umm Al-Qura ritual) + every post-checkpoint act.

**Throughput targets (v1)**:
- Surgical edits (5-20 word changes, para-scoped `replace`): median ~45-90 s/event steady state
- Whole-article enactments or rewrites (`amended_scope: whole`): median ~3-5 min/event

UQN source look-up is amortised per `instrument_id` via batching (§6, §7) — one gestalt check per instrument, not per event.

**Not a goal**: GSTC binding review. NZML-087p binding decisions (resolved vs pending_1b vs act_only + disputed_period + applicable_redaction_ids) have a distinct UI shape. Kept out of v1; §11.2 covers v1 design decisions that protect v2 factoring.

---

## 2. Scope (in / out)

**In v1**:

- Promote `amendment_events` with `verified: false` to `verified: true`.
- Sign redactions (compute `sha256_signed` + `signed_at` + `signed_by`) for the Arabic body + metadata (body_en is NOT in v1's signature; see §4 and §10).
- Append to `adjudications.jsonl` on every A/R/revoke action.
- VAT M/113 as the only act covered (Phase 2 Pathfinder 1a).
- Single-reviewer workflow (owner only).
- Localhost-only HTTP + per-session CSRF token.
- Revocation CLI (`scripts/revoke_adjudication.py`) and site-wide 24h rollback toggle (`acts.json.pit_render_mode: summary_only`).

**Out v1**:

- GSTC binding review (NZML-087p — v1 design keeps the door open; see §11.2).
- Batch re-signing after a schema migration (one-off script, not tool territory).
- Multi-reviewer / disagreement resolution.
- Remote access, OAuth, HTTPS.
- Automated event creation (that is NZML-085's job; tool only consumes).
- EN translation signing — separate `sha256_en_signed` is a future additive feature.
- Daemon mode (ad-hoc per-session only — see §5).

---

## 3. Data contracts

### 3.1 Reads (filesystem, read-only)

| File | Purpose |
|---|---|
| `data/pit/schema/*.schema.json` | Validator smoke before each write |
| `data/pit/acts.json` | Canonical act registry (incl. `pit_render_mode` toggle for 24h rollback — §13) |
| `data/pit/<act>/amendment_events.json` | Events to promote; array of event records |
| `data/pit/<act>/staging/proposed/<redaction_id>.json` | Proposed redaction snapshots (NZML-085 writes here, tool reads) |
| `data/pit/<act>/redactions/<provision>/*.json` | Prior canonical (signed or unsigned) redactions |
| `data/pit/<act>/instruments.json` | Decree metadata for context pane |
| `data/raw/uqn/<issue>.pdf` | Immutable Umm Al-Qura scans (NZML-084) |
| `data/raw/uqn/<issue>-p<N>.png` | Pre-rendered PNG tiles keyed by page number from NZML-085 event's `uqn_page_number` field |
| `data/raw/uqn/<issue>.text.txt` | Optional pdftotext sidecar (opt-in display; see §6) |
| `data/pit/adjudications.jsonl` | Full history of adjudications (read at startup for FK checks + `/api/next` filtering) |

### 3.2 Writes

| File | Mode |
|---|---|
| `data/pit/adjudications.jsonl` | Append-only JSONL; one record per line; polymorphic envelope (see §3.5) |
| `data/pit/<act>/amendment_events.json` | Mutate `verified`/`verified_by`/`verified_at` on the specific event by `event_id`; preserve other fields byte-identical |
| `data/pit/<act>/redactions/<provision>/prov-<ID>@<YYYY-MM-DD>.json` | On approve of the final source event: write canonical copy from staging, set `sha256_signed` + `signed_at` + `signed_by` + `coverage_status: verified` |
| `data/pit/<act>/redactions/<provision>/prov-<ID>@<YYYY-MM-DD>.json` (predecessor) | **Single permitted mutation** on a signed redaction: null→date transition on `effective_to_gregorian` / `effective_to_hijri` when a successor is signed. Server-mediated; recorded in ledger. `effective_to` is NOT in the hash (§4) so this does not invalidate the signature. |

### 3.3 Write transaction (ordered, journal-backed)

Every A (approve) action mutates 1-4 files. To survive crashes:

1. **Validate temp bundle**. Build in-memory copies of every file mutation. Run `pit_validator` against the **proposed post-state** (not against live files). Any validator failure → return 400 to client without touching disk.
2. **Append pending-tx journal**: write `data/pit/.pending-tx.json` with `{tx_id, started_at, operations: [{file, action, sha256_before, sha256_after}, ...]}`, `fsync`, rename into place.
3. **Append ledger first**: `data/pit/adjudications.jsonl` — open with `O_APPEND`, write one line + `\n`, `fsync`. Ledger entries are self-sufficient (carry `event_id`, `redaction_id`, `sha256_signed`, timestamps) so even a partial subsequent step is reconstructible.
4. **Mutate events**: temp file in same directory → `fsync` → `os.rename`.
5. **Mutate redactions**: temp file in same directory → `fsync` → `os.rename` for each affected redaction (new sign + predecessor's `effective_to` close).
6. **fsync parent directory** of each renamed file (ext4 ordered-mode safety).
7. **Unlink journal**: `data/pit/.pending-tx.json` removed last.

Temp files live in the target's own directory to guarantee rename atomicity on ext4 (cross-fs rename falls back to copy+unlink and loses atomicity). Server refuses to start if `data/pit/*` is on a different filesystem than itself.

### 3.4 Startup reconciliation

On every server start:

1. Check lockfile `data/pit/.review-session.lock`. If PID present + process alive → refuse to start (EADDRINUSE-style exit). If PID dead → auto-reclaim with banner "last session ended at HH:MM, resuming".
2. Scan for any `.tmp.<pid>` files in `data/pit/` subtree → delete (dead temp from previous crash).
3. If `data/pit/.pending-tx.json` exists:
   - Parse. If parse fails → refuse to start (fatal — manual recovery).
   - Compare each operation's `sha256_before` against live file. If all `before` hashes match live state → crash happened BEFORE mutations landed; discard journal, emit warning.
   - If all `after` hashes match live state → crash happened AFTER mutations landed (but before journal unlink); delete journal, emit warning.
   - Mixed state → refuse to start (fatal — manual recovery via `docs/g6-adjudication-recovery.md`).
4. Run full `pit_validator` against `data/pit/`. On failure → refuse to start (someone edited by hand or last session left inconsistent state).
5. Replay `adjudications.jsonl` tail to populate in-memory state: {verified_events, signed_redactions, rejection_banners, pending_source_events_per_redaction}. FK check: every `redaction_sign` record cites `source_amendment_event_ids` that must exist and be verified. Mismatch → refuse to start.

### 3.5 `adjudications.jsonl` envelope

One record per line. Polymorphic by `record_type` so NZML-087p binding records add cleanly in v2 without a schema migration:

```json
{
  "schema_version": 1,
  "adjudication_id": "adj-00000042",
  "record_type": "amendment_event_verify" | "redaction_sign" | "event_reject" | "revocation" | "decision_binding" | "skip",
  "subject_id": "<event_id or redaction_id or binding_id>",
  "act_id": "sa-vat-law",
  "timestamp": "YYYY-MM-DDTHH:MM:SSZ",
  "reviewer": "owner",
  "decision": "approve | reject | skip | revoke",
  "reason": "<text, ≥10 chars when decision=reject; null otherwise>",
  "evidence": {
    "source_uqn_pdf_sha256": "<hex64 or null>",
    "base_git_commit": "<40-char sha>",
    "sig_version": "nizamlex-redaction-v1"
  },
  "artifact_sha256": "<sha256_signed for record_type=redaction_sign; event_sha256 for others>",
  "payload": { /* record-type-specific fields */ }
}
```

ASCII control characters (`\x00-\x08`, `\x0b`, `\x0c`, `\x0e-\x1f`, `\x7f`) are stripped from `reason` on input (prevents JSONL injection via copy-pasted PDF text).

Sharding postponed: single JSONL file v1. Re-evaluate at >10k entries (steady state ~5 years out based on NZML-091 rate).

---

## 4. `sha256_signed` recipe (closes Neon round-6 C1 + round-7 N3 + Fable round-7 F3/F13/F14)

### 4.1 Normalisation pipeline (write-time, enforced by validator)

**AR text normalisation** (applied by `src/pit/signing.py::canonicalise_body_ar` before writing to disk; validator rejects any `body_ar` that doesn't round-trip through this pipeline byte-identical):

1. Line endings: `\r\n` → `\n`, `\r` → `\n`, strip trailing whitespace per line.
2. Unicode form: **NFKC** (folds Arabic Presentation Forms `U+FB50-FDFF`, `U+FE70-FEFF` into their basic forms; preserves Harakat/legally meaningful diacritics).
3. Strip Tatweel: remove all `U+0640` (ـ) occurrences (typographic justification, not semantic).
4. Strip invisible controls: `U+FEFF` (BOM), `U+200B` (ZWSP), `U+200E` (LRM), `U+200F` (RLM), `U+061C` (ALM), `U+202A-202E` (bidi embedding), `U+2066-2069` (bidi isolate).
5. Flag (not strip) ZWJ `U+200D` and ZWNJ `U+200C`: emit a validator warning if present; owner must confirm their semantic intent via review.
6. Trailing newline: exactly one `\n` at end of body.

**Rationale**: Hash the bytes **as stored on disk**, verbatim. Any downstream consumer (PIT viewer, auditor, external verifier) can recompute the hash from the file contents with zero normalisation work. The one-shot normalisation happens at the signing-tool entrypoint only.

**EN text normalisation** (applied to `body_en` and all note fields): NFC + `\n` line endings + no Harakat/presentation-form folding needed.

### 4.2 Canonical JSON serialisation

```python
canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
sha256_signed = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
```

- Keys are ASCII-only for Python/JS cross-parser safety.
- No whitespace, no trailing newline.
- `ensure_ascii=False` keeps Arabic bytes in UTF-8 form (matches the file on disk).

### 4.3 Payload schema (`HASH_RECIPE_V1`)

Keys always present (null for absent — no empty-string/null ambiguity):

```json
{
  "_recipe":                    "nizamlex-redaction-v1",
  "redaction_id":               "sa-vat-law:prov-art-21@2020-07-01",
  "provision_id":               "sa-vat-law:art-21",
  "effective_from_gregorian":   "2020-07-01",
  "body_ar":                    "<NFKC-normalised, Tatweel/BOM/ZWSP/bidi-stripped AR text>",
  "coverage_status":            "verified",
  "has_transitional_rules":     true,
  "transitional_note":          "<text or null>",
  "source_amendment_event_ids": ["ev-00011", "ev-00012"],
  "display_number":             "21",
  "signed_at":                  "2026-12-24T14:52:03Z",
  "signed_by":                  "owner"
}
```

### 4.4 Explicitly excluded from the hash

- `effective_to_gregorian` / `effective_to_hijri` — closed `null→date` by server when successor is signed. Not in hash; if it were, every amendment would invalidate the predecessor's signature (Neon N1 / Fable F1).
- `effective_from_hijri` — derived from Gregorian via acts.json Umm Al-Qura calendar table. Not independent canonical state.
- `body_en` / `body_en_source` / `en_delta_summary` — translation layer; MT QA cycle should not require owner re-sign (Neon N3). Future `sha256_en_signed` is additive.
- `sha256_signed` itself (obvious).

### 4.5 Field-by-field rationale

| Field | In hash | Why |
|---|---|---|
| `_recipe` | IN | Recipe versioning — future v2 can change payload without invalidating v1 signatures (verifiers dispatch by `_recipe`). |
| `redaction_id` | IN | Self-describing signed object; blocks cross-slot replay. ~30 bytes, negligible. |
| `provision_id` | IN | Redundant with redaction_id prefix but explicit. |
| `effective_from_gregorian` | IN | Core canonical timeline anchor. |
| `body_ar` | IN | The text being signed. |
| `coverage_status` | IN | Prevents silent demotion (verified → gap_unreconstructed without re-sign). |
| `has_transitional_rules` + `transitional_note` | IN | Legally meaningful on redaction scope. |
| `source_amendment_event_ids` | IN | Sorted ascending unique. Ties sig to events; swapping events invalidates sig. |
| `display_number` | IN | Seals `renumber` operations; a renamed provision must be re-signed. |
| `signed_at` | IN | Timestamps the attestation. |
| `signed_by` | IN | Identifies the attester; supports multi-reviewer v2 without recipe change. |

### 4.6 Timestamp format (pinned)

```python
signed_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
```

Seconds precision, literal `Z` suffix, no microseconds, no `+00:00`. Validator asserts regex `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$` on `signed_at`, `verified_at`, and all ledger `timestamp` fields.

### 4.7 Shared signing module

**`src/pit/signing.py`** is the single source of truth. Imported by: `scripts/review_server.py` (writer), `src/validate/pit_validator.py` (invariants), `src/render/pit_viewer.py` (build-time gate — §11.3), `scripts/revoke_adjudication.py` (§13), and test fixtures. API:

```python
def canonicalise_body_ar(text: str) -> str: ...
def canonicalise_body_en(text: str | None) -> str | None: ...
def extract_signed_fields(redaction: dict) -> dict: ...
def compute_signature(redaction: dict) -> str: ...
def verify_signature(redaction: dict) -> bool: ...
def RECIPE_VERSION() -> str:  # "nizamlex-redaction-v1"
```

### 4.8 Verification procedure

At every downstream consumer:

```python
if sig_version := redaction.get("_recipe_version", "v1"):
    expected = compute_signature(redaction)
    if expected != redaction["sha256_signed"]:
        raise SignatureMismatch(f"recipe={sig_version} verify failed")
```

PIT viewer refuses to render any `coverage_status: verified` redaction whose recomputed signature does not match. **This check runs at build time, not at page render in the browser** (§11.3). The browser never re-hashes.

---

## 5. UX architecture

### 5.1 Topology

```
┌──────────────────────────────────────┐
│   Static review_amendment.html       │   (served by review_server.py)
│   ─ Alpine-like vanilla JS (~100 LOC)│
│   ─ Reads ?token=<hex> from URL      │
│   ─ GETs via /api/*                  │
│   ─ POSTs with X-Review-Token header │
└──────────┬───────────────────────────┘
           │ HTTP 127.0.0.1:7181 (loopback only)
           │ CSRF: X-Review-Token + Host check
           │ Content-Type: application/json forces CORS preflight
┌──────────┴───────────────────────────┐
│   scripts/review_server.py           │
│   ─ GET  /                 → index HTML (with token embedded)
│   ─ GET  /api/state         → session snapshot (counts, progress, telemetry)
│   ─ GET  /api/next?filter   → next event + proposed redaction + sibling events in instrument
│   ─ GET  /api/event/{id}    → full event + proposed/prior redactions + event_sha256
│   ─ GET  /uqn/{issue}       → serves PDF (allowlisted; basename-only; no ../)
│   ─ GET  /uqn/{issue}-p{N}.png → serves PNG tile
│   ─ POST /api/adjudicate    → {event_id, decision, event_sha256, reason?}
│   ─ POST /api/shutdown      → graceful close
│   ─ ThreadingHTTPServer + threading.Lock serialising writes
└──────────┬───────────────────────────┘
           │ filesystem (journal-backed atomic writes per §3)
     data/pit/* + adjudications.jsonl
```

### 5.2 CSRF defences

Localhost binding is **not** sufficient against drive-by signing from other browser tabs (DNS rebinding, `text/plain` cross-origin POSTs bypass CORS preflight).

On server start:
- Generate `token = secrets.token_hex(32)`.
- Open browser via `webbrowser.open(f"http://127.0.0.1:7181/?token={token}")`.
- Embed token in served HTML as `<meta name="review-token" content="...">`.

Every `/api/*` endpoint:
- Must have `Host: 127.0.0.1:7181` (rejects DNS rebinding).
- POSTs must have `Content-Type: application/json` (forces CORS preflight).
- POSTs must carry `X-Review-Token: <token>` matching session token.
- GET of PDF/PNG also requires token in header (prevents resource enumeration).

~15 LOC in the server; zero UX friction.

### 5.3 Zero-framework rationale

Owner-maintenance over 2+ years is the first-class constraint. Framework churn is a liability; `http.server.ThreadingHTTPServer` + stdlib `secrets` + vanilla JS keeps the surface portable.

**Dependencies**: only `PyYAML` (already in project, for legacy `acts_registry.yaml`) and `pytest` (already in project).

### 5.4 Server lifetime

Ad-hoc per-session. Daemon rejected because:
- Lockfile held permanently blocks CLI/git/cron.
- Stale state after `git pull` + silent FK drift risk.
- Unauthenticated localhost surface open 24/7.

Owner invocation: `python3 scripts/review_server.py --act sa-vat-law`. Auto-opens browser, prompts terminal on completion.

### 5.5 stdlib http.server traps (pinned)

- `server.shutdown()` deadlocks when called from a request-handler thread; the `/api/shutdown` endpoint must spawn a thread to invoke it.
- `BaseHTTPRequestHandler.log_message` writes every request to stderr; override to route to `~/logs/nzml-081-review.log`.
- No Range-request support: prefer PNG tile for the left pane always; iframe-to-PDF is best-effort fallback only.
- Lockfile cleanup must be inside `try/finally` around `serve_forever` so SIGINT cleans up on Ctrl-C.

### 5.6 Concurrency

- Threaded server handles concurrent GETs (PDF/PNG download, event fetch) without blocking.
- A single process-global `threading.Lock` wraps the entire adjudicate critical section: `/api/adjudicate` acquires the lock around (validate → journal → ledger append → event rename → redaction rename → directory fsync → journal unlink). No concurrent write races even on double-click or browser retry.
- 409 idempotency check runs inside the lock.

---

## 6. Review UI spec

### 6.1 Layout

Two-pane. Left = "source of truth". Right = "diff + decision". Sticky status strip top; sticky decision bar bottom-right.

### 6.2 Left pane — source

- Umm Al-Qura issue header: issue number, Hijri date, Gregorian date. Clickable → downloads full issue PDF in a new tab.
- Embedded source image: PNG tile at `uqn_page_number` from the event (pre-rendered by NZML-085). Fallback to iframe of the PDF if no PNG exists (and warn banner).
- Decree metadata card: decree ID (e.g. `M/169`), kind (`royal_decree` / `royal_order` / etc.), effective Hijri + Gregorian.
- **pdftotext text layer**: OPT-IN only, hidden by default behind a toggle "Show OCR text (non-authoritative)". The visual scan is the sole primary reference; OCR drift risks owner reviewing garbled numerals/columns.
- When batching by `instrument_id` (§6.5), the left pane stays sticky across sibling events — one UQN look-up amortised over all paragraphs the decree touches.

### 6.3 Right pane — header strip

- `provision_id` → full article heading (e.g. "VAT Law M/113, Art. 21").
- `event_id`, `instrument_id`, `operation` (enact / replace / insert / delete / renumber), `amended_scope` (whole / para:1 / def:supplier / etc.).
- `extraction_method` badge (`haiku_v1` → amber, `pdftotext_v1` → blue, `manual` → gray).
- **N:1 state**: when the target redaction has >1 source event, header shows "1 of 2 source events verified" progress. Signing happens on approval of the **last** pending source event; prior approvals mark their event `verified: true` only (ledger: `amendment_event_verify` records, no `redaction_sign` yet).

### 6.4 Right pane — diff block

**Diff algorithm**: `difflib.SequenceMatcher(None, a, b, autojunk=False)` — **autojunk MUST be False** (Fable F6). Default `autojunk=True` treats items appearing in >1% of positions as junk; Arabic legal text saturated with و / في / من / على / التي would produce misaligned nonsense diffs precisely on long articles where review matters most.

**Tokenisation**: split on whitespace + punctuation, keeping punctuation as separate tokens (prevents whole-word false diffs on trailing punctuation).

**Two-layer matching** (match on normalised, render original):
1. Match tokens: NFKC + strip Tatweel/BOM/ZWSP/bidi (same as §4.1 steps 2-4) + strip Harakat + unify Alef variants (`ا`/`أ`/`إ`/`آ` → `ا`) + unify Yaa/Alif maqsura (`ي`/`ى` → `ي`).
2. Render tokens: original on-disk form (so the reader sees what the law actually says).

**Char-level second pass**: inside every replaced-token pair, run SequenceMatcher at character level — clitic changes like `والضريبة` ↔ `الضريبة` render as a one-letter edit instead of a full word swap.

### 6.5 Highlight overlays (applied at token level, before HTML assembly)

- **Digits**: `[0-9٠-٩۰-۹]` (ASCII, Arabic-Indic U+0660-0669, Extended Arabic-Indic U+06F0-06F9) — yellow background.
- **Dates**: patterns `1444/02/15`, `15/02/1444`, `2023-07-01`, plus Arabic-Indic forms with optional spaces around slashes and هـ suffix: `١٤٤٤ / ٢ / ١٥هـ` — orange background.
- **Percentages**: `\d+%`, `\d+٪`, plus spelled-out forms as token sequences: `خمسة بالمائة`, `في المائة`, `بالمئة` — pink background. (Historical VAT 5%→15% hike reads «من خمسة بالمائة إلى خمسة عشر بالمائة» — without this rule, zero highlight.)
- **Decree numbers**: `M/113`, `م/113`, `A/638`, `أ/638`, plus spaced forms `م / ١١٣` — purple background.
- **Arabic negation / repeal verbs**: standalone tokens (diacritic-insensitive match): `لا`, `غير`, `إلا`, `دون`, `ملغاة`, `يُحذف` / `يحذف`, `لن`, `ليس`, `باستثناء`, `يلغى`, `تلغى` — bright red underline. Catches semantic flips Haiku historically fumbles (repeal verbs matter more than past-tense `ملغاة` in amendment text).

Highlights are applied to **tokens** before the HTML is assembled. Regexing over rendered HTML would split tags when a highlight straddles a diff-span boundary.

### 6.6 Decision bar — deferred-commit flow

**No confirm dialog**. The 1-sec Enter-default confirm from v1 was habituation theatre (F10).

Instead: **deferred commit + 3-second undo toast**.

- `A` press → event enters "pending commit" state in server memory. Toast appears bottom-right: "Signed ev-00042 — [U]ndo (3s)". **No disk writes yet.**
- Next event auto-renders (so the owner can keep moving).
- After 3 seconds (or on explicit "Next" keypress), the server executes the §3.3 write transaction.
- Pressing `U` within the 3-second window cancels — pending state dropped, no writes, no yaml surgery.
- On tool shutdown or browser disconnect: a flush pass commits any pending events immediately; incomplete pending state is logged and surfaces as a warning at next startup.

Keyboard bindings:
- `A` — approve (deferred)
- `R` — reject (opens reason textarea; ≥10 char submit)
- `N` — skip to next without recording (Space is rebound because it scrolls the page + activates focused buttons — silent-skip trap, F11)
- `U` — undo pending commit (within 3s window)
- `?` — help modal
- `Esc` — close dialog / cancel
- JavaScript: `preventDefault` on all bound keys; suppress global shortcuts while reason textarea has focus.

### 6.7 Status strip (top)

- Progress: `event 7 of 42 · 3 approved · 1 rejected · 2 skipped · 36 remaining`.
- Session timer: wall-clock since start.
- Current act: `VAT Law M/113`.
- Current instrument: `M/169 (2026)` + batch progress within instrument.
- Skipped badge: events that have been skipped ≥3 times across sessions show "skipped ×N" badge — signals chronic blockage.

### 6.8 Rendering details

- Arabic shaping: let the browser do it (`dir="rtl"` + `lang="ar"` on relevant elements).
- Font: `Amiri` for Arabic body, system sans for chrome.
- Dark theme by default (global convention).

---

## 7. State machine

### 7.1 Event lifecycle

```
         unverified ──[approve]──> verified (deferred-commit → signed)
             │                      │
             │                      └─ marks event verified=true;
             │                         if all source_events for target redaction
             │                         are now verified → trigger redaction sign;
             │                         otherwise wait for sibling events.
             │
             ├──[reject]────────> rejection recorded in adjudications.jsonl
             │                      │
             │                      ├─ /api/next filters this event out by default
             │                      ├─ dependents in same provision timeline auto-deferred
             │                      ├─ PIT viewer surfaces gap-banner with reason
             │                      └─ redaction stays coverage_status=gap_unreconstructed
             │                         until re-extraction supersedes the event
             │
             ├──[skip]──────────> unchanged; re-presented next session (skipped-count++)
             │
             └──[supersede by re-extraction] → event marked status=superseded in ledger;
                 exits /api/next; prior rejection banners cleared
```

### 7.2 Redaction lifecycle

```
         staging/proposed/<id>.json      (written by NZML-085; read-only to tool)
                │
                │  (all source events approved)
                ▼
         canonical unsigned               (brief transient — same transaction as signing)
                │
                │  (approve of LAST source event)
                ▼
         signed (sha256_signed set,       ◀── sole writer: NZML-081
                 coverage_status=verified) ◀── read-only forever after, with
                                                exactly ONE exception below
                │
                │  (successor redaction signed)
                ▼
         signed + effective_to closed     (server-mediated null→date on effective_to
                                           fields only; NOT in hash; recorded as a
                                           ledger entry of record_type=redaction_sign
                                           on the successor)
                │
                │  (revocation triggered — §13)
                ▼
         revoked                          (sha256_signed cleared, coverage_status
                                           demoted to gap_unreconstructed; revocation
                                           record_type=revocation in ledger)
```

### 7.3 Server-side invariants (not only schema)

1. Cannot approve an event whose proposed_redaction fails the validator. Validator runs on proposed in-memory bundle BEFORE journal/write.
2. Cannot approve an event whose `quoted_amendment_text_ar` is empty.
3. Cannot approve an event whose `operation == renumber` lacks `from_display_number` + `to_display_number` (schema enforces; server echoes error).
4. Cannot re-approve an already-approved event (409 with `existing_hash`).
5. Cannot sign a redaction whose any predecessor in the time series is unsigned **unless** the predecessor was legitimately `gap_unreconstructed` (owner-acknowledged gap) AND the current event has `amended_scope: whole` with `operation: replace` or `enact`. Otherwise refused with "blocked by prov-X@YYYY-MM-DD (unsigned)".
6. Cannot submit `POST /api/adjudicate` whose `event_sha256` mismatches current on-disk event (409 "event re-extracted since page load; reload"). TOCTOU protection against stale tabs.
7. Signing fires only when **all** `source_amendment_event_ids` of the target redaction are `verified: true`. Interim approvals mark events verified without signing.

---

## 8. Failure modes & recovery

| Failure | Behaviour |
|---|---|
| Server crashes mid-write | Journal (§3.3) + reconciliation (§3.4). At most one incomplete tx on disk. |
| Browser disconnects during approve | `POST /api/adjudicate` idempotent by `event_id` + `event_sha256`. Replay returns 409. Deferred-commit toast window extends until explicit timeout. |
| Session interrupted (owner closes laptop) | Lockfile left behind. On next start, dead-PID auto-reclaim with banner. Pending deferred-commits flushed on graceful shutdown; on crash, reconciled from journal. |
| Adjudications.jsonl truncated at trailing line (crash during append) | Startup prompts: "truncate 1 partial record from crash at HH:MM? [y/N]". Clean recoverable shape (JSONL advantage over YAML). |
| Adjudications.jsonl corrupted mid-file | Fatal — refuse to start. Manual git recovery via `docs/g6-adjudication-recovery.md`. |
| Validator fails post-write | Cannot happen — validator runs BEFORE any rename. In-memory revert path removed. |
| `ENOSPC` during temp-file write | Caught before rename; return 500 with "disk full"; user alerted; nothing committed. |
| UQN PDF missing for an instrument | Left pane shows placeholder "source scan unavailable — see NZML-084 task"; owner can still approve on text-only evidence; adjudications records `source_scan_available: false`; banner warns. |
| UQN scan vs source PDF drift | Owner-facing: PNG tile is authoritative; pdftotext layer (if shown) is labelled non-authoritative; drift detected offline via UQN re-fetch + SHA-256 compare triggers a human-review workflow outside the tool. |
| Two servers started | Second refuses to start (EADDRINUSE on 7181). |
| Clock skew (signed_at in the future) | Server uses `datetime.now(timezone.utc)` with strict `%Y-%m-%dT%H:%M:%SZ`; no NTP checks (owner's workstation). Pinned in validator regex. |
| Owner approves wrong event (caught within 3s) | Press `U` — nothing written; event stays unverified. |
| Owner approves wrong event (caught after 3s) | Use revocation CLI (§13). Appends `record_type: revocation`; clears sig; demotes coverage_status. No manual yaml surgery. |
| Cross-fs rename | Server refuses to start if `data/pit/*` is not on the same filesystem as the temp-file target. |
| Thread race on `/api/adjudicate` | `threading.Lock` serialises the entire adjudicate critical section. 409 check runs inside the lock. |
| N:1 redaction with mixed verified/unverified source events | Permitted mid-review state. Signing waits. UI header shows progress. If a sibling event is rejected, the redaction cannot be signed until the extraction model supplies a corrected event (supersedes_event_id). |
| Re-extraction disagrees with signed redaction | NZML-085 is forbidden from mutating `verified: true` events or signed redactions; it writes `staging/drift_report.json` for owner triage. Revocation CLI is the only path to re-sign. |
| YAML control-char injection in reason | ASCII controls stripped on input (§3.5). |
| Adjudications out-of-order (owner skipped earlier events) | OK — ledger is temporal (by `timestamp`), not provision-sequential. `/api/next` resurfaces skipped events. |

Explicit non-recovery: there is no "edit a signed redaction" path. Signed-redaction immutability is a hard rule; revocation is the only exit.

---

## 9. Smoke test spec

Pre-shipping, all 7 scenarios must pass. Fixtures live in **one** location: `tests/fixtures/g6_synth/` (unified path — v1 draft had a typo across §9 steps).

1. **Happy path approve**: synthesise one event in `tests/fixtures/g6_synth/`. Start server pointing at fixture dir. Driver opens `localhost:7181`, presses A, waits 3s + commit. Assert: event `verified: true`, redaction `sha256_signed` matches independently computed hash, `adjudications.jsonl` has one new line.
2. **Happy path reject**: driver presses R + reason. Assert: no mutation to event verified field; adjudications has `record_type: event_reject` entry with reason.
3. **Idempotency**: approve same event twice. Second attempt returns 409 with `existing_hash`.
4. **Tampering detection**: approve, then externally overwrite `body_ar` in redaction file. Run `src/pit/signing.py::verify_signature` (via a **separately written minimal verifier** in `tests/independent_verifier.py`, NOT importing `canonical_json`). Assert: verifier fails loud. Rationale: importing the same canonical_json path would self-validate a recipe bug.
5. **Predecessor-unsigned block**: synthesise two redactions for the same provision; attempt to sign the later one while the earlier is unsigned. Server refuses with "blocked by prov-X@YYYY-MM-DD".
6. **Concurrent POST race**: fire two `POST /api/adjudicate` for the same event concurrently. Assert exactly one 200 + one 409.
7. **N:1 signing**: synthesise one redaction with two source events. Approve first event — assert event 1 `verified: true`, redaction still unsigned. Approve second event — assert both verified, redaction `sha256_signed` present.
8. **Crash recovery**: mid-transaction, kill the server process after journal write but before all renames complete. Restart — assert reconciliation reports the state cleanly.
9. **Arabic normalisation drift**: fixture with `body_ar` containing presentation-form ligatures `ﻻ` + Tatweel `ـ` + BOM `U+FEFF`. Write via canonicalise_body_ar + sign. Independently fetch the stored file, re-run normalisation; assert idempotence (second pass is a no-op).

Gate: all 9 pass before real VAT M/113 data touches the tool.

**Post-shipping**: quarterly re-run against the same fixture dir confirms no regression as validator/schema evolve.

---

## 10. Non-goals / deferred

- **Multi-reviewer disagreement** — v2 at earliest; requires a signatures-list data model.
- **Partial approve** (approve para:1 but reject para:2 inside a single event) — out. Events scoped via `amended_scope`; the fix is to produce multiple events at extraction time.
- **In-tool undo of a signed redaction** (after deferred-commit window closed) — out. Use revocation CLI (§13).
- **Bulk approve "all remaining of this instrument"** — explicitly refused. Removes the cognitive step the tool exists to enforce. Exception (owner, 2026-12-24, plan v2 short path): VAT Law articles that were never amended are approved as one batch on the BOE/ZATCA comparison report, `scripts/batch_approve.py`; amended articles are excluded.
- **Diff-explain mode** — nice-to-have; v1 just renders the diff.
- **Keyboard customisation** — fixed to A/R/N/U/Esc/?.
- **GSTC binding review** — see §11.2.
- **Browser-less headless mode** — no.
- **EN body signature** (`sha256_en_signed`) — future additive feature; v1 ships body_ar signature only. Rationale: MT QA cycle must not force owner re-sign of verified Arabic statutes.

---

## 11. Integration

### 11.1 NZML-085 (extraction) contract

NZML-085 writes amendment_events + staging proposed redactions. Event record format (upstream of NZML-081):

```json
{
  "event_id": "ev-00042",
  "instrument_id": "sa-vat-law:m169-2026",
  "provision_id": "sa-vat-law:art-21",
  "operation": "replace",
  "amended_scope": "para:2",
  "from_display_number": null,
  "to_display_number": null,
  "quoted_amendment_text_ar": "...",
  "extraction_method": "haiku_v1",
  "verified": false,
  "uqn_page_number": 7,
  "ingested_at": "2026-12-24T09:15:00Z",
  "supersedes_event_id": null,
  "extraction_run_id": "run-2026-12-24-abc123"
}
```

Plus a sidecar `data/pit/<act>/staging/proposed/<redaction_id>.json` carrying the fully-materialised proposed redaction body (NFKC-normalised per §4.1).

**Re-extraction / supersedence rules** (NZML-085 is forbidden from violating these):
1. Never mutate `verified: true` events or signed redactions. If a re-run disagrees with verified data, write a non-destructive `data/pit/<act>/staging/drift_report.json` for owner triage.
2. Re-extracted replacements for rejected/pending events carry `supersedes_event_id` + `extraction_run_id` and mark the superseded event `status: superseded` (new field on `amendment_events`, additive to schema) so it exits `/api/next` and clears prior rejection banners.
3. Staging path format: `data/pit/<act>/staging/proposed/<redaction_id>.json`. Separate from canonical `redactions/` until signed. Avoids collisions across events.

**Stale-tab TOCTOU protection** (closed by §7 invariant 6): every `/api/event/{id}` response includes `event_sha256` + `proposed_redaction_sha256`. `POST /api/adjudicate` requires these; mismatch → 409 "event re-extracted since page load; reload".

**Dependency order**: NZML-081 can be smoke-tested against synthetic fixtures without NZML-085 shipping. Implementation order: NZML-081 first → NZML-085 ships → first real review session.

### 11.2 NZML-087p (binding pilot) forward-compat

NZML-087p needs a review UI for `decision_provision_bindings`. Shape overlap with NZML-081:
- Both need source-pane (decision PDF vs UQN scan).
- Both need confirm-pane (binding has period/act dropdowns, not textual diff).
- Both append to `adjudications.jsonl` and both sign.

**v1 decisions that protect v2 factoring**:
- Polymorphic JSONL envelope (§3.5) accepts `record_type: decision_binding` without schema migration.
- Signing module API (§4.7) takes a dict + produces a hash; binding records will share it.
- `threading.Lock` in review_server generalises.

**Deferred for NZML-087p ship time**: factor to `scripts/review_core.py` providing (atomic-write, validator-smoke, adjudications-append, lockfile, CSRF token) primitives; `review_server.py` (events) and future `binding_server.py` (bindings) both import. Do not pre-build in v1.

### 11.3 NZML-090 (PIT viewer) consumption

**Build-time hash gate** (not browser-side). `src/render/pit_viewer.py` during `src/render/build.py` run:

1. Load every `coverage_status: verified` redaction.
2. For each: call `src/pit/signing.py::verify_signature`. On mismatch — **abort the build with exit code 7** ("signature verification failed; tampering or recipe drift"). Not a gap-banner; this is deployment-blocking.
3. For each: validate every `source_amendment_event_id` FK — event exists, `verified: true`, has matching `record_type: redaction_sign` entry in ledger with the current `sha256_signed`. On mismatch — abort build (dangling FK).
4. Only after both passes does the page render.

Browser never re-hashes. Cold-cache cost = zero on client. Owner cost = build fails loudly rather than ships wrong.

**Gap-banner rendering** (legitimate gaps, not sig failures):
- `coverage_status: gap_unreconstructed` → banner "no verified text for this period". Beneath the banner: **nothing** (no body_ar, no body_en). Only decree/date metadata and links to adjacent verified snapshots.
- `coverage_status: not_yet_enacted` → similar, with "not yet in force".
- Active rejection (ledger `record_type: event_reject` for an event referenced by the redaction's `source_amendment_event_ids`) → banner "last review rejected ev-NNNNN: <reason>". No body shown.

**Metadata embedded in rendered HTML**: `<meta name="git_commit" content="...">` + `<meta name="redaction_sha256_prefix" content="<first 16 chars>">` for auditable provenance.

### 11.4 NZML-091 (weekly ritual)

Cron fetches new UQN issues (Friday 09:00 UTC via Jeddah VM) → runs NZML-085 extraction → leaves events in `verified: false`.

**72h SLA + staleness watchdog**:
- Owner commits to a 72h processing window from NZML-091 completion notice.
- A lightweight watchdog (`scripts/check_pending_events.py`, run by cron at 73h post-ritual) alerts via `send_tg.py` on any `verified: false` event with `ingested_at` older than 72h.
- NZML-090 surfaces a non-destructive staleness banner on affected articles: "Decree M/XXX published YYYY-MM-DD — pending verification." Keeps readers aware that the currently-rendered text may be superseded; does not block rendering.
- Multi-week accumulation: NZML-085 keeps multi-week pending proposals ordered per `(provision_id, effective_from_gregorian)` in staging without clobbering earlier unverified proposals. Owner can batch two weeks of review in one session.

---

## 12. Session git protocol (NEW)

Appendix B (git ledger as second immutability enforcement) needs a protocol around the tool session. v1 draft left tree state undefined.

**Preflight** (run at `/api/state` first call per session; client displays as banner):
1. `pit_validator` full pass on `data/pit/`. Any failure → tool refuses to serve `/api/adjudicate` (read-only mode); banner tells owner to resolve.
2. `git status --porcelain data/pit/` — if dirty, warn "uncommitted changes in data/pit/; signing on top may be lost on revert". Owner acknowledges to proceed.

**Postflight** (shown after `/api/shutdown` or on browser close):
- End-of-session summary: N approved · M rejected · K skipped · elapsed time.
- Suggested commit message template:
  ```
  NZML-081 session YYYY-MM-DD: N signed, M rejected, K skipped

  Act: sa-vat-law
  Ledger entries: adj-NNNNN..adj-NNNNN+N
  Signed redactions: <list of redaction_ids>
  ```
- Terminal exits with instructions to `git add data/pit/ && git commit`.

No auto-commit. Tool never touches git itself (owner's commit discipline, not tool's).

---

## 13. Revocation + rollback (NEW)

Two distinct scales:

### 13.1 Per-redaction revocation

`scripts/revoke_adjudication.py --redaction-id <id> --reason <text>`:

- Appends immutable `record_type: revocation` ledger entry referencing `target_sha256_signed`.
- Clears signature fields on the redaction (`sha256_signed` → null, `signed_at` → null, `signed_by` → null).
- Demotes `coverage_status` to `gap_unreconstructed`.
- Optionally reverts the source events to `verified: false` (owner flag: `--unverify-events`).
- Runs `pit_validator` post-change; refuses to persist if invariants break.
- Zero manual ledger editing.

Use cases: wrong approval discovered after deferred-commit window closed; extractor shipped a bug and corrected extraction disagrees with signed text.

### 13.2 Site-wide 24h rollback-to-summary

Hard-rules section in CLAUDE.md commits to "24h revert to summary-mode on rollback triggers" (ZATCA/GSTC/MOJ/BoE notice, licensed-lawyer notice, PII discovery, regulatory change). NZML-081 integration:

- `data/pit/acts.json` gains `pit_render_mode: "full" | "summary_only"` per act.
- `summary_only` mode: NZML-090 renders only the pre-pivot summary pages for that act; signed PIT data stays in git untouched.
- Toggle is non-destructive — flip back to `"full"` restores rendering without re-signing.
- Change triggers a standard deploy (`python3 scripts/release.py`).

24h SLA is a deploy-cycle SLA, not a data-rewrite SLA. Signed redactions are never deleted.

---

## Appendix A — Keyboard & UI quick-reference

| Key | Action |
|---|---|
| `A` | Approve (3s deferred commit; `U` to undo within window) |
| `R` | Reject (reason prompt, ≥10 chars) |
| `N` | Next (skip; records to telemetry, surfaces as "skipped ×N" badge) |
| `U` | Undo pending commit (within 3s window) |
| `?` | Help modal |
| `Esc` | Close dialog / cancel |

Note: `Space` is intentionally unbound (browser-hostile — scrolls page + activates focused button, silent-skip trap).

## Appendix B — Out-of-band maintenance

- Signed-redaction immutability is enforced structurally (schema) + by git ledger (field changes require a commit). Git pre-commit hook enforcement is a separate task (NZML-080 deferred this outside the validator).
- Rotating `signed_by` identity (e.g. multi-owner v2) requires a schema v2 migration pass + re-sign of affected redactions. Documented as "known migration cost" in `docs/DEVIATIONS.md` on first signature.

## Appendix D — Telemetry schema

`~/logs/nzml-081-stats.jsonl` (outside git). One record per event action. Load-bearing for NZML-092 checkpoint go/no-go.

```json
{
  "timestamp":        "YYYY-MM-DDTHH:MM:SSZ",
  "session_id":       "<uuid4>",
  "event_id":         "ev-00042",
  "instrument_id":    "sa-vat-law:m169-2026",
  "operation":        "replace | enact | insert | delete | renumber",
  "amended_scope":    "whole | para:1 | def:supplier | ...",
  "body_ar_chars":    1234,
  "decision":         "approve | reject | skip | undo",
  "active_ms":        23400,
  "undo_used":        false
}
```

`active_ms` is idle-capped at 5 minutes (prevents coffee-break pollution). Segmented by `operation` and `amended_scope`, feeds the NZML-092 throughput measurement directly.

End draft v2.
