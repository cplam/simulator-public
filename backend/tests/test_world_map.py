import json
from pathlib import Path

import pytest

DATABASE_DIR = Path(__file__).resolve().parents[1] / "database"
PREVIEW_DIR = DATABASE_DIR / "world_map_previews"
WORLD_MAP_PATH = DATABASE_DIR / "world_map.json"
BACKUP_DIR = DATABASE_DIR / "world_map_backups"
HISTORY_DIR = DATABASE_DIR / "world_map_history"


@pytest.fixture()
def restore_world_map_file(client):
    client.application.config['WORLD_MAP_CACHE'] = None
    if WORLD_MAP_PATH.exists():
        original = WORLD_MAP_PATH.read_text(encoding="utf-8")
    else:
        original = None
    existing_backups = set()
    if BACKUP_DIR.exists():
        existing_backups = {p.name for p in BACKUP_DIR.iterdir() if p.is_file()}
    existing_previews = set()
    if PREVIEW_DIR.exists():
        existing_previews = {p.name for p in PREVIEW_DIR.iterdir() if p.is_file()}
    yield
    client.application.config['WORLD_MAP_CACHE'] = None
    if original is None:
        if WORLD_MAP_PATH.exists():
            WORLD_MAP_PATH.unlink()
    else:
        WORLD_MAP_PATH.write_text(original, encoding="utf-8")
    if BACKUP_DIR.exists():
        for candidate in list(BACKUP_DIR.iterdir()):
            if candidate.is_file() and candidate.name not in existing_backups:
                candidate.unlink()
    if HISTORY_DIR.exists():
        for candidate in list(HISTORY_DIR.iterdir()):
            if candidate.is_file() and candidate.name.endswith(".json") and candidate.name.startswith("world_map_"):
                try:
                    candidate.unlink()
                except FileNotFoundError:
                    continue
    if PREVIEW_DIR.exists():
        for candidate in list(PREVIEW_DIR.iterdir()):
            if candidate.is_file() and candidate.name not in existing_previews:
                try:
                    candidate.unlink()
                except FileNotFoundError:
                    continue


def test_get_world_map(client, restore_world_map_file):
    response = client.get("/api/worldstatus/world-map")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["http_status"] == 200
    data = payload["data"]
    assert "width" in data and "height" in data
    assert isinstance(data["width"], int)
    assert isinstance(data["height"], int)


def test_get_world_map_uses_default_when_primary_missing(client, restore_world_map_file, tmp_path):
    client.application.config['WORLD_MAP_CACHE'] = None
    if WORLD_MAP_PATH.exists():
        WORLD_MAP_PATH.unlink()
    custom_default = tmp_path / "world_map_default.json"
    custom_payload = {
        "width": 7,
        "height": 3,
        "metadata": {"seed": 7},
        "palette": [],
        "rle": []
    }
    custom_default.write_text(json.dumps(custom_payload), encoding="utf-8")
    previous_default = client.application.config.get('WORLD_MAP_DEFAULT_FILE')
    client.application.config['WORLD_MAP_DEFAULT_FILE'] = custom_default
    try:
        response = client.get("/api/worldstatus/world-map")
        assert response.status_code == 200
        data = response.get_json()["data"]
        assert data["width"] == 7
        assert data["height"] == 3
    finally:
        client.application.config['WORLD_MAP_DEFAULT_FILE'] = previous_default


def test_post_world_map_persists_to_disk(client, restore_world_map_file):
    body = {
        "width": 64,
        "height": 32,
        "metadata": {"seed": 42},
        "map_name": "Designer Layout",
    }
    response = client.post("/api/worldstatus/world-map", json=body)
    assert response.status_code == 200
    payload = response.get_json()
    data = payload["data"]
    assert data["width"] == 64
    assert data["height"] == 32
    assert data["received"] is True
    assert data["message"]
    assert data["map_name"] == "Designer Layout"
    assert data["meta"]["map_name"] == "Designer Layout"

    stored = json.loads(WORLD_MAP_PATH.read_text(encoding="utf-8"))
    assert stored["width"] == 64
    assert stored["height"] == 32
    assert stored["metadata"]["seed"] == 42
    assert stored["map_name"] == "Designer Layout"
    assert stored["meta"]["map_name"] == "Designer Layout"


def test_get_world_map_full_and_region(client, restore_world_map_file):
    body = {
        "width": 3,
        "height": 2,
        "metadata": {"seed": 101},
        "version": 1,
        "palette": [
            {"type": 0, "color": 111},
            {"type": 1, "color": 222}
        ],
        "rle": [
            [2, 0],
            [2, 1],
            [1, 0],
            [1, 1]
        ]
    }
    client.post("/api/worldstatus/world-map", json=body)

    full = client.get("/api/worldstatus/world-map?full=true")
    assert full.status_code == 200
    full_payload = full.get_json()["data"]
    assert full_payload["width"] == 3
    assert full_payload["height"] == 2
    assert full_payload["rle"]
    assert full_payload["palette"]

    region = client.get("/api/worldstatus/world-map?x=1&y=0&width=2&height=2")
    assert region.status_code == 200
    region_payload = region.get_json()["data"]["region"]
    assert region_payload["bounds"] == {"x": 1, "y": 0, "width": 2, "height": 2}
    assert len(region_payload["palette"]) == 2
    assert len(region_payload["cells"]) == 4


def test_post_world_map_cache_only(client, restore_world_map_file):
    if WORLD_MAP_PATH.exists():
        WORLD_MAP_PATH.unlink()
    body = {
        "width": 5,
        "height": 5,
        "metadata": {"tag": "temp"},
        "palette": [{"type": 0, "color": 1}],
        "rle": [[25, 0]]
    }
    response = client.post("/api/worldstatus/world-map?commit=false", json=body)
    data = response.get_json()["data"]
    assert data["persisted"] is False
    assert not WORLD_MAP_PATH.exists()
    cached = client.application.config["WORLD_MAP_CACHE"]
    assert cached["width"] == 5
    assert cached["height"] == 5
    assert data["map_name"]
    assert data["received"] is True


def test_post_world_map_with_backup(client, restore_world_map_file):
    initial = {
        "width": 2,
        "height": 2,
        "metadata": {}
    }
    WORLD_MAP_PATH.parent.mkdir(parents=True, exist_ok=True)
    WORLD_MAP_PATH.write_text(json.dumps(initial), encoding="utf-8")

    body = {
        "width": 2,
        "height": 2,
        "metadata": {"tag": "new"}
    }
    response = client.post("/api/worldstatus/world-map?backup=true", json=body)
    backup_path = response.get_json()["data"].get("backup_path")
    if backup_path:
        assert Path(backup_path).exists()
    data = response.get_json()["data"]
    assert data["map_name"]
    assert data["received"] is True


def test_world_map_autosave_history_lifecycle(client, restore_world_map_file):
    body = {
        "width": 4,
        "height": 3,
        "metadata": {"tag": "autosave-test"},
        "palette": [{"type": 0, "color": 1}],
        "rle": [[12, 0]],
        "meta": {"generatedAt": "2025-10-02T12:00:00Z"}
    }

    post_resp = client.post("/api/worldstatus/world-map?autosave=true", json=body)
    assert post_resp.status_code == 200
    saved_info = post_resp.get_json()["data"]
    history_path = saved_info.get("history_path")
    assert history_path, "Autosave should return history_path"
    assert Path(history_path).exists()
    assert saved_info.get("history_filename"), "Autosave should provide history filename"
    assert saved_info["autosave"] is True
    assert saved_info["map_name"]
    assert saved_info["received"] is True
    assert saved_info["meta"]["map_name"] == saved_info["map_name"]
    preview_meta = saved_info["meta"]
    data_url = preview_meta.get("preview_image_data_url")
    assert isinstance(data_url, str) and data_url.startswith("data:image/png;base64,"), "Preview data URL should be present"
    preview_path = preview_meta.get("preview_image_path")
    assert preview_path and Path(preview_path).exists(), "Preview image file should be saved"
    assert "Autosave" in saved_info["message"] or saved_info["meta"].get("autosave")

    history_resp = client.get("/api/worldstatus/world-map/history")
    assert history_resp.status_code == 200
    history_payload = history_resp.get_json()["data"]
    assert history_payload["count"] >= 1
    latest_entry = history_payload["entries"][0]
    assert latest_entry["width"] == 4
    assert latest_entry["height"] == 3
    assert latest_entry["meta"].get("generatedAt") == "2025-10-02T12:00:00Z"
    assert latest_entry["meta"].get("map_name") == saved_info["map_name"]
    assert latest_entry["meta"].get("preview_image_data_url"), "History listing should include preview data"

    delete_resp = client.delete("/api/worldstatus/world-map/history")
    assert delete_resp.status_code == 200
    removed = delete_resp.get_json()["data"]["removed"]
    assert removed >= 1
    if Path(history_path).exists():
        pytest.fail("History files should be removed after clear operation")
    assert not any(PREVIEW_DIR.glob("world_map_*.png")), "Preview images should be cleared"


def test_world_map_manual_history_snapshot(client, restore_world_map_file):
    body = {
        "width": 8,
        "height": 4,
        "metadata": {"tag": "manual-history"},
        "palette": [{"type": 0, "color": 7}],
        "rle": [[32, 0]],
        "map_name": "Manual Snapshot",
    }

    response = client.post("/api/worldstatus/world-map?history=true", json=body)
    assert response.status_code == 200
    payload = response.get_json()["data"]
    history_path = payload.get("history_path")
    assert history_path, "Manual save with history should include history_path"
    assert Path(history_path).exists()
    history_filename = payload.get("history_filename")
    assert history_filename, "Manual save response should include history filename"
    assert "manual-snapshot" in history_filename
    assert payload["map_name"] == "Manual Snapshot"
    assert payload["meta"]["map_name"] == "Manual Snapshot"
    manual_preview_meta = payload["meta"]
    assert manual_preview_meta.get("preview_image_data_url"), "Manual save should include preview data"
    manual_preview_path = manual_preview_meta.get("preview_image_path")
    assert manual_preview_path and Path(manual_preview_path).exists(), "Manual preview image file should exist"

    history_payload = client.get("/api/worldstatus/world-map/history").get_json()[
        "data"
    ]
    assert any(
        (entry.get("meta") or {}).get("map_name") == "Manual Snapshot"
        for entry in history_payload["entries"]
    )
    assert any(
        "manual-snapshot" in entry["filename"] for entry in history_payload["entries"]
    )
    assert any(
        (entry.get("meta") or {}).get("preview_image_data_url") for entry in history_payload["entries"]
    )


def test_delete_specific_history_snapshot(client, restore_world_map_file):
    history_body = {
        "width": 12,
        "height": 6,
        "metadata": {"tag": "delete-history"},
        "palette": [{"type": 0, "color": 5}],
        "rle": [[72, 0]],
        "map_name": "Delete Me",
    }

    post_resp = client.post("/api/worldstatus/world-map?history=true", json=history_body)
    assert post_resp.status_code == 200
    saved = post_resp.get_json()["data"]
    filename = saved.get("history_filename")
    assert filename, "Manual history save should provide a filename"
    path = HISTORY_DIR / filename
    assert path.exists()
    preview_file = PREVIEW_DIR / Path(filename).with_suffix(".png")
    assert preview_file.exists()

    list_before = client.get("/api/worldstatus/world-map/history").get_json()["data"]
    assert any(entry["filename"] == filename for entry in list_before["entries"])

    delete_resp = client.delete(f"/api/worldstatus/world-map/history/{filename}")
    assert delete_resp.status_code == 200
    delete_payload = delete_resp.get_json()["data"]
    assert delete_payload["filename"] == filename
    assert delete_payload["removed"] is True

    assert not path.exists()
    assert not preview_file.exists()
    list_after = client.get("/api/worldstatus/world-map/history").get_json()["data"]
    assert all(entry["filename"] != filename for entry in list_after["entries"])

    missing_resp = client.delete(f"/api/worldstatus/world-map/history/{filename}")
    assert missing_resp.status_code == 404
    missing_payload = missing_resp.get_json()["data"]
    assert "not found" in missing_payload["error"].lower()


def test_world_map_load_from_history(client, restore_world_map_file):
    # Seed primary world map
    seed_body = {
        "width": 6,
        "height": 6,
        "metadata": {"tag": "seed"},
        "palette": [{"type": 0, "color": 1}],
        "rle": [[36, 0]],
        "map_name": "Seed Layout"
    }
    client.post("/api/worldstatus/world-map", json=seed_body)

    # Create autosave snapshot
    history_body = {
        "width": 5,
        "height": 4,
        "metadata": {"tag": "history"},
        "palette": [{"type": 0, "color": 1}],
        "rle": [[20, 0]],
        "meta": {"generatedAt": "2025-10-03T01:00:00Z"},
        "map_name": "History Layout"
    }
    client.post("/api/worldstatus/world-map?autosave=true", json=history_body)

    history_payload = client.get("/api/worldstatus/world-map/history").get_json()["data"]
    assert history_payload["entries"], "History should contain at least one entry"
    filename = history_payload["entries"][0]["filename"]

    load_resp = client.post("/api/worldstatus/world-map/load", json={"filename": filename})
    assert load_resp.status_code == 200
    load_data = load_resp.get_json()["data"]
    assert load_data["map_name"] == "History Layout"
    assert load_data["received"] is True
    assert load_data["meta"]["loaded_from_history"] == filename
    assert load_data["world"]["map_name"] == "History Layout"
    assert load_data["world"]["width"] == 5
    assert load_data["world"]["height"] == 4
    assert load_data["world"].get("palette")
    assert load_data["world"].get("rle")

    stored = json.loads(WORLD_MAP_PATH.read_text(encoding="utf-8"))
    assert stored["width"] == 5
    assert stored["height"] == 4
    assert stored["meta"]["loaded_from_history"] == filename


def test_world_map_load_missing_history_returns_404(client, restore_world_map_file):
    response = client.post("/api/worldstatus/world-map/load", json={"filename": "missing.json"})
    assert response.status_code == 404
    payload = response.get_json()
    assert payload["data"]["error"].startswith("Requested history snapshot")
