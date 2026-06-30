import json
import os

import pytest

from backend.src.SandboxMap import SandboxMap


def _write_json(tmp_path, name, payload):
    """Helper to write JSON to temp directory."""
    path = tmp_path / name
    path.write_text(json.dumps(payload))
    return path


def test_area_type_must_exist(tmp_path):
    """Test that area_type references in areas must exist in config."""
    config = {
        "area_types": {
            "grass": {
                "id": 0,
                "display_name": "Grass",
                "colour": [0.5, 0.8, 0.5],
                "walled": False,
                "category": "nature"
            }
        },
        "facility_definitions": {},
        "categories": {"nature": {"display_name": "Nature"}},
    }
    world = {
        "config_ref": "map_config.json",
        "width": 1,
        "height": 1,
        "grids": [[100]],
        "areas": {
            "100": {"type": "missing_area", "name": "Missing"}
        },
        "facility": [],
    }
    config_path = _write_json(tmp_path, "map_config.json", config)
    world_path = _write_json(tmp_path, "world_map.json", world)

    with pytest.raises(ValueError, match="Area type 'missing_area' referenced by area id 100 not found in config"):
        SandboxMap(str(world_path), str(config_path))


def test_facility_category_must_match_area_category(tmp_path):
    """Test that facility allowed_category must match the area's category."""
    config = {
        "area_types": {
            "apartment": {
                "id": 100,
                "display_name": "Apartment",
                "colour": [1, 0.65, 0],
                "walled": True,
                "category": "residential"
            }
        },
        "facility_definitions": {
            "desk": {
                "display_name": "Desk",
                "colour": [0.6, 0.5, 0.4],
                "dimension": [1, 1],
                "center": [0, 0],
                "allowed_category": ["education"],
                "category": "furniture",
            }
        },
        "categories": {
            "residential": {"display_name": "Residential"},
            "education": {"display_name": "Education"},
        },
    }
    world = {
        "config_ref": "map_config.json",
        "width": 1,
        "height": 1,
        "grids": [[100]],
        "areas": {
            "100": {"type": "apartment", "name": "Apt"}
        },
        "facility": [
            {"name": "desk", "x": 0, "y": 0, "rotation": 0}
        ],
    }
    config_path = _write_json(tmp_path, "map_config.json", config)
    world_path = _write_json(tmp_path, "world_map.json", world)

    with pytest.raises(ValueError):
        SandboxMap(str(world_path), str(config_path))


def test_facilities_do_not_overlap(tmp_path):
    """Test that facilities cannot occupy the same cell."""
    config = {
        "area_types": {
            "apartment": {
                "id": 100,
                "display_name": "Apartment",
                "colour": [1, 0.65, 0],
                "walled": True,
                "category": "residential"
            }
        },
        "facility_definitions": {
            "bed": {
                "display_name": "Bed",
                "colour": [0.8, 0.8, 0.9],
                "dimension": [1, 1],
                "center": [0, 0],
                "allowed_category": ["residential"],
                "category": "furniture",
            }
        },
        "categories": {
            "residential": {"display_name": "Residential"}
        },
    }
    world = {
        "config_ref": "map_config.json",
        "width": 1,
        "height": 1,
        "grids": [[100]],
        "areas": {
            "100": {"type": "apartment", "name": "Apt"}
        },
        "facility": [
            {"name": "bed", "x": 0, "y": 0, "rotation": 0},
            {"name": "bed", "x": 0, "y": 0, "rotation": 0},
        ],
    }
    config_path = _write_json(tmp_path, "map_config.json", config)
    world_path = _write_json(tmp_path, "world_map.json", world)

    with pytest.raises(ValueError, match="overlaps"):
        SandboxMap(str(world_path), str(config_path))


def test_facility_cannot_exceed_map_bounds(tmp_path):
    """Test that facility cannot occupy cells outside map boundaries."""
    config = {
        "area_types": {
            "apartment": {
                "id": 100,
                "display_name": "Apartment",
                "colour": [1, 0.65, 0],
                "walled": True,
                "category": "residential"
            }
        },
        "facility_definitions": {
            "bed": {
                "display_name": "Bed",
                "colour": [0.8, 0.8, 0.9],
                "dimension": [2, 1],
                "center": [0, 0],
                "allowed_category": ["residential"],
                "category": "furniture",
            }
        },
        "categories": {
            "residential": {"display_name": "Residential"}
        },
    }
    world = {
        "config_ref": "map_config.json",
        "width": 1,
        "height": 1,
        "grids": [[100]],
        "areas": {
            "100": {"type": "apartment", "name": "Apt"}
        },
        "facility": [
            {"name": "bed", "x": 0, "y": 0, "rotation": 0}
        ],
    }
    config_path = _write_json(tmp_path, "map_config.json", config)
    world_path = _write_json(tmp_path, "world_map.json", world)

    # Should fail because bed dimension [2,1] extends beyond 1x1 map
    with pytest.raises(ValueError, match="cannot be placed"):
        SandboxMap(str(world_path), str(config_path))


def test_valid_map_loads_successfully(tmp_path):
    """Test that a valid map configuration loads without errors."""
    config = {
        "area_types": {
            "apartment": {
                "id": 100,
                "display_name": "Apartment",
                "colour": [1, 0.65, 0],
                "walled": True,
                "category": "residential"
            },
            "grass": {
                "id": 0,
                "display_name": "Grass",
                "colour": [0.5, 0.8, 0.5],
                "walled": False,
                "category": "nature"
            }
        },
        "facility_definitions": {
            "bed": {
                "display_name": "Bed",
                "colour": [0.8, 0.8, 0.9],
                "dimension": [1, 1],
                "center": [0, 0],
                "allowed_category": ["residential"],
                "category": "furniture",
            }
        },
        "categories": {
            "residential": {"display_name": "Residential"},
            "nature": {"display_name": "Nature"}
        },
    }
    world = {
        "config_ref": "map_config.json",
        "width": 2,
        "height": 2,
        "grids": [
            [100, 0],
            [100, 0]
        ],
        "areas": {
            "100": {"type": "apartment", "name": "Apt"}
        },
        "facility": [
            {"name": "bed", "x": 0, "y": 0, "rotation": 0}
        ],
    }
    config_path = _write_json(tmp_path, "map_config.json", config)
    world_path = _write_json(tmp_path, "world_map.json", world)

    # Should not raise
    sandbox_map = SandboxMap(str(world_path), str(config_path))
    assert sandbox_map.width == 2
    assert sandbox_map.height == 2
    assert len(sandbox_map.facilities) == 1
