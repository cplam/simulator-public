"""Tests for the save / load snapshot feature.

Coverage:
  1. POST  /api/saveload/save   – creates snapshot on disk
  2. GET   /api/saveload/list   – returns snapshot metadata list
  3. POST  /api/saveload/load   – restores sandbox state from snapshot
  4. DELETE /api/saveload/<name> – removes snapshot directory
  5. Sandbox.snapshot()          – serializes full state to dict
  6. Sandbox.restore_snapshot()  – restores state in-memory correctly
  7. Duplicate-name guard (409)
  8. Load of nonexistent snapshot (404)
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import pytest

# ── make sure backend root is on path ──────────────────────────────────────
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("SIM_DISABLE_EMBEDDINGS", "1")
os.environ.setdefault("SIM_DISABLE_AUTOPLAN", "1")

from src.routes.saveload import _normalize_conversations_payload, _safe_agent_filename

# ── Fixtures ────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def app():
    from app import app as flask_app
    return flask_app


@pytest.fixture(scope="module")
def client(app):
    return app.test_client()


@pytest.fixture(scope="module")
def sandbox(app):
    return app.config["SANDBOX"]


@pytest.fixture(autouse=True)
def cleanup_test_snapshots(app):
    """Remove any snapshots whose names start with '_test_' after each test."""
    yield
    try:
        from src.routes.saveload import _snapshots_dir
        with app.app_context():
            sdir = _snapshots_dir()
            if sdir.exists():
                for entry in sdir.iterdir():
                    if entry.name.startswith("_test_"):
                        shutil.rmtree(entry, ignore_errors=True)
    except Exception:
        pass


# ── Unit tests: Sandbox.snapshot() / restore_snapshot() ────────────────────

class TestSandboxSnapshot:
    """Pure unit tests that exercise snapshot/restore without HTTP."""

    def test_snapshot_returns_required_keys(self, sandbox):
        snap = sandbox.snapshot()
        assert "sandbox" in snap
        assert "agents" in snap
        assert "conversations" in snap

    def test_snapshot_sandbox_has_time(self, sandbox):
        snap = sandbox.snapshot()
        sb = snap["sandbox"]
        assert "current_time" in sb
        assert "starting_time" in sb
        assert "time_unit_minutes" in sb
        assert "paused" in sb

    def test_snapshot_agents_list(self, sandbox):
        snap = sandbox.snapshot()
        agents = snap["agents"]
        assert isinstance(agents, list)
        # At least one agent must exist for these tests to be meaningful
        assert len(agents) > 0, "Sandbox must have at least one agent loaded"

    def test_snapshot_agent_has_memory(self, sandbox):
        snap = sandbox.snapshot()
        agent_data = snap["agents"][0]
        assert "memory_stream" in agent_data
        ms = agent_data["memory_stream"]
        assert "short_term_memory" in ms
        assert "long_term_memory" in ms

    def test_snapshot_agent_has_relationships(self, sandbox):
        snap = sandbox.snapshot()
        agent_data = snap["agents"][0]
        assert "relationships" in agent_data

    def test_snapshot_conversations_is_list(self, sandbox):
        snap = sandbox.snapshot()
        assert isinstance(snap["conversations"], list)

    def test_restore_snapshot_updates_time(self, sandbox):
        original_time = sandbox.get_current_time()
        snap = sandbox.snapshot()
        # Modify snapshot time (use full-year format that parse_human_time understands)
        snap["sandbox"]["current_time"] = "2026-06-15 14:30"
        sandbox.restore_snapshot(snap)
        # get_current_time() returns short format %m-%d %H:%M
        assert sandbox.get_current_time() == "06-15 14:30"
        # Restore original
        snap["sandbox"]["current_time"] = snap["sandbox"]["starting_time"]
        sandbox.restore_snapshot(snap)

    def test_restore_snapshot_restores_agent_relationships(self, sandbox):
        snap = sandbox.snapshot()
        first_agent_name = snap["agents"][0]["name"]
        # Inject a fake relationship
        snap["agents"][0]["relationships"]["_test_npc_"] = {"score": 5}
        sandbox.restore_snapshot(snap)
        agent_obj = sandbox.agents_by_name.get(first_agent_name)
        assert agent_obj is not None
        assert "_test_npc_" in agent_obj.relationships
        # Cleanup: remove fake relationship
        del agent_obj.relationships["_test_npc_"]

    def test_restore_snapshot_restores_conversations(self, sandbox):
        snap = sandbox.snapshot()
        original_convs = snap["conversations"]
        fake_conv = {
            "id": 99999,
            "participants": ["Ada", "Bob"],
            "messages": [],
            "started_at": "2026-01-01 08:00:00",
            "ended_at": "2026-01-01 08:30:00",
        }
        snap["conversations"] = [fake_conv]
        sandbox.restore_snapshot(snap)
        ids = [c.get("id") for c in sandbox.agent_manager.conversations]
        assert 99999 in ids
        # Restore originals
        snap["conversations"] = original_convs
        sandbox.restore_snapshot(snap)

    def test_restore_snapshot_overrides_memory_and_relationships(self, sandbox):
        snap = sandbox.snapshot()
        first_name = snap["agents"][0]["name"]
        agent_obj = sandbox.agents_by_name.get(first_name)
        assert agent_obj is not None

        # Pollute runtime state with values not present in target snapshot.
        agent_obj.relationships["_runtime_only_"] = {"relationship_score": 99}
        agent_obj.memory_stream = {
            "short_term_memory": [{"details": "runtime-only", "timestamp": "2099-01-01 00:00:00"}],
            "long_term_memory": [],
        }

        target_agent = None
        for profile in snap["agents"]:
            if profile.get("name") == first_name:
                target_agent = profile
                break
        assert target_agent is not None

        target_agent["relationships"] = {
            "_snapshot_only_": {"relationship_score": 3, "information": "from snapshot"}
        }
        target_agent["memory_stream"] = {
            "short_term_memory": [{"details": "snapshot-only", "timestamp": "2026-01-01 08:00:00"}],
            "long_term_memory": [],
        }

        sandbox.restore_snapshot(snap)

        assert "_runtime_only_" not in agent_obj.relationships
        assert "_snapshot_only_" in agent_obj.relationships
        stm = agent_obj.memory_stream.get("short_term_memory", [])
        assert any(m.get("details") == "snapshot-only" for m in stm)
        assert not any(m.get("details") == "runtime-only" for m in stm)

    def test_restore_snapshot_replaces_existing_conversation_store(self, sandbox):
        manager = sandbox.agent_manager
        store = manager.conv_store

        # Seed runtime with stale conversation.
        store._conversations_by_id = {
            777: {
                "participants": ["OldA", "OldB"],
                "active_participants": ["OldA", "OldB"],
                "started_at": "2026-01-01 08:00:00",
                "ended_at": None,
                "messages": [{"sender": "OldA", "content": "stale"}],
                "message_queue": [{"sender": "OldB", "content": "stale-queued"}],
                "turn": 1,
            }
        }
        store._conversation_counter = 777

        snap = sandbox.snapshot()
        snap["conversations"] = [
            {
                "id": 42,
                "participants": ["Ada", "Bob"],
                "active_participants": ["Ada"],
                "started_at": "2026-01-02 09:00:00",
                "ended_at": None,
                "messages": [{"sender": "Ada", "content": "restored"}],
                "turn": 1,
            }
        ]

        sandbox.restore_snapshot(snap)

        ids = set(store._conversations_by_id.keys())
        assert 777 not in ids
        assert 42 in ids
        restored = store._conversations_by_id[42]
        assert restored["messages"][0]["content"] == "restored"
        assert restored["message_queue"] == []


class TestSaveLoadHelpers:
    def test_safe_agent_filename_sanitizes_path_chars(self):
        cleaned = _safe_agent_filename("../A/B:C*D")
        assert "/" not in cleaned
        assert ".." not in cleaned
        assert cleaned

    def test_normalize_conversations_payload_accepts_wrapped_shape(self):
        payload = {"conversations": [{"id": 1}, {"id": 2}]}
        normalized = _normalize_conversations_payload(payload)
        assert [c["id"] for c in normalized] == [1, 2]

    def test_normalize_conversations_payload_rejects_bad_shape(self):
        with pytest.raises(ValueError):
            _normalize_conversations_payload({"unexpected": "shape"})


# ── Integration tests: HTTP API ─────────────────────────────────────────────

class TestSaveEndpoint:
    """POST /api/saveload/save"""

    def test_save_creates_snapshot_auto_name(self, client):
        resp = client.post(
            "/api/saveload/save",
            json={"description": "auto-name test"},
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["http_status"] == 200
        assert "name" in data["data"]
        assert "meta" in data["data"]

    def test_save_with_custom_name(self, client):
        resp = client.post(
            "/api/saveload/save",
            json={"name": "_test_custom", "description": "custom name test"},
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["data"]["name"] == "_test_custom"

    def test_save_duplicate_name_returns_409(self, client):
        client.post("/api/saveload/save", json={"name": "_test_dup"})
        resp = client.post("/api/saveload/save", json={"name": "_test_dup"})
        assert resp.status_code == 409
        data = resp.get_json()
        assert data["http_status"] == 409

    def test_save_overwrite_flag_replaces_snapshot(self, client):
        client.post("/api/saveload/save", json={"name": "_test_overwrite", "description": "v1"})
        resp = client.post(
            "/api/saveload/save",
            json={"name": "_test_overwrite", "description": "v2", "overwrite": True},
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["data"]["meta"]["description"] == "v2"

    def test_save_meta_contains_agent_count(self, client, sandbox):
        resp = client.post("/api/saveload/save", json={"name": "_test_meta_check"})
        assert resp.status_code == 200
        meta = resp.get_json()["data"]["meta"]
        expected_count = len(sandbox.agent_objects)
        assert meta["agent_count"] == expected_count

    def test_save_creates_files_on_disk(self, client, app):
        client.post("/api/saveload/save", json={"name": "_test_disk_check"})
        from src.routes.saveload import _snapshots_dir
        with app.app_context():
            snap_dir = _snapshots_dir() / "_test_disk_check"
        assert snap_dir.exists()
        assert (snap_dir / "meta.json").exists()
        assert (snap_dir / "sandbox.json").exists()
        assert (snap_dir / "conversations.json").exists()
        assert (snap_dir / "agents").is_dir()


class TestListEndpoint:
    """GET /api/saveload/list"""

    def test_list_returns_200(self, client):
        resp = client.get("/api/saveload/list")
        assert resp.status_code == 200

    def test_list_returns_array(self, client):
        data = client.get("/api/saveload/list").get_json()
        assert isinstance(data["data"], list)

    def test_list_includes_saved_snapshot(self, client):
        client.post("/api/saveload/save", json={"name": "_test_list_entry"})
        data = client.get("/api/saveload/list").get_json()
        names = [s["name"] for s in data["data"]]
        assert "_test_list_entry" in names

    def test_list_entries_have_required_fields(self, client):
        client.post("/api/saveload/save", json={"name": "_test_list_fields"})
        data = client.get("/api/saveload/list").get_json()
        entries = [s for s in data["data"] if s["name"] == "_test_list_fields"]
        assert len(entries) == 1
        entry = entries[0]
        for key in ("name", "description", "created_at", "sim_time"):
            assert key in entry, f"Missing field '{key}' in snapshot meta"


class TestLoadEndpoint:
    """POST /api/saveload/load"""

    def test_load_nonexistent_returns_404(self, client):
        resp = client.post("/api/saveload/load", json={"name": "_test_nonexistent_xyz"})
        assert resp.status_code == 404

    def test_load_missing_name_returns_400(self, client):
        resp = client.post("/api/saveload/load", json={})
        assert resp.status_code == 400

    def test_load_restores_sim_time(self, client, sandbox):
        # Save with current time, then change time, then restore
        client.post("/api/saveload/save", json={"name": "_test_load_time", "overwrite": True})
        saved_time = sandbox.get_current_time()

        # Advance time significantly
        sandbox.fast_forward_minutes(300)
        assert sandbox.get_current_time() != saved_time

        # Load snapshot
        resp = client.post("/api/saveload/load", json={"name": "_test_load_time"})
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["http_status"] == 200
        assert data["data"]["restored"] is True
        # Time should be back to saved time
        assert sandbox.get_current_time() == saved_time

    def test_load_returns_sim_time_in_response(self, client):
        client.post("/api/saveload/save", json={"name": "_test_load_resp", "overwrite": True})
        resp = client.post("/api/saveload/load", json={"name": "_test_load_resp"})
        data = resp.get_json()
        assert "sim_time" in data["data"]

    def test_load_broadcasts_snapshot_loaded_event(self, client, monkeypatch):
        client.post("/api/saveload/save", json={"name": "_test_load_broadcast", "overwrite": True})

        events = []

        def _capture(event_type, payload):
            events.append((event_type, payload))

        monkeypatch.setattr("src.routes.saveload.broadcast_conversation_event", _capture)

        resp = client.post("/api/saveload/load", json={"name": "_test_load_broadcast"})
        assert resp.status_code == 200
        assert len(events) == 1
        assert events[0][0] == "snapshot_loaded"
        assert events[0][1].get("name") == "_test_load_broadcast"

    def test_load_then_immediate_conversation_fetch_restores_messages(self, client, app):
        from src.routes.saveload import _snapshots_dir

        snap_name = "_test_load_conv_immediate"
        client.post("/api/saveload/save", json={"name": snap_name, "overwrite": True})

        with app.app_context():
            conv_file = _snapshots_dir() / snap_name / "conversations.json"

        conv_payload = [
            {
                "id": 4242,
                "participants": ["Ada", "Bob"],
                "active_participants": ["Ada", "Bob"],
                "started_at": "2026-01-01 08:00:00",
                "ended_at": None,
                "ended_reason": None,
                "messages": [
                    {
                        "sender": "Ada",
                        "recipient": "Bob",
                        "content": "restored-immediate-check",
                        "timestamp": "2026-01-01 08:00:05",
                        "conversation_id": 4242,
                    }
                ],
                "turn": 1,
            }
        ]
        conv_file.write_text(json.dumps(conv_payload), encoding="utf-8")

        load_resp = client.post("/api/saveload/load", json={"name": snap_name})
        assert load_resp.status_code == 200

        conv_resp = client.get("/api/agent/conversations?include_messages=true")
        assert conv_resp.status_code == 200
        conversations = conv_resp.get_json()["data"]["conversations"]

        restored = [c for c in conversations if c.get("id") == 4242]
        assert len(restored) == 1
        restored_conv = restored[0]
        assert restored_conv.get("message_count") == 1
        assert restored_conv.get("messages", [])[0].get("content") == "restored-immediate-check"

    def test_load_supports_wrapped_conversations_payload(self, client, app):
        from src.routes.saveload import _snapshots_dir

        snap_name = "_test_load_wrapped_conversations"
        client.post("/api/saveload/save", json={"name": snap_name, "overwrite": True})

        with app.app_context():
            conv_file = _snapshots_dir() / snap_name / "conversations.json"

        wrapped_payload = {
            "conversations": [
                {
                    "id": 5252,
                    "participants": ["Ada", "Bob"],
                    "active_participants": ["Ada", "Bob"],
                    "started_at": "2026-01-01 08:00:00",
                    "ended_at": None,
                    "messages": [
                        {
                            "sender": "Ada",
                            "recipient": "Bob",
                            "content": "wrapped-format",
                            "timestamp": "2026-01-01 08:00:05",
                            "conversation_id": 5252,
                        }
                    ],
                    "turn": 1,
                }
            ]
        }
        conv_file.write_text(json.dumps(wrapped_payload), encoding="utf-8")

        load_resp = client.post("/api/saveload/load", json={"name": snap_name})
        assert load_resp.status_code == 200

        conv_resp = client.get("/api/agent/conversations?include_messages=true")
        conversations = conv_resp.get_json()["data"]["conversations"]
        restored = [c for c in conversations if c.get("id") == 5252]
        assert len(restored) == 1
        assert restored[0].get("messages", [])[0].get("content") == "wrapped-format"

    def test_load_invalid_conversations_payload_returns_500(self, client, app):
        from src.routes.saveload import _snapshots_dir

        snap_name = "_test_load_invalid_conversations_payload"
        client.post("/api/saveload/save", json={"name": snap_name, "overwrite": True})

        with app.app_context():
            conv_file = _snapshots_dir() / snap_name / "conversations.json"

        conv_file.write_text(json.dumps({"unexpected": "shape"}), encoding="utf-8")

        resp = client.post("/api/saveload/load", json={"name": snap_name})
        assert resp.status_code == 500
        body = resp.get_json()
        assert "Invalid conversations snapshot format" in body["data"]["error"]

    def test_load_malformed_conversations_json_returns_500(self, client, app):
        from src.routes.saveload import _snapshots_dir

        snap_name = "_test_load_malformed_conversations_json"
        client.post("/api/saveload/save", json={"name": snap_name, "overwrite": True})

        with app.app_context():
            conv_file = _snapshots_dir() / snap_name / "conversations.json"

        conv_file.write_text("{not-valid-json", encoding="utf-8")

        resp = client.post("/api/saveload/load", json={"name": snap_name})
        assert resp.status_code == 500
        body = resp.get_json()
        assert body["http_status"] == 500


class TestDeleteEndpoint:
    """DELETE /api/saveload/<name>"""

    def test_delete_removes_snapshot(self, client, app):
        client.post("/api/saveload/save", json={"name": "_test_delete_me"})
        resp = client.delete("/api/saveload/_test_delete_me")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["data"]["deleted"] is True

        from src.routes.saveload import _snapshots_dir
        with app.app_context():
            assert not (_snapshots_dir() / "_test_delete_me").exists()

    def test_delete_nonexistent_returns_404(self, client):
        resp = client.delete("/api/saveload/_test_never_existed_xyz")
        assert resp.status_code == 404

    def test_delete_makes_list_entry_disappear(self, client):
        client.post("/api/saveload/save", json={"name": "_test_delete_list"})
        client.delete("/api/saveload/_test_delete_list")
        data = client.get("/api/saveload/list").get_json()
        names = [s["name"] for s in data["data"]]
        assert "_test_delete_list" not in names


# ── Bug-fix regression tests ─────────────────────────────────────────────────

class TestTargetPositionSerialized:
    """Regression: _target_position must be saved/restored so moving agents can resume."""

    def test_snapshot_includes_target_position_field(self, sandbox):
        """snapshot() must emit a '_target_position' key for every agent."""
        snap = sandbox.snapshot()
        for agent_data in snap["agents"]:
            assert "_target_position" in agent_data, (
                f"Agent '{agent_data.get('name')}' is missing '_target_position' in snapshot"
            )

    def test_target_position_none_when_idle(self, sandbox):
        """Idle agents must serialise _target_position as None (not missing)."""
        snap = sandbox.snapshot()
        first = snap["agents"][0]
        if not first.get("movement_state", {}).get("active"):
            assert first["_target_position"] is None

    def test_restore_sets_target_position_on_agent(self, sandbox):
        """restore_snapshot must write _target_position back onto the agent object."""
        snap = sandbox.snapshot()
        first_name = snap["agents"][0]["name"]
        # Inject a fake target position into the snapshot data
        fake_pos = [123.0, 456.0]
        snap["agents"][0]["_target_position"] = fake_pos
        snap["agents"][0]["movement_state"] = {
            "active": True,
            "target_venue": {"area": "FakeArea", "facility": "FakeFacility"},
            "objective": "test",
        }
        sandbox.restore_snapshot(snap)
        agent_obj = sandbox.agents_by_name.get(first_name)
        assert agent_obj is not None
        assert agent_obj._target_position == fake_pos, (
            f"Expected _target_position {fake_pos}, got {agent_obj._target_position}"
        )
        # Cleanup: clear the injected state
        agent_obj._target_position = None
        agent_obj.movement_state = {"active": False, "target_venue": None, "objective": None}


class TestDifferentAgentCountLoad:
    """Regression: loading a snapshot with fewer agents must reset extra runtime agents."""

    def test_extra_runtime_agent_gets_idle_state_after_load(self, sandbox):
        """If the snapshot has fewer agents than the runtime, the extras must be
        reset to idle (not left with stale movement/activity)."""
        if len(sandbox.agent_objects) < 2:
            pytest.skip("Need at least 2 agents to test mismatched-agent loading")

        snap = sandbox.snapshot()
        target_agent = sandbox.agent_objects[-1]  # last agent – will be excluded from snapshot

        # Forcibly set a non-idle state on the target agent
        target_agent.movement_state = {
            "active": True,
            "target_venue": {"area": "Somewhere", "facility": "Place"},
            "objective": "stale objective",
        }
        target_agent._target_position = [99.0, 99.0]

        # Create a trimmed snapshot that omits the last agent
        trimmed_snap = dict(snap)
        trimmed_snap["agents"] = [a for a in snap["agents"] if a["name"] != target_agent.name]

        sandbox.restore_snapshot(trimmed_snap)

        # The extra agent's movement/activity state must be reset to idle
        assert not target_agent.movement_state.get("active"), (
            "Extra runtime agent's movement_state should have been reset to idle"
        )
        assert target_agent._target_position is None, (
            "Extra runtime agent's _target_position should have been cleared"
        )
        assert not target_agent.activity_state.get("active"), (
            "Extra runtime agent's activity_state should have been reset to idle"
        )

    def test_load_with_subset_agents_returns_200(self, client, sandbox):
        """HTTP load must succeed even if the snapshot has fewer agents than the runtime."""
        if len(sandbox.agent_objects) < 2:
            pytest.skip("Need at least 2 agents")

        # Save a normal snapshot, then manually remove one agent file from it
        import shutil as _shutil
        from src.routes.saveload import _snapshots_dir
        client.post("/api/saveload/save", json={"name": "_test_subset_agents", "overwrite": True})
        with client.application.app_context():
            agents_dir = _snapshots_dir() / "_test_subset_agents" / "agents"
        # Remove the last agent file to simulate a snapshot with fewer agents
        agent_files = sorted(agents_dir.glob("*.json"))
        if len(agent_files) > 1:
            agent_files[-1].unlink()

        resp = client.post("/api/saveload/load", json={"name": "_test_subset_agents"})
        assert resp.status_code == 200, f"Expected 200 but got {resp.status_code}: {resp.get_json()}"


class TestAtomicSnapshotWrite:
    """Regression: temp directories must not appear in the snapshot listing."""

    def test_temp_dirs_not_in_list(self, client, app):
        """A leftover _tmp_* directory must not show up in GET /api/saveload/list."""
        from src.routes.saveload import _snapshots_dir
        with app.app_context():
            sdir = _snapshots_dir()
        sdir.mkdir(parents=True, exist_ok=True)
        # Simulate a crashed mid-save by creating a _tmp_ directory
        tmp = sdir / "_tmp__test_crash_sim"
        tmp.mkdir(exist_ok=True)
        (tmp / "meta.json").write_text('{"name": "_tmp__test_crash_sim"}', encoding="utf-8")
        try:
            resp = client.get("/api/saveload/list")
            names = [s["name"] for s in resp.get_json()["data"]]
            assert "_tmp__test_crash_sim" not in names, (
                "Temp/crash-residue directory must not appear in the snapshot list"
            )
        finally:
            import shutil as _shutil
            _shutil.rmtree(tmp, ignore_errors=True)

    def test_save_creates_no_stray_tmp_dir(self, client, app):
        """After a successful save the temp directory must be gone."""
        from src.routes.saveload import _snapshots_dir
        with app.app_context():
            sdir = _snapshots_dir()
        client.post("/api/saveload/save", json={"name": "_test_atomic_write", "overwrite": True})
        tmp = sdir / "_tmp__test_atomic_write"
        assert not tmp.exists(), "Temp directory should not exist after a successful save"


class TestPausedStateAfterLoad:
    """Regression: the sim's paused/running state before a load must be preserved after."""

    def test_paused_state_preserved_when_paused_before_load(self, client, sandbox):
        """If the sim was paused before the load, it must still be paused afterwards,
        regardless of whether the snapshot was saved while running."""
        # Save while running (paused=False)
        sandbox.set_paused(False)
        client.post("/api/saveload/save", json={"name": "_test_pause_preserve", "overwrite": True})
        
        # Now force the sim into paused state (different from snapshot state)
        sandbox.set_paused(True)
        assert sandbox.is_paused()

        # Load should preserve pre-load paused state (True), not force snapshot paused state.
        client.post("/api/saveload/load", json={"name": "_test_pause_preserve"})
        # Must remain paused after load.
        assert sandbox.is_paused(), (
            "Sim should remain paused after loading when it was paused before load"
        )

    def test_running_state_preserved_when_running_before_load(self, client, sandbox):
        """If sim was running before load, it should still be running afterwards."""
        # Save while paused (paused=True)
        sandbox.set_paused(True)
        client.post("/api/saveload/save", json={"name": "_test_running_preserve", "overwrite": True})
        
        # Now force the sim into running state (different from snapshot state)
        sandbox.set_paused(False)
        assert not sandbox.is_paused()

        # Load should preserve pre-load running state.
        client.post("/api/saveload/load", json={"name": "_test_running_preserve"})
        assert not sandbox.is_paused(), (
            "Sim should keep running after loading when it was running before load"
        )


class TestTodoRestoreFormat:
    """Regression: todo list must restore as readable text, not character-by-character."""

    def test_restore_todo_string_keeps_string(self, sandbox):
        snap = sandbox.snapshot()
        first_name = snap["agents"][0]["name"]
        snap["agents"][0]["todo"] = "Buy milk\nCall Bob"

        sandbox.restore_snapshot(snap)
        agent_obj = sandbox.agents_by_name.get(first_name)
        assert agent_obj is not None
        assert isinstance(agent_obj.todo, str)
        assert agent_obj.todo == "Buy milk\nCall Bob"

    def test_restore_legacy_todo_list_converts_to_multiline(self, sandbox):
        snap = sandbox.snapshot()
        first_name = snap["agents"][0]["name"]
        snap["agents"][0]["todo"] = ["Buy milk", "Call Bob"]

        sandbox.restore_snapshot(snap)
        agent_obj = sandbox.agents_by_name.get(first_name)
        assert agent_obj is not None
        assert isinstance(agent_obj.todo, str)
        assert agent_obj.todo == "Buy milk\nCall Bob"


class TestPreValidationAndErrorRecovery:
    """Verify snapshot validation and consistent error recovery."""

    def test_load_malformed_sandbox_json_returns_500(self, client, app):
        """Load should fail gracefully if sandbox.json is corrupted."""
        snap_name = "_test_malformed_sandbox"
        client.post("/api/saveload/save", json={"name": snap_name, "overwrite": True})

        # Corrupt sandbox.json
        with app.app_context():
            from src.routes.saveload import _snapshots_dir
            sandbox_file = _snapshots_dir() / snap_name / "sandbox.json"
            sandbox_file.write_text("{invalid json", encoding="utf-8")

        resp = client.post("/api/saveload/load", json={"name": snap_name})
        assert resp.status_code == 500
        assert "error" in resp.json["data"]

    def test_load_malformed_agent_json_returns_500(self, client, app):
        """Load should fail gracefully if an agent file is corrupted."""
        snap_name = "_test_malformed_agent"
        client.post("/api/saveload/save", json={"name": snap_name, "overwrite": True})

        # Corrupt first agent file
        with app.app_context():
            from src.routes.saveload import _snapshots_dir
            agents_dir = _snapshots_dir() / snap_name / "agents"
            agent_files = list(agents_dir.glob("*.json"))
            if agent_files:
                agent_files[0].write_text("{still: not valid json", encoding="utf-8")

        resp = client.post("/api/saveload/load", json={"name": snap_name})
        assert resp.status_code == 500
        assert "error" in resp.json["data"]
