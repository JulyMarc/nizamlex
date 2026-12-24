#!/usr/bin/env python3
"""NZML-081 G6 review tool — HTTP server.

Owner reviews Haiku-proposed amendment_events in a two-pane browser
UI; approvals promote events to `verified: true` and (when all source
events for a target redaction are verified) sign the redaction. See
docs/nzml-081-g6-review-tool-design.md for the full contract.

Design-doc section references:
  §3.1-3.4  I/O + journal + reconciliation
  §3.5      adjudications.jsonl envelope
  §4        signing recipe (handled by src/pit/signing.py)
  §5        topology + CSRF defences
  §6        UI spec (served HTML ships in scripts/review_amendment.html)
  §7        state machine
  §9        smoke scenarios

Not implemented in v1 (deferred to NZML-087p + v2):
  decision_binding adjudication, multi-reviewer disagreement,
  bulk approve.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import re
import secrets
import sys
import threading
import time
import traceback
import unicodedata
import webbrowser
from dataclasses import dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.pit.signing import (  # noqa: E402
    RECIPE_VERSION,
    canonicalise_body_ar,
    canonicalise_body_en,
    compute_signature,
    format_timestamp,
    is_valid_timestamp,
)
from src.validate.pit_schema import validate_bundle  # noqa: E402

DEFAULT_PORT = 7181
DEFERRED_COMMIT_SECONDS = 3.0
ASCII_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
HEX40_RE = re.compile(r"^[0-9a-f]{40}$")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")

LOG_PATH = Path.home() / "logs" / "nzml-081-review.log"


def log(msg: str) -> None:
    """Append-only log to ~/logs/nzml-081-review.log. Stdout as well
    so the terminal shows liveness during a session."""
    stamp = format_timestamp()
    line = f"[{stamp}] {msg}"
    print(line, file=sys.stderr, flush=True)
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a") as f:
            f.write(line + "\n")
    except OSError:
        pass


# ──────────────────────────────────────────────────────────────────
# State: lockfile, config, in-memory session
# ──────────────────────────────────────────────────────────────────


@dataclass
class ServerConfig:
    pit_dir: Path
    act_id: str
    port: int
    token: str
    git_commit: str  # 40 hex, HEAD at startup


@dataclass
class PendingCommit:
    """A deferred A-decision that will flush after DEFERRED_COMMIT_SECONDS
    unless cancelled via /api/undo."""
    event_id: str
    event_snapshot: dict  # the event as it will be mutated (verified=true)
    reason: str | None  # unused for approve
    created_at: float
    source_uqn_pdf_sha256: str | None
    timer: threading.Timer | None = None


@dataclass
class SessionState:
    """Everything the server accumulates in RAM. Guarded by ``lock``."""
    config: ServerConfig
    # Pending deferred commits keyed by event_id. Only one can be in
    # flight per event (409 if second A arrives).
    pending: dict[str, PendingCommit] = field(default_factory=dict)
    # In-memory mirror of amendment_events.json (full list).
    events: list[dict] = field(default_factory=list)
    # Mirror of redactions, keyed by redaction_id.
    redactions: dict[str, dict] = field(default_factory=dict)
    # Last adjudication_id written (for monotonic numbering).
    last_adj_counter: int = 0
    # Per-session counters.
    stats_approved: int = 0
    stats_rejected: int = 0
    stats_skipped: int = 0
    started_at: float = field(default_factory=time.time)
    validator_errors: list[str] = field(default_factory=list)


# ──────────────────────────────────────────────────────────────────
# Filesystem helpers
# ──────────────────────────────────────────────────────────────────


def _act_dir(cfg: ServerConfig) -> Path:
    return cfg.pit_dir / cfg.act_id


def _events_path(cfg: ServerConfig) -> Path:
    # Design §3.2 writes per-act amendment_events.json. In this v1 we
    # accept either per-act (preferred) or top-level amendment_events.json.
    per_act = _act_dir(cfg) / "amendment_events.json"
    if per_act.exists():
        return per_act
    return cfg.pit_dir / "amendment_events.json"


def _staging_dir(cfg: ServerConfig) -> Path:
    return _act_dir(cfg) / "staging" / "proposed"


def _redaction_path(cfg: ServerConfig, redaction_id: str) -> Path:
    """Compose the canonical per-act redaction path (design §3.2 + README).

    redaction_id = `<act>:<provision_id_tail>@<date>`. Basename drops the
    `<act>:` prefix to avoid literal colons on Windows/macOS Finder."""
    if ":" not in redaction_id:
        raise ValueError(f"malformed redaction_id (no act prefix): {redaction_id}")
    tail = redaction_id.split(":", 1)[1]
    provision_tail = tail.split("@", 1)[0]
    return _act_dir(cfg) / "redactions" / provision_tail / f"{tail}.json"


def _staging_redaction_path(cfg: ServerConfig, redaction_id: str) -> Path:
    tail = redaction_id.split(":", 1)[1] if ":" in redaction_id else redaction_id
    return _staging_dir(cfg) / f"{tail}.json"


def _ledger_path(cfg: ServerConfig) -> Path:
    return cfg.pit_dir / "adjudications.jsonl"


def _journal_path(cfg: ServerConfig) -> Path:
    return cfg.pit_dir / ".pending-tx.json"


def _lockfile_path(cfg: ServerConfig) -> Path:
    return cfg.pit_dir / ".review-session.lock"


def _hash_file(path: Path) -> str:
    """SHA-256 of file bytes, hex. Empty string for missing file."""
    if not path.exists():
        return ""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _hash_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _event_canonical_hash(event: dict) -> str:
    """Stable hash of an amendment_event for TOCTOU + ledger artifact_sha256.
    NOT the signing recipe — just a canonical JSON hash."""
    canonical = json.dumps(event, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return _hash_bytes(canonical.encode("utf-8"))


def _atomic_write(target: Path, content: bytes) -> None:
    """Write content to a sibling temp file, fsync, rename. Parent dir fsync too."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.parent / f".tmp.{os.getpid()}.{target.name}"
    with tmp.open("wb") as f:
        f.write(content)
        f.flush()
        os.fsync(f.fileno())
    os.rename(tmp, target)
    # fsync parent directory (ext4 ordered-mode safety).
    dir_fd = os.open(str(target.parent), os.O_RDONLY)
    try:
        os.fsync(dir_fd)
    finally:
        os.close(dir_fd)


def _same_filesystem(a: Path, b: Path) -> bool:
    try:
        return a.stat().st_dev == b.stat().st_dev
    except FileNotFoundError:
        return True  # creation path; caller already ensured parent exists


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with path.open() as f:
        return json.load(f)


# ──────────────────────────────────────────────────────────────────
# Lockfile — PID-based; dead-reclaim on startup
# ──────────────────────────────────────────────────────────────────


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def acquire_lock(cfg: ServerConfig) -> None:
    lock = _lockfile_path(cfg)
    if lock.exists():
        try:
            existing = json.loads(lock.read_text())
            pid = int(existing.get("pid", 0))
        except (json.JSONDecodeError, ValueError, OSError):
            pid = 0
        if pid and _pid_alive(pid):
            raise SystemExit(f"[review_server] refusing to start — live session already holds {lock} (pid {pid})")
        log(f"stale lockfile pid={pid}, reclaiming")
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(json.dumps({"pid": os.getpid(), "started_at": format_timestamp()}))


def release_lock(cfg: ServerConfig) -> None:
    try:
        _lockfile_path(cfg).unlink()
    except FileNotFoundError:
        pass


# ──────────────────────────────────────────────────────────────────
# Startup reconciliation (§3.4)
# ──────────────────────────────────────────────────────────────────


def _clean_stale_temps(pit_dir: Path) -> int:
    """Delete .tmp.<pid>.* orphans from earlier crashes. Returns count."""
    n = 0
    for p in pit_dir.rglob(".tmp.*"):
        try:
            p.unlink()
            n += 1
        except OSError:
            pass
    return n


def _reconcile_journal(cfg: ServerConfig) -> str:
    """Apply §3.4 journal reconciliation. Returns a status string.

    Raises SystemExit on mixed / fatal state — the operator must consult
    docs/g6-adjudication-recovery.md before restart."""
    journal = _journal_path(cfg)
    if not journal.exists():
        return "no journal"
    try:
        entries = json.loads(journal.read_text())
    except json.JSONDecodeError:
        raise SystemExit(
            f"[review_server] FATAL: corrupt journal {journal}; manual recovery required "
            "(docs/g6-adjudication-recovery.md)"
        )
    ops = entries.get("operations") or []
    all_before_match = True
    all_after_match = True
    for op in ops:
        live_hash = _hash_file(Path(op["file"]))
        if live_hash != op.get("sha256_before", ""):
            all_before_match = False
        if live_hash != op.get("sha256_after", ""):
            all_after_match = False
    if all_before_match:
        journal.unlink()
        return "journal discarded (pre-mutation crash)"
    if all_after_match:
        journal.unlink()
        return "journal resolved (post-mutation crash; mutations persisted)"
    raise SystemExit(
        f"[review_server] FATAL: mixed-state journal {journal}; manual recovery required "
        "(docs/g6-adjudication-recovery.md)"
    )


def _load_ledger_tail(cfg: ServerConfig, state: SessionState) -> None:
    """Replay adjudications.jsonl. Populates last_adj_counter + in-memory
    verified-event / signed-redaction flags for FK checks."""
    path = _ledger_path(cfg)
    if not path.exists():
        return
    max_counter = 0
    partial_tail = False
    with path.open() as f:
        for i, line in enumerate(f, 1):
            line = line.rstrip("\n")
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                if i > 0 and not line.endswith("}"):
                    partial_tail = True
                    break
                raise SystemExit(
                    f"[review_server] FATAL: adjudications.jsonl line {i} is not JSON; "
                    "manual recovery required (docs/g6-adjudication-recovery.md)"
                )
            aid = rec.get("adjudication_id") or ""
            if aid.startswith("adj-"):
                try:
                    max_counter = max(max_counter, int(aid.split("-", 1)[1]))
                except ValueError:
                    pass
    if partial_tail:
        log("WARNING: adjudications.jsonl has a partial trailing line; refusing to start")
        raise SystemExit(
            "[review_server] partial trailing ledger line — resolve manually "
            "(docs/g6-adjudication-recovery.md), or truncate the last line and restart"
        )
    state.last_adj_counter = max_counter


def startup_reconciliation(cfg: ServerConfig, state: SessionState) -> None:
    pit = cfg.pit_dir
    if not pit.exists():
        raise SystemExit(f"[review_server] pit_dir does not exist: {pit}")
    temps = _clean_stale_temps(pit)
    if temps:
        log(f"cleaned {temps} stale .tmp.* files")
    status = _reconcile_journal(cfg)
    log(f"journal reconciliation: {status}")
    # Cross-fs check: journal + ledger + events + redactions must share
    # the filesystem of the pit_dir so atomic rename stays atomic.
    for path in (_ledger_path(cfg), _events_path(cfg)):
        if path.exists() and not _same_filesystem(pit, path):
            raise SystemExit(
                f"[review_server] {path} is on a different filesystem than {pit}; "
                "atomic rename would degrade to copy+unlink"
            )
    _load_events_and_redactions(cfg, state)
    _load_ledger_tail(cfg, state)
    # Full validator pass — if something is dirty we refuse to serve
    # /api/adjudicate but can still serve read-only state.
    errors, _warnings = _run_validator(cfg)
    state.validator_errors = errors  # type: ignore[attr-defined]
    if errors:
        log(f"validator reports {len(errors)} error(s) — read-only mode")
    else:
        log("validator clean")


def _load_events_and_redactions(cfg: ServerConfig, state: SessionState) -> None:
    path = _events_path(cfg)
    if path.exists():
        data = _read_json(path, {})
        state.events = list(data.get("amendment_events") or [])
    # Per-act redactions subtree.
    red_root = _act_dir(cfg) / "redactions"
    if red_root.exists():
        for p in red_root.rglob("*.json"):
            try:
                rec = _read_json(p, None)
                if isinstance(rec, dict) and rec.get("redaction_id"):
                    state.redactions[rec["redaction_id"]] = rec
            except (OSError, json.JSONDecodeError):
                continue


def _run_validator(cfg: ServerConfig) -> tuple[list[str], list[str]]:
    """Validator on the current on-disk bundle."""
    bundle: dict[str, list[dict]] = {}
    for name in (
        "instruments",
        "provisions",
        "amendment_events",
        "redactions",
        "act_successions",
        "circular_bindings",
        "decision_provision_bindings",
    ):
        flat = cfg.pit_dir / f"{name}.json"
        if flat.exists():
            data = _read_json(flat, {})
            if isinstance(data, dict):
                bundle[name] = list(data.get(name) or [])
    # Per-act events merge
    per_act_events = _act_dir(cfg) / "amendment_events.json"
    if per_act_events.exists():
        data = _read_json(per_act_events, {})
        bundle.setdefault("amendment_events", []).extend(data.get("amendment_events") or [])
    # Per-act redactions
    red_root = _act_dir(cfg) / "redactions"
    if red_root.exists():
        reds = []
        for p in red_root.rglob("*.json"):
            try:
                rec = _read_json(p, None)
                if isinstance(rec, dict) and rec.get("redaction_id"):
                    reds.append(rec)
            except (OSError, json.JSONDecodeError):
                continue
        if reds:
            bundle.setdefault("redactions", []).extend(reds)
    return validate_bundle(bundle)


# ──────────────────────────────────────────────────────────────────
# Write transaction (§3.3)
# ──────────────────────────────────────────────────────────────────


@dataclass
class AdjudicationRecord:
    record_type: str
    subject_id: str
    decision: str
    reason: str | None
    artifact_sha256: str | None
    payload: dict
    source_uqn_pdf_sha256: str | None


def _strip_controls(s: str) -> str:
    return ASCII_CONTROL_RE.sub("", s)


def _build_ledger_line(
    cfg: ServerConfig,
    state: SessionState,
    rec: AdjudicationRecord,
) -> tuple[str, dict]:
    state.last_adj_counter += 1
    aid = f"adj-{state.last_adj_counter:08d}"
    payload = {
        "schema_version": 1,
        "adjudication_id": aid,
        "record_type": rec.record_type,
        "subject_id": rec.subject_id,
        "act_id": cfg.act_id,
        "timestamp": format_timestamp(),
        "reviewer": "owner",
        "decision": rec.decision,
        "reason": _strip_controls(rec.reason) if rec.reason else None,
        "evidence": {
            "source_uqn_pdf_sha256": rec.source_uqn_pdf_sha256,
            "base_git_commit": cfg.git_commit,
            "sig_version": RECIPE_VERSION,
        },
        "artifact_sha256": rec.artifact_sha256,
        "payload": rec.payload,
    }
    # JSONL: compact, trailing newline per record (not inside).
    line = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return line, payload


def _append_ledger(cfg: ServerConfig, line: str) -> None:
    path = _ledger_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(path), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, (line + "\n").encode("utf-8"))
        os.fsync(fd)
    finally:
        os.close(fd)


def _serialize_events(events: list[dict]) -> bytes:
    return (json.dumps(
        {"amendment_events": events},
        ensure_ascii=False,
        indent=2,
        sort_keys=False,
    ) + "\n").encode("utf-8")


def _serialize_redaction(redaction: dict) -> bytes:
    return (json.dumps(redaction, ensure_ascii=False, indent=2, sort_keys=False) + "\n").encode("utf-8")


def _write_journal(cfg: ServerConfig, operations: list[dict]) -> Path:
    journal = _journal_path(cfg)
    entry = {
        "tx_id": secrets.token_hex(8),
        "started_at": format_timestamp(),
        "operations": operations,
    }
    _atomic_write(journal, (json.dumps(entry, indent=2) + "\n").encode("utf-8"))
    return journal


def _execute_transaction(
    cfg: ServerConfig,
    state: SessionState,
    rec: AdjudicationRecord,
    event_mutations: list[dict] | None = None,
    redaction_writes: list[dict] | None = None,
) -> dict:
    """§3.3 transaction: journal → ledger → events → redactions → unlink.

    event_mutations: list of modified event dicts to write (full events.json).
    redaction_writes: list of {redaction_id, record} to materialise.

    Must be called inside state.lock.
    """
    operations: list[dict] = []
    events_path = _events_path(cfg)
    if event_mutations is not None:
        new_bytes = _serialize_events(event_mutations)
        operations.append({
            "file": str(events_path),
            "action": "overwrite",
            "sha256_before": _hash_file(events_path),
            "sha256_after": _hash_bytes(new_bytes),
        })
    red_payloads: list[tuple[Path, bytes]] = []
    for rw in redaction_writes or []:
        rid = rw["redaction_id"]
        new_record = rw["record"]
        rpath = _redaction_path(cfg, rid)
        rbytes = _serialize_redaction(new_record)
        operations.append({
            "file": str(rpath),
            "action": "overwrite",
            "sha256_before": _hash_file(rpath),
            "sha256_after": _hash_bytes(rbytes),
        })
        red_payloads.append((rpath, rbytes))

    # 1. Write journal (temp+fsync+rename handled inside).
    journal = _write_journal(cfg, operations)

    # 2. Build + append ledger line.
    ledger_line, ledger_payload = _build_ledger_line(cfg, state, rec)
    _append_ledger(cfg, ledger_line)

    # 3. Write events.json (overwrite atomically).
    if event_mutations is not None:
        _atomic_write(events_path, _serialize_events(event_mutations))
        state.events = event_mutations

    # 4. Write each redaction.
    for rpath, rbytes in red_payloads:
        _atomic_write(rpath, rbytes)
    for rw in redaction_writes or []:
        state.redactions[rw["redaction_id"]] = rw["record"]

    # 5. Unlink journal last — all state now consistent.
    try:
        journal.unlink()
    except FileNotFoundError:
        pass
    return ledger_payload


# ──────────────────────────────────────────────────────────────────
# Signing helper
# ──────────────────────────────────────────────────────────────────


def _load_proposed_redaction(cfg: ServerConfig, event: dict) -> dict | None:
    """Look up the staging proposed redaction corresponding to this event.
    In v1 we rely on a 1:1 convention (redaction_id derived from event's
    provision_id + target effective_from, both carried on the event)."""
    rid = event.get("target_redaction_id")
    if not rid:
        return None
    path = _staging_redaction_path(cfg, rid)
    if not path.exists():
        return None
    return _read_json(path, None)


def _all_source_events_verified(
    events: list[dict],
    redaction: dict,
    just_verified_event_id: str | None = None,
) -> bool:
    event_by_id = {ev["event_id"]: ev for ev in events if "event_id" in ev}
    for eid in redaction.get("source_amendment_event_ids") or []:
        ev = event_by_id.get(eid)
        if ev is None:
            return False
        if eid == just_verified_event_id:
            continue  # treated as verified in this transaction
        if not ev.get("verified"):
            return False
    return True


def _finalise_redaction(proposed: dict, signed_at: str) -> dict:
    """Produce the signed redaction record from the staging proposal."""
    rec = dict(proposed)
    rec["coverage_status"] = "verified"
    body_ar = rec.get("body_ar") or ""
    rec["body_ar"] = canonicalise_body_ar(body_ar)
    if rec.get("body_en") is not None:
        rec["body_en"] = canonicalise_body_en(rec["body_en"])
    src_ids = list(rec.get("source_amendment_event_ids") or [])
    rec["source_amendment_event_ids"] = sorted(set(src_ids))
    rec["signed_at"] = signed_at
    rec["signed_by"] = "owner"
    rec["sha256_signed"] = compute_signature(rec)
    return rec


# ──────────────────────────────────────────────────────────────────
# Diff rendering (§6.4 — SequenceMatcher autojunk=False + two-layer)
# ──────────────────────────────────────────────────────────────────

# Tokenise: split on whitespace, keep punctuation as separate tokens.
_TOKENISE_RE = re.compile(r"\s+|[،.؟!؛:\"«»()\[\]{}/]", re.UNICODE)

# Alef variants collapsed to bare alef; Yaa/Alif maqsura collapsed.
_ALEF_VARIANTS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي"})
_HARAKAT_RE = re.compile(r"[ً-ْٰ]")

# Tatweel + invisible controls (duplicates signing.py set but local for
# speed; both keep the same characters in strip sets).
_DIFF_STRIP = str.maketrans("", "", "ـ﻿​‎‏؜‪‫‬‭‮⁦⁧⁨⁩")


def _tokenise(text: str) -> list[str]:
    """Split text into tokens for diffing. Empty strings dropped."""
    if not text:
        return []
    out: list[str] = []
    pos = 0
    for m in _TOKENISE_RE.finditer(text):
        if m.start() > pos:
            out.append(text[pos:m.start()])
        delim = m.group()
        if delim.strip():  # keep punctuation tokens
            out.append(delim)
        pos = m.end()
    if pos < len(text):
        out.append(text[pos:])
    return out


def _normalise_token(tok: str) -> str:
    """Match-layer normalisation: NFKC + strip Tatweel/BOM/bidi + strip
    Harakat + unify Alef/Yaa variants. Rendering keeps the original."""
    tok = unicodedata.normalize("NFKC", tok)
    tok = tok.translate(_DIFF_STRIP)
    tok = _HARAKAT_RE.sub("", tok)
    tok = tok.translate(_ALEF_VARIANTS)
    return tok


def compute_diff(before: str | None, after: str | None) -> list[dict]:
    """Return a list of diff blocks for two-pane diff rendering.

    Block shape: {"op": "equal|insert|delete|replace", "a": [tokens],
    "b": [tokens], "char_pairs": [[char_op, text], ...]?}. char_pairs
    only on `replace` blocks (§6.4 char-level second pass).
    """
    a_tokens = _tokenise(before or "")
    b_tokens = _tokenise(after or "")
    a_norm = [_normalise_token(t) for t in a_tokens]
    b_norm = [_normalise_token(t) for t in b_tokens]
    sm = difflib.SequenceMatcher(None, a_norm, b_norm, autojunk=False)
    out: list[dict] = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        block: dict = {"op": op, "a": a_tokens[i1:i2], "b": b_tokens[j1:j2]}
        if op == "replace":
            # Char-level second pass per paired token (shortest alignment).
            pairs = min(i2 - i1, j2 - j1)
            char_pairs = []
            for k in range(pairs):
                a_tok = a_tokens[i1 + k]
                b_tok = b_tokens[j1 + k]
                char_sm = difflib.SequenceMatcher(None, a_tok, b_tok, autojunk=False)
                char_pairs.append({
                    "a": a_tok,
                    "b": b_tok,
                    "ops": [
                        {"op": co, "a": a_tok[ci1:ci2], "b": b_tok[cj1:cj2]}
                        for co, ci1, ci2, cj1, cj2 in char_sm.get_opcodes()
                    ],
                })
            if char_pairs:
                block["char_pairs"] = char_pairs
        out.append(block)
    return out


# ──────────────────────────────────────────────────────────────────
# Deferred-commit manager (§6.6)
# ──────────────────────────────────────────────────────────────────


class DeferredCommitManager:
    """Owns pending A-decisions. Thread-safe via SessionState.lock."""

    def __init__(self, cfg: ServerConfig, state: SessionState, lock: threading.Lock):
        self.cfg = cfg
        self.state = state
        self.lock = lock

    def enqueue(self, event_id: str, event_hash: str, source_pdf_sha256: str | None) -> dict:
        """Schedule a flush in DEFERRED_COMMIT_SECONDS. Caller holds lock."""
        if event_id in self.state.pending:
            return {"ok": False, "code": 409, "error": "already pending"}
        event = _find_event(self.state, event_id)
        if event is None:
            return {"ok": False, "code": 404, "error": "unknown event"}
        if _event_canonical_hash(event) != event_hash:
            return {"ok": False, "code": 409, "error": "event changed since page load (TOCTOU)"}
        pc = PendingCommit(
            event_id=event_id,
            event_snapshot=event,
            reason=None,
            created_at=time.time(),
            source_uqn_pdf_sha256=source_pdf_sha256,
        )
        t = threading.Timer(DEFERRED_COMMIT_SECONDS, self._flush_one, args=[event_id])
        t.daemon = True
        pc.timer = t
        self.state.pending[event_id] = pc
        t.start()
        return {"ok": True, "pending_commit_window_seconds": DEFERRED_COMMIT_SECONDS}

    def undo(self, event_id: str) -> dict:
        pc = self.state.pending.pop(event_id, None)
        if pc is None:
            return {"ok": False, "code": 404, "error": "no pending commit for event"}
        if pc.timer:
            pc.timer.cancel()
        return {"ok": True}

    def flush_all(self) -> None:
        with self.lock:
            ids = list(self.state.pending.keys())
        for eid in ids:
            self._flush_one(eid)

    def _flush_one(self, event_id: str) -> None:
        with self.lock:
            pc = self.state.pending.pop(event_id, None)
            if pc is None:
                return
            try:
                self._commit_locked(pc)
            except Exception:  # noqa: BLE001
                log(f"deferred commit FAILED for {event_id}: {traceback.format_exc()}")

    def _commit_locked(self, pc: PendingCommit) -> None:
        """Perform the write transaction. Lock already held by caller."""
        event = _find_event(self.state, pc.event_id)
        if event is None:
            log(f"deferred commit for {pc.event_id}: event vanished; skip")
            return
        if _event_canonical_hash(event) != _event_canonical_hash(pc.event_snapshot):
            log(f"deferred commit for {pc.event_id}: event mutated since enqueue; skip (safety)")
            return
        # Promote the event to verified=true.
        mutated_events = []
        for ev in self.state.events:
            if ev.get("event_id") == pc.event_id:
                new = dict(ev)
                signed_at = format_timestamp()
                new["verified"] = True
                new["verified_by"] = "owner"
                new["verified_at"] = signed_at
                mutated_events.append(new)
            else:
                mutated_events.append(ev)
        # Look up the proposed redaction for signing if all sibling
        # source events are verified.
        redaction_writes: list[dict] = []
        proposed = _load_proposed_redaction(self.cfg, event)
        signed_now = False
        if proposed is not None and _all_source_events_verified(
            mutated_events,
            proposed,
            just_verified_event_id=pc.event_id,
        ):
            signed = _finalise_redaction(proposed, format_timestamp())
            redaction_writes.append({"redaction_id": signed["redaction_id"], "record": signed})
            signed_now = True
        # Primary ledger record = verify
        rec = AdjudicationRecord(
            record_type="amendment_event_verify",
            subject_id=pc.event_id,
            decision="approve",
            reason=None,
            artifact_sha256=_event_canonical_hash(event),
            payload={"event_id": pc.event_id},
            source_uqn_pdf_sha256=pc.source_uqn_pdf_sha256,
        )
        _execute_transaction(
            self.cfg,
            self.state,
            rec,
            event_mutations=mutated_events,
            redaction_writes=redaction_writes,
        )
        # Second ledger line for the sign event, if one triggered. We
        # append this separately to keep each ledger record standalone.
        if signed_now:
            signed_rec = redaction_writes[0]["record"]
            sign_rec = AdjudicationRecord(
                record_type="redaction_sign",
                subject_id=signed_rec["redaction_id"],
                decision="approve",
                reason=None,
                artifact_sha256=signed_rec["sha256_signed"],
                payload={
                    "redaction_id": signed_rec["redaction_id"],
                    "source_amendment_event_ids": signed_rec["source_amendment_event_ids"],
                },
                source_uqn_pdf_sha256=pc.source_uqn_pdf_sha256,
            )
            line, _payload = _build_ledger_line(self.cfg, self.state, sign_rec)
            _append_ledger(self.cfg, line)
        self.state.stats_approved += 1
        log(f"approved {pc.event_id}" + ("; signed" if signed_now else "; sibling-wait"))


def _find_event(state: SessionState, event_id: str) -> dict | None:
    for ev in state.events:
        if ev.get("event_id") == event_id:
            return ev
    return None


# ──────────────────────────────────────────────────────────────────
# HTTP server
# ──────────────────────────────────────────────────────────────────


HTML_PATH = ROOT / "scripts" / "review_amendment.html"


class ReviewHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, cfg: ServerConfig, state: SessionState):
        self.cfg = cfg
        self.state = state
        self.state_lock = threading.Lock()
        self.deferred = DeferredCommitManager(cfg, state, self.state_lock)
        super().__init__(("127.0.0.1", cfg.port), ReviewHandler)


class ReviewHandler(BaseHTTPRequestHandler):
    server: ReviewHTTPServer  # type: ignore[assignment]

    def log_message(self, format: str, *args: Any) -> None:
        log("http: " + (format % args))

    # --- helpers ---

    def _json(self, status: HTTPStatus, data: Any) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status.value)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _text(self, status: HTTPStatus, body: bytes, content_type: str = "text/plain; charset=utf-8") -> None:
        self.send_response(status.value)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _check_host(self) -> bool:
        """Rejects DNS rebinding: only accept Host: 127.0.0.1:<port>."""
        host = self.headers.get("Host", "")
        expected = f"127.0.0.1:{self.server.cfg.port}"
        return host == expected

    def _check_token(self, require_header: bool) -> bool:
        """If require_header=True, the X-Review-Token must match.
        Otherwise the query-string ?token=... is accepted (for GET pages)."""
        if require_header:
            tok = self.headers.get("X-Review-Token", "")
        else:
            qs = self.path.split("?", 1)[1] if "?" in self.path else ""
            tok = ""
            for part in qs.split("&"):
                if part.startswith("token="):
                    tok = part[len("token="):]
                    break
        return secrets.compare_digest(tok, self.server.cfg.token)

    def _read_body(self) -> bytes:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return b""
        if length <= 0:
            return b""
        return self.rfile.read(length)

    # --- GET ---

    def do_GET(self) -> None:  # noqa: N802
        if not self._check_host():
            self._json(HTTPStatus.FORBIDDEN, {"error": "bad host header"})
            return
        path = self.path.split("?", 1)[0]
        if path == "/":
            if not self._check_token(require_header=False):
                self._json(HTTPStatus.FORBIDDEN, {"error": "missing or invalid token"})
                return
            self._serve_index()
            return
        if path == "/api/state":
            if not self._check_token(require_header=True):
                self._json(HTTPStatus.FORBIDDEN, {"error": "missing or invalid token"})
                return
            self._api_state()
            return
        if path == "/api/next":
            if not self._check_token(require_header=True):
                self._json(HTTPStatus.FORBIDDEN, {"error": "missing or invalid token"})
                return
            self._api_next()
            return
        m = re.match(r"^/api/event/([^/]+)$", path)
        if m:
            if not self._check_token(require_header=True):
                self._json(HTTPStatus.FORBIDDEN, {"error": "missing or invalid token"})
                return
            self._api_event(m.group(1))
            return
        self._json(HTTPStatus.NOT_FOUND, {"error": "unknown route"})

    def _serve_index(self) -> None:
        if not HTML_PATH.exists():
            self._text(HTTPStatus.OK, b"<html><body>review UI not built yet; see scripts/review_amendment.html</body></html>",
                       content_type="text/html; charset=utf-8")
            return
        html = HTML_PATH.read_text()
        html = html.replace("__REVIEW_TOKEN__", self.server.cfg.token)
        html = html.replace("__ACT_ID__", self.server.cfg.act_id)
        self._text(HTTPStatus.OK, html.encode("utf-8"), content_type="text/html; charset=utf-8")

    def _api_state(self) -> None:
        with self.server.state_lock:
            s = self.server.state
            payload = {
                "act_id": s.config.act_id,
                "git_commit": s.config.git_commit,
                "sig_version": RECIPE_VERSION,
                "validator_errors": list(getattr(s, "validator_errors", []))[:50],
                "readonly": bool(getattr(s, "validator_errors", [])),
                "counts": {
                    "approved": s.stats_approved,
                    "rejected": s.stats_rejected,
                    "skipped": s.stats_skipped,
                    "pending": len(s.pending),
                    "total_events": len(s.events),
                    "unverified_events": sum(1 for ev in s.events if not ev.get("verified")),
                },
                "started_at_unix": s.started_at,
            }
        self._json(HTTPStatus.OK, payload)

    def _api_next(self) -> None:
        with self.server.state_lock:
            for ev in self.server.state.events:
                if ev.get("verified"):
                    continue
                if ev.get("event_id") in self.server.state.pending:
                    continue
                payload = self._event_payload(ev)
                self._json(HTTPStatus.OK, payload)
                return
        self._json(HTTPStatus.OK, {"done": True})

    def _api_event(self, event_id: str) -> None:
        with self.server.state_lock:
            ev = _find_event(self.server.state, event_id)
            if ev is None:
                self._json(HTTPStatus.NOT_FOUND, {"error": "event not found"})
                return
            self._json(HTTPStatus.OK, self._event_payload(ev))

    def _event_payload(self, ev: dict) -> dict:
        cfg = self.server.cfg
        proposed = _load_proposed_redaction(cfg, ev)
        proposed_hash = _event_canonical_hash(proposed) if proposed else None
        prior_redaction = None
        if proposed:
            pid = proposed.get("provision_id")
            if pid:
                siblings = [r for r in self.server.state.redactions.values() if r.get("provision_id") == pid]
                siblings.sort(key=lambda r: r.get("effective_from_gregorian") or "")
                for r in siblings:
                    if (r.get("effective_from_gregorian") or "") < (proposed.get("effective_from_gregorian") or ""):
                        prior_redaction = r
        prior_body = (prior_redaction or {}).get("body_ar") or ""
        proposed_body = (proposed or {}).get("body_ar") or ""
        diff_blocks = compute_diff(prior_body, proposed_body) if (prior_body or proposed_body) else []
        return {
            "event": ev,
            "event_sha256": _event_canonical_hash(ev),
            "proposed_redaction": proposed,
            "proposed_redaction_sha256": proposed_hash,
            "prior_redaction": prior_redaction,
            "diff_blocks": diff_blocks,
            "sig_version": RECIPE_VERSION,
        }

    # --- POST ---

    def do_POST(self) -> None:  # noqa: N802
        if not self._check_host():
            self._json(HTTPStatus.FORBIDDEN, {"error": "bad host header"})
            return
        if self.headers.get("Content-Type", "").split(";", 1)[0].strip() != "application/json":
            self._json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "Content-Type must be application/json"})
            return
        if not self._check_token(require_header=True):
            self._json(HTTPStatus.FORBIDDEN, {"error": "missing or invalid token"})
            return
        try:
            body = self._read_body()
            data = json.loads(body.decode("utf-8")) if body else {}
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._json(HTTPStatus.BAD_REQUEST, {"error": f"malformed body: {exc}"})
            return
        path = self.path.split("?", 1)[0]
        if path == "/api/adjudicate":
            self._api_adjudicate(data)
            return
        if path == "/api/undo":
            self._api_undo(data)
            return
        if path == "/api/shutdown":
            self._api_shutdown()
            return
        self._json(HTTPStatus.NOT_FOUND, {"error": "unknown route"})

    def _api_adjudicate(self, data: dict) -> None:
        if getattr(self.server.state, "validator_errors", []):
            self._json(HTTPStatus.CONFLICT, {"error": "validator dirty — read-only mode; resolve data/pit/ errors first"})
            return
        event_id = data.get("event_id")
        decision = data.get("decision")
        event_sha256 = data.get("event_sha256")
        if not isinstance(event_id, str) or not isinstance(decision, str):
            self._json(HTTPStatus.BAD_REQUEST, {"error": "event_id + decision required (strings)"})
            return
        if decision not in ("approve", "reject", "skip"):
            self._json(HTTPStatus.BAD_REQUEST, {"error": "decision must be approve|reject|skip"})
            return
        with self.server.state_lock:
            ev = _find_event(self.server.state, event_id)
            if ev is None:
                self._json(HTTPStatus.NOT_FOUND, {"error": "event not found"})
                return
            if ev.get("verified"):
                self._json(HTTPStatus.CONFLICT, {
                    "error": "already verified",
                    "existing_hash": _event_canonical_hash(ev),
                })
                return
            if not isinstance(event_sha256, str) or event_sha256 != _event_canonical_hash(ev):
                self._json(HTTPStatus.CONFLICT, {
                    "error": "event re-extracted since page load; reload",
                })
                return
            source_pdf = data.get("source_uqn_pdf_sha256")
            if source_pdf is not None and (not isinstance(source_pdf, str) or not HEX64_RE.match(source_pdf)):
                self._json(HTTPStatus.BAD_REQUEST, {"error": "source_uqn_pdf_sha256 must be 64-char hex or null"})
                return
            if decision == "approve":
                result = self.server.deferred.enqueue(event_id, event_sha256, source_pdf)
                code = HTTPStatus.OK if result.get("ok") else HTTPStatus(result.get("code", 409))
                self._json(code, result)
                return
            if decision == "reject":
                reason = data.get("reason") or ""
                reason = _strip_controls(str(reason))
                if len(reason) < 10:
                    self._json(HTTPStatus.BAD_REQUEST, {"error": "reject reason required, >= 10 chars"})
                    return
                rec = AdjudicationRecord(
                    record_type="event_reject",
                    subject_id=event_id,
                    decision="reject",
                    reason=reason,
                    artifact_sha256=_event_canonical_hash(ev),
                    payload={"event_id": event_id, "suggested_fix": data.get("suggested_fix")},
                    source_uqn_pdf_sha256=source_pdf,
                )
                payload = _execute_transaction(self.server.cfg, self.server.state, rec)
                self.server.state.stats_rejected += 1
                self._json(HTTPStatus.OK, {"ok": True, "adjudication_id": payload["adjudication_id"]})
                return
            # skip
            rec = AdjudicationRecord(
                record_type="skip",
                subject_id=event_id,
                decision="skip",
                reason=None,
                artifact_sha256=None,
                payload={"event_id": event_id},
                source_uqn_pdf_sha256=source_pdf,
            )
            payload = _execute_transaction(self.server.cfg, self.server.state, rec)
            self.server.state.stats_skipped += 1
            self._json(HTTPStatus.OK, {"ok": True, "adjudication_id": payload["adjudication_id"]})

    def _api_undo(self, data: dict) -> None:
        event_id = data.get("event_id")
        if not isinstance(event_id, str):
            self._json(HTTPStatus.BAD_REQUEST, {"error": "event_id required"})
            return
        with self.server.state_lock:
            result = self.server.deferred.undo(event_id)
        code = HTTPStatus.OK if result.get("ok") else HTTPStatus(result.get("code", 404))
        self._json(code, result)

    def _api_shutdown(self) -> None:
        self._json(HTTPStatus.OK, {"ok": True, "message": "shutdown initiated"})
        # http.server.shutdown() deadlocks when called from a request thread.
        threading.Thread(target=self.server.shutdown, daemon=True).start()


# ──────────────────────────────────────────────────────────────────
# Git helper
# ──────────────────────────────────────────────────────────────────


def _git_head(repo_root: Path) -> str:
    import subprocess
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo_root, stderr=subprocess.DEVNULL
        )
        commit = out.decode().strip()
        if HEX40_RE.match(commit):
            return commit
    except (OSError, subprocess.CalledProcessError):
        pass
    return "0" * 40


# ──────────────────────────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────────────────────────


def build_server(pit_dir: Path, act_id: str, port: int = DEFAULT_PORT, open_browser: bool = True) -> ReviewHTTPServer:
    token = secrets.token_hex(32)
    git_commit = _git_head(ROOT)
    cfg = ServerConfig(
        pit_dir=pit_dir.resolve(),
        act_id=act_id,
        port=port,
        token=token,
        git_commit=git_commit,
    )
    state = SessionState(config=cfg)
    acquire_lock(cfg)
    startup_reconciliation(cfg, state)
    httpd = ReviewHTTPServer(cfg, state)
    # When port=0 is passed the OS picks the port; reflect that back into cfg.
    cfg.port = httpd.server_address[1]
    log(f"listening on http://127.0.0.1:{cfg.port}/?token={cfg.token[:8]}… (act={act_id})")
    if open_browser:
        try:
            webbrowser.open(f"http://127.0.0.1:{cfg.port}/?token={cfg.token}")
        except Exception:  # noqa: BLE001
            pass
    return httpd


def main() -> int:
    ap = argparse.ArgumentParser(description="NZML-081 G6 review server")
    ap.add_argument("--act", required=True, help="act_id (e.g. sa-vat-law)")
    ap.add_argument("--pit-dir", default=str(ROOT / "data" / "pit"), help="data/pit root")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    pit = Path(args.pit_dir)
    httpd = build_server(pit, args.act, args.port, open_browser=not args.no_browser)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        log("SIGINT — flushing pending commits and shutting down")
    finally:
        httpd.deferred.flush_all()
        try:
            httpd.server_close()
        finally:
            release_lock(httpd.cfg)
    _print_postflight(httpd.state)
    return 0


def _print_postflight(state: SessionState) -> None:
    elapsed = int(time.time() - state.started_at)
    print("\n── session summary ──")
    print(f"act_id:   {state.config.act_id}")
    print(f"approved: {state.stats_approved}")
    print(f"rejected: {state.stats_rejected}")
    print(f"skipped:  {state.stats_skipped}")
    print(f"elapsed:  {elapsed}s")
    print(f"\ngit add data/pit/ && git commit -m 'NZML-081 session: ...'")


if __name__ == "__main__":
    sys.exit(main())
