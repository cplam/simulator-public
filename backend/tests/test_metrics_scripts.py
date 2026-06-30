from __future__ import annotations

import json
from pathlib import Path

from metrics_scripts.academic_validator import validate_matrix_symmetry, validate_scenario_design
from metrics_scripts.generate_experiment_agents import generate
from metrics_scripts.metrics_collector import MetricsCollector
import metrics_scripts.run_all_metrics_tests as run_batch


def _write_jsonl(path: Path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def test_generate_experiment_agents_creates_manifest():
    generated = generate(selected=["personality_social_openness"])
    assert "personality_social_openness" in generated
    manifest = generated["personality_social_openness"]
    check = validate_scenario_design(manifest)
    assert check["ok"], check["issues"]


def test_metrics_collector_b1_b4_and_matrix(tmp_path: Path):
    run_dir = tmp_path / "simulation_x"
    run_dir.mkdir(parents=True)

    rows_a = [
        {"timestamp": "2026-05-01 09:00:00", "kind": "event", "agent": "Alex", "event_type": "conversation_started", "details": {"conversation_id": 1, "participants": ["Alex", "Iris"]}},
        {"timestamp": "2026-05-01 09:05:00", "kind": "event", "agent": "Alex", "event_type": "conversation_message", "details": {"conversation_id": 1, "sender": "Alex", "recipients": ["Iris"]}},
        {"timestamp": "2026-05-01 09:10:00", "kind": "event", "agent": "Alex", "event_type": "relationship_created", "details": {"target": "Iris", "new_score": 1.5, "was_new_relationship": True}},
    ]
    rows_b = [
        {"timestamp": "2026-05-01 09:00:00", "kind": "event", "agent": "Iris", "event_type": "conversation_started", "details": {"conversation_id": 1, "participants": ["Alex", "Iris"]}},
        {"timestamp": "2026-05-01 09:07:00", "kind": "event", "agent": "Iris", "event_type": "conversation_message", "details": {"conversation_id": 1, "sender": "Iris", "recipients": ["Alex"]}},
        {"timestamp": "2026-05-01 09:12:00", "kind": "event", "agent": "Iris", "event_type": "relationship_created", "details": {"target": "Alex", "new_score": 2.5, "was_new_relationship": True}},
    ]

    _write_jsonl(run_dir / "agent_Alex.jsonl", rows_a)
    _write_jsonl(run_dir / "agent_Iris.jsonl", rows_b)

    collector = MetricsCollector(run_dir)

    per_agent = collector.per_agent_metrics()
    assert per_agent["Alex"]["time_to_first_relationship_minutes"] == 10
    assert per_agent["Iris"]["time_to_first_relationship_minutes"] == 12
    assert per_agent["Alex"]["conversation"]["sent_lines"] == 1

    manifest = {
        "catalogs": {"w0": "control", "w1": "introvert"},
        "agents": [
            {"name": "Alex", "catalog": "w0"},
            {"name": "Casey", "catalog": "w0"},
            {"name": "Iris", "catalog": "w1"},
            {"name": "Isaac", "catalog": "w1"},
        ],
    }

    matrix = collector.catalog_pair_matrix(manifest)
    assert "(w0,w1)" in matrix
    sym = validate_matrix_symmetry(matrix)
    assert sym["ok"], sym["issues"]


def test_batch_aggregate_emits_curve_and_network_metrics(tmp_path: Path, monkeypatch):
    run_dir = tmp_path / "simulation_x"
    run_dir.mkdir(parents=True)

    rows_alex = [
        {"timestamp": "2026-05-01 09:00:00", "kind": "event", "agent": "Alex", "event_type": "conversation_started", "details": {"conversation_id": 1, "participants": ["Alex", "Ben", "Chloe"]}},
        {"timestamp": "2026-05-01 09:10:00", "kind": "event", "agent": "Alex", "event_type": "relationship_created", "details": {"target": "Ben", "new_score": 1.0, "was_new_relationship": True}},
        {"timestamp": "2026-05-01 09:20:00", "kind": "event", "agent": "Alex", "event_type": "relationship_created", "details": {"target": "Chloe", "new_score": 1.0, "was_new_relationship": True}},
    ]
    rows_ben = [
        {"timestamp": "2026-05-01 09:00:00", "kind": "event", "agent": "Ben", "event_type": "conversation_started", "details": {"conversation_id": 1, "participants": ["Alex", "Ben", "Chloe"]}},
        {"timestamp": "2026-05-01 09:10:00", "kind": "event", "agent": "Ben", "event_type": "relationship_created", "details": {"target": "Alex", "new_score": 1.0, "was_new_relationship": True}},
        {"timestamp": "2026-05-01 09:30:00", "kind": "event", "agent": "Ben", "event_type": "relationship_created", "details": {"target": "Chloe", "new_score": 1.0, "was_new_relationship": True}},
    ]
    rows_chloe = [
        {"timestamp": "2026-05-01 09:00:00", "kind": "event", "agent": "Chloe", "event_type": "conversation_started", "details": {"conversation_id": 1, "participants": ["Alex", "Ben", "Chloe"]}},
        {"timestamp": "2026-05-01 09:20:00", "kind": "event", "agent": "Chloe", "event_type": "relationship_created", "details": {"target": "Alex", "new_score": 1.0, "was_new_relationship": True}},
        {"timestamp": "2026-05-01 09:30:00", "kind": "event", "agent": "Chloe", "event_type": "relationship_created", "details": {"target": "Ben", "new_score": 1.0, "was_new_relationship": True}},
    ]

    _write_jsonl(run_dir / "agent_Alex.jsonl", rows_alex)
    _write_jsonl(run_dir / "agent_Ben.jsonl", rows_ben)
    _write_jsonl(run_dir / "agent_Chloe.jsonl", rows_chloe)

    manifest = {
        "catalogs": {"w0": "control", "w1": "treatment"},
        "agents": [
            {"name": "Alex", "catalog": "w0"},
            {"name": "Ben", "catalog": "w0"},
            {"name": "Chloe", "catalog": "w1"},
        ],
    }

    collector = MetricsCollector(run_dir)
    metrics_results = {
        "duration_minutes": 60,
        "manifest": manifest,
        "metrics": {
            "catalog_pair_matrix": collector.catalog_pair_matrix(manifest),
            "a4": collector.a4_correlation(),
        },
    }
    with open(run_dir / "metrics_results.json", "w", encoding="utf-8") as fh:
        json.dump(metrics_results, fh, indent=2, ensure_ascii=False)

    summary_dir = tmp_path / "summary"
    summary_dir.mkdir(parents=True)
    monkeypatch.setattr(run_batch, "SUMMARY_DIR", summary_dir)

    aggregate = run_batch.aggregate_runs([
        {"scenario": "scenario_a", "run_dir": str(run_dir)},
    ])

    scenario = aggregate["scenarios"]["scenario_a"]
    curve = scenario["relationship_formation_curve"]
    network = scenario["network_structure_metrics"]
    dotplot = scenario["relationship_vs_conversation"]["dotplot"]

    assert curve["time_points_minutes"][0] == 0
    assert any(v is not None for v in curve["mean_fraction_formed"])
    assert network["average_clustering"]["mean"] == 1.0
    assert network["density"]["mean"] == 1.0
    assert network["same_catalog_edge_ratio"]["mean"] is not None
    if curve["plot"] is not None:
        assert Path(curve["plot"]).exists()
    if dotplot is not None:
        assert Path(dotplot).exists()
