"""Save / Load snapshot routes.

Endpoints:
  POST   /api/saveload/save          – create a new snapshot
  GET    /api/saveload/list          – list available snapshots
  POST   /api/saveload/load          – restore a snapshot by name
  DELETE /api/saveload/<name>        – delete a snapshot

Snapshot layout  (database/snapshots/<name>/):
  meta.json           – {name, description, created_at, sim_time}
  sandbox.json        – sandbox state (time, weather, speed …)
  conversations.json  – conversation records list
  agents/             – one <AgentName>.json per agent
"""
from __future__ import annotations

import json
import os
import re
import shutil
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from flask import Blueprint, current_app, jsonify, request

from src.Utils import TimeUtils
from src.ws import broadcast_conversation_event

saveload_bp = Blueprint("saveload", __name__, url_prefix="/api/saveload")

# Global lock to prevent concurrent save/load operations from corrupting state
_saveload_lock = threading.RLock()

# ── helpers ─────────────────────────────────────────────────────────────────

def _snapshots_dir() -> Path:
    base = current_app.config.get("DATABASE_DIR")
    if base is None:
        base = Path(__file__).resolve().parent.parent.parent / "database"
    return Path(base) / "snapshots"


def _sanitize_name(name: str) -> str:
    """Allow only alphanumerics, dashes, underscores, dots (max 64 chars)."""
    name = re.sub(r"[^\w.\-]", "_", name)
    return name[:64]


def _auto_name(sim_time: Optional[str]) -> str:
    wall = datetime.now().strftime("%Y%m%d_%H%M%S")
    if sim_time:
        safe_st = re.sub(r"[:\s/\\]", "-", sim_time)[:20]
        return f"snapshot_{wall}_{safe_st}"
    return f"snapshot_{wall}"


def _snapshot_path(name: str) -> Path:
    return _snapshots_dir() / name


def _safe_agent_filename(agent_name: Any) -> str:
    """Return a filesystem-safe filename stem for an agent snapshot file."""
    raw = str(agent_name or "unknown").strip()
    if not raw:
        raw = "unknown"
    # Keep this stricter than snapshot names to avoid accidental path segments.
    cleaned = re.sub(r"[^A-Za-z0-9_.\-]", "_", raw)
    cleaned = cleaned.strip("._") or "unknown"
    return cleaned[:64]


def _normalize_conversations_payload(payload: Any) -> List[Dict[str, Any]]:
    """Normalize legacy/new conversation snapshot payload shapes into a list."""
    if payload is None:
        return []

    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]

    if isinstance(payload, dict):
        if isinstance(payload.get("conversations"), list):
            return [item for item in payload["conversations"] if isinstance(item, dict)]

        data = payload.get("data")
        if isinstance(data, dict) and isinstance(data.get("conversations"), list):
            return [item for item in data["conversations"] if isinstance(item, dict)]

    raise ValueError("Invalid conversations snapshot format")


def _prevalidate_snapshot(name: str) -> None:
    """Validate all JSON files before any state modification.
    
    Raises:
        FileNotFoundError: If snapshot directory doesn't exist
        json.JSONDecodeError: If any JSON file is malformed
        ValueError: If snapshot structure is invalid
    """
    snap_dir = _snapshot_path(name)
    if not snap_dir.exists():
        raise FileNotFoundError(f"Snapshot '{name}' not found")
    
    # Validate sandbox.json
    sandbox_file = snap_dir / "sandbox.json"
    if not sandbox_file.exists():
        raise FileNotFoundError(f"Snapshot '{name}' missing sandbox.json")
    with open(sandbox_file, "r", encoding="utf-8") as f:
        json.load(f)
    
    # Validate conversations.json
    conv_file = snap_dir / "conversations.json"
    if conv_file.exists():
        with open(conv_file, "r", encoding="utf-8") as f:
            payload = json.load(f)
            _normalize_conversations_payload(payload)  # Will raise ValueError if invalid
    
    # Validate all agent JSON files
    agents_dir = snap_dir / "agents"
    if agents_dir.exists():
        for agent_file in agents_dir.glob("*.json"):
            with open(agent_file, "r", encoding="utf-8") as f:
                json.load(f)


def _read_meta(snapshot_dir: Path) -> Optional[Dict[str, Any]]:
    meta_file = snapshot_dir / "meta.json"
    if not meta_file.exists():
        return None
    with open(meta_file, "r", encoding="utf-8") as f:
        return json.load(f)


def _list_snapshots() -> List[Dict[str, Any]]:
    sdir = _snapshots_dir()
    if not sdir.exists():
        return []
    result = []
    for entry in sorted(sdir.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if not entry.is_dir():
            continue
        # Skip any temp directories created by the atomic-write logic
        if entry.name.startswith("_tmp_"):
            continue
        meta = _read_meta(entry)
        if meta:
            result.append(meta)
        else:
            # Fallback: construct minimal meta from folder name
            result.append({
                "name": entry.name,
                "description": "",
                "created_at": "",
                "sim_time": "",
            })
    return result


def _save_snapshot(sandbox: Any, name: str, description: str) -> Dict[str, Any]:
    """Serialize sandbox state and write to disk atomically. Returns the meta dict.

    Writes everything to a temporary directory first, then renames it into place.
    This prevents a partially-written snapshot from appearing in the list if the
    process crashes mid-save.
    """
    final_dir = _snapshot_path(name)
    sdir = _snapshots_dir()
    sdir.mkdir(parents=True, exist_ok=True)

    # Use a sibling temp dir so that the rename is on the same filesystem (atomic).
    tmp_dir = sdir / f"_tmp_{name}"
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True)

    try:
        # ── 1. Collect full state from Sandbox ──────────────────────────────
        state = sandbox.snapshot()

        # ── 2. Write sandbox.json ────────────────────────────────────────────
        with open(tmp_dir / "sandbox.json", "w", encoding="utf-8") as f:
            json.dump(state["sandbox"], f, indent=2, ensure_ascii=False)

        # ── 3. Write conversations.json ──────────────────────────────────────
        with open(tmp_dir / "conversations.json", "w", encoding="utf-8") as f:
            json.dump(state["conversations"], f, indent=2, ensure_ascii=False)

        # ── 4. Write agents/<Name>.json ──────────────────────────────────────
        agents_dir = tmp_dir / "agents"
        agents_dir.mkdir(exist_ok=True)
        used_agent_filenames: set[str] = set()
        for agent_data in state["agents"]:
            base_name = _safe_agent_filename(agent_data.get("name", "unknown"))
            agent_id = agent_data.get("id")
            if agent_id is not None:
                base_name = f"{base_name}__{agent_id}"

            candidate = base_name
            suffix = 1
            while candidate in used_agent_filenames:
                suffix += 1
                candidate = f"{base_name}_{suffix}"
            used_agent_filenames.add(candidate)

            with open(agents_dir / f"{candidate}.json", "w", encoding="utf-8") as f:
                json.dump(agent_data, f, indent=2, ensure_ascii=False)

        # ── 5. Write meta.json (last – signals the snapshot is complete) ──────
        sim_time = state["sandbox"].get("current_time", "")
        meta: Dict[str, Any] = {
            "name": name,
            "description": description,
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            "sim_time": sim_time,
            "agent_count": len(state["agents"]),
            "conversation_count": len(state["conversations"]),
        }
        with open(tmp_dir / "meta.json", "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)

        # ── 6. Atomically replace the final directory ─────────────────────────
        if final_dir.exists():
            shutil.rmtree(final_dir)
        shutil.move(str(tmp_dir), str(final_dir))

    except Exception:
        # Clean up temp dir on failure so it never lingers in the snapshots folder
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise

    return meta


def _load_snapshot(sandbox: Any, name: str) -> None:
    """Read snapshot from disk and restore into sandbox.
    
    Validates all JSON files BEFORE any state modification to ensure consistency.
    """
    # Pre-validate all files before touching any state
    _prevalidate_snapshot(name)
    
    snap_dir = _snapshot_path(name)

    # ── Read sandbox.json ────────────────────────────────────────────────
    with open(snap_dir / "sandbox.json", "r", encoding="utf-8") as f:
        sandbox_state = json.load(f)

    # ── Read conversations.json ──────────────────────────────────────────
    conv_file = snap_dir / "conversations.json"
    conversations = []
    if conv_file.exists():
        with open(conv_file, "r", encoding="utf-8") as f:
            conversations = _normalize_conversations_payload(json.load(f))

    # ── Read agents/*.json ───────────────────────────────────────────────
    agents_dir = snap_dir / "agents"
    agents_data = []
    if agents_dir.exists():
        for agent_file in sorted(agents_dir.glob("*.json")):
            with open(agent_file, "r", encoding="utf-8") as f:
                agents_data.append(json.load(f))

    snapshot_dict = {
        "sandbox": sandbox_state,
        "conversations": conversations,
        "agents": agents_data,
    }

    sandbox.restore_snapshot(snapshot_dict)


# ── Route handlers ───────────────────────────────────────────────────────────

@saveload_bp.post("/save")
def save_snapshot():
    """Create a new named snapshot of the current simulation state.

    Request body (JSON, optional):
      {
        "name":        "<snapshot name>",   // optional — auto-generated if omitted
        "description": "..."                // optional
      }

    Response:
      { "data": { "name": "...", "meta": {...} }, "http_status": 200 }
    """
    sandbox = current_app.config["SANDBOX"]
    body = request.get_json(silent=True) or {}

    sim_time: str = ""
    try:
        sim_time = sandbox.get_current_time()
    except Exception:
        pass

    raw_name: str = body.get("name", "").strip()
    name = _sanitize_name(raw_name) if raw_name else _auto_name(sim_time)
    description: str = str(body.get("description", ""))[:200]

    # Avoid overwriting without explicit flag
    if _snapshot_path(name).exists() and not body.get("overwrite", False):
        return jsonify({
            "data": {
                "error": f"Snapshot '{name}' already exists. Pass overwrite=true to replace."
            },
            "timestamp": TimeUtils.get_current_time(),
            "http_status": 409,
        }), 409

    try:
        with _saveload_lock:
            meta = _save_snapshot(sandbox, name, description)
    except Exception as e:
        return jsonify({
            "data": {"error": str(e)},
            "timestamp": TimeUtils.get_current_time(),
            "http_status": 500,
        }), 500

    return jsonify({
        "data": {"name": name, "meta": meta},
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200,
    }), 200


@saveload_bp.get("/list")
def list_snapshots():
    """Return list of all saved snapshots (sorted newest first).

    Response:
      { "data": [ { "name", "description", "created_at", "sim_time", ... }, ... ] }
    """
    try:
        snapshots = _list_snapshots()
    except Exception as e:
        return jsonify({
            "data": {"error": str(e)},
            "timestamp": TimeUtils.get_current_time(),
            "http_status": 500,
        }), 500

    return jsonify({
        "data": snapshots,
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200,
    }), 200


@saveload_bp.post("/load")
def load_snapshot():
    """Restore simulation state from a saved snapshot.

    Request body (JSON):
      { "name": "<snapshot name>" }

    Response:
      { "data": { "name": "...", "restored": true }, "http_status": 200 }
    """
    sandbox = current_app.config["SANDBOX"]
    body = request.get_json(silent=True) or {}
    name = _sanitize_name(str(body.get("name", "")).strip())

    if not name:
        return jsonify({
            "data": {"error": "Missing 'name' field"},
            "timestamp": TimeUtils.get_current_time(),
            "http_status": 400,
        }), 400

    # Pause simulation during restore to avoid race conditions.
    # After restore, return to the pre-load running/paused state so load does not
    # unintentionally freeze or resume the simulation.
    was_paused = sandbox.is_paused()
    sandbox.set_paused(True)
    restore_error = None
    try:
        with _saveload_lock:
            _load_snapshot(sandbox, name)
    except FileNotFoundError as e:
        restore_error = e
    except Exception as e:
        restore_error = e
    finally:
        sandbox.set_paused(was_paused)

    if restore_error:
        if isinstance(restore_error, FileNotFoundError):
            return jsonify({
                "data": {"error": str(restore_error)},
                "timestamp": TimeUtils.get_current_time(),
                "http_status": 404,
            }), 404
        return jsonify({
            "data": {"error": str(restore_error)},
            "timestamp": TimeUtils.get_current_time(),
            "http_status": 500,
        }), 500

    sim_time = sandbox.get_current_time()
    try:
        broadcast_conversation_event("snapshot_loaded", {
            "name": name,
            "sim_time": sim_time,
        })
    except Exception:
        pass

    return jsonify({
        "data": {
            "name": name,
            "restored": True,
            "sim_time": sim_time,
        },
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200,
    }), 200


@saveload_bp.delete("/<name>")
def delete_snapshot(name: str):
    """Permanently delete a snapshot directory.

    Response:
      { "data": { "name": "...", "deleted": true }, "http_status": 200 }
    """
    clean_name = _sanitize_name(name)
    snap_dir = _snapshot_path(clean_name)

    if not snap_dir.exists():
        return jsonify({
            "data": {"error": f"Snapshot '{clean_name}' not found"},
            "timestamp": TimeUtils.get_current_time(),
            "http_status": 404,
        }), 404

    try:
        shutil.rmtree(snap_dir)
    except Exception as e:
        return jsonify({
            "data": {"error": str(e)},
            "timestamp": TimeUtils.get_current_time(),
            "http_status": 500,
        }), 500

    return jsonify({
        "data": {"name": clean_name, "deleted": True},
        "timestamp": TimeUtils.get_current_time(),
        "http_status": 200,
    }), 200
