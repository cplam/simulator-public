from __future__ import annotations

import argparse
import json
import math
import re
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional

try:
    from .run_experiment import run_once
    from .metrics_collector import MetricsCollector
    from .heatmap_generator import generate_metric_matrix_heatmaps
    from .scenario_config import IN_GAME_DAY_MINUTES, get_scenarios
except ImportError:  # pragma: no cover
    from run_experiment import run_once
    from metrics_collector import MetricsCollector
    from heatmap_generator import generate_metric_matrix_heatmaps
    from scenario_config import IN_GAME_DAY_MINUTES, get_scenarios


ROOT = Path(__file__).resolve().parents[1]
SUMMARY_DIR = ROOT / "database" / "simulation_log"


def _safe_slug(name: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "_", name.strip())
    return slug.strip("_") or "scenario"


def _pearson(xs: List[float], ys: List[float]) -> float | None:
    if len(xs) != len(ys) or len(xs) < 2:
        return None
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den_x = math.sqrt(sum((x - mx) ** 2 for x in xs))
    den_y = math.sqrt(sum((y - my) ** 2 for y in ys))
    if den_x <= 0 or den_y <= 0:
        return None
    return num / (den_x * den_y)


def _linear_fit(xs: List[float], ys: List[float]) -> tuple[float, float] | None:
    if len(xs) != len(ys) or len(xs) < 2:
        return None
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 0:
        return None
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx
    intercept = my - slope * mx
    return slope, intercept


def _is_finite_number(value: object) -> bool:
    return isinstance(value, (int, float)) and math.isfinite(float(value))


def _stats_mean(stats_dict: Dict | None) -> float | None:
    if not isinstance(stats_dict, dict):
        return None
    value = stats_dict.get("mean")
    return float(value) if _is_finite_number(value) else None


def _merge_logs_for_scenario(scenario: str, run_dirs: List[Path], output_dir: Path) -> Dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    slug = _safe_slug(scenario)

    progress_out = output_dir / f"{slug}_progress_log_merged.txt"
    simulation_out = output_dir / f"{slug}_simulation_log_merged.txt"

    with open(progress_out, "w", encoding="utf-8") as progress_fh:
        for run_dir in run_dirs:
            src = run_dir / "progress_log.txt"
            progress_fh.write(f"\n=== {run_dir.name} / progress_log.txt ===\n")
            if not src.exists():
                progress_fh.write("[missing]\n")
                continue
            with open(src, "r", encoding="utf-8", errors="replace") as fh:
                progress_fh.write(fh.read().rstrip("\n") + "\n")

    with open(simulation_out, "w", encoding="utf-8") as simulation_fh:
        for run_dir in run_dirs:
            simulation_files = sorted(run_dir.glob("simulation_*.txt"))
            if not simulation_files:
                simulation_fh.write(f"\n=== {run_dir.name} / simulation log ===\n[missing]\n")
                continue
            for src in simulation_files:
                simulation_fh.write(f"\n=== {run_dir.name} / {src.name} ===\n")
                with open(src, "r", encoding="utf-8", errors="replace") as fh:
                    simulation_fh.write(fh.read().rstrip("\n") + "\n")

    agent_dir = output_dir / "agent_logs"
    agent_dir.mkdir(parents=True, exist_ok=True)
    merged_agent_paths: List[str] = []
    agent_map: Dict[str, List[Path]] = defaultdict(list)
    for run_dir in run_dirs:
        for src in sorted(run_dir.glob("agent_*.jsonl")):
            agent_map[src.name].append(src)

    for agent_file, files in sorted(agent_map.items()):
        dst = agent_dir / f"{slug}_{agent_file}"
        with open(dst, "w", encoding="utf-8") as out_fh:
            for src in files:
                out_fh.write(f"# source_run={src.parent.name}\n")
                with open(src, "r", encoding="utf-8", errors="replace") as in_fh:
                    out_fh.write(in_fh.read().rstrip("\n") + "\n")
        merged_agent_paths.append(str(dst))

    return {
        "progress_log": str(progress_out),
        "simulation_log": str(simulation_out),
        "agent_logs": merged_agent_paths,
    }


def _generate_relationship_vs_conversation_dotplot(
    scenario: str,
    points: List[Dict[str, float]],
    output_dir: Path,
) -> str | None:
    valid_points: List[Dict[str, float]] = []
    for point in points:
        conv = point.get("conversation_lines")
        rel = point.get("relationship_score")
        if not _is_finite_number(conv) or not _is_finite_number(rel):
            continue
        valid_points.append(
            {
                "conversation_lines": float(conv),
                "relationship_score": float(rel),
                "catalog_pair": str(point.get("catalog_pair", "unknown")),
            }
        )

    if not valid_points:
        return None

    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return None

    xs = [float(p["conversation_lines"]) for p in valid_points]
    ys = [float(p["relationship_score"]) for p in valid_points]
    corr = _pearson(xs, ys)

    fig, ax = plt.subplots(figsize=(8, 6))
    grouped: Dict[str, List[Dict[str, float]]] = defaultdict(list)
    for point in valid_points:
        grouped[str(point.get("catalog_pair", "unknown"))].append(point)

    for idx, (catalog_pair, rows) in enumerate(sorted(grouped.items())):
        gxs = [float(r["conversation_lines"]) for r in rows]
        gys = [float(r["relationship_score"]) for r in rows]
        color = f"C{idx % 10}"
        ax.scatter(
            gxs,
            gys,
            s=36,
            alpha=0.78,
            edgecolors="white",
            linewidths=0.5,
            color=color,
            label=f"{catalog_pair} (points={len(rows)})",
        )

    ax.set_xlabel("Conversation Lines (pair)")
    ax.set_ylabel("Relationship Score (pair)")
    ax.set_title(
        "Relationship Score vs Conversation Lines\n"
        f"Scenario={scenario} | n_points={len(valid_points)}"
    )
    ax.grid(alpha=0.25)
    ax.legend(loc="best", fontsize=8)
    fig.tight_layout()

    out_path = output_dir / f"{_safe_slug(scenario)}_relationship_vs_conversation_dotplot.png"
    fig.savefig(out_path, dpi=180)
    plt.close(fig)
    return str(out_path)


def _generate_relationship_formation_curve_plot(
    scenario: str,
    time_points: List[int],
    mean_fraction: List[float | None],
    lower_ci: List[float | None],
    upper_ci: List[float | None],
    output_dir: Path,
) -> str | None:
    if not time_points or not mean_fraction:
        return None

    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return None

    xs = list(time_points)
    ys = [float(v) if isinstance(v, (int, float)) else None for v in mean_fraction]
    lowers = [float(v) if isinstance(v, (int, float)) else None for v in lower_ci]
    uppers = [float(v) if isinstance(v, (int, float)) else None for v in upper_ci]

    fig, ax = plt.subplots(figsize=(9, 6))
    ax.plot(xs, ys, color="#1f77b4", linewidth=2, label="Mean formed-pair fraction")
    if any(v is not None for v in lowers) and any(v is not None for v in uppers):
        lower_vals = [float(v) if isinstance(v, (int, float)) else float("nan") for v in lowers]
        upper_vals = [float(v) if isinstance(v, (int, float)) else float("nan") for v in uppers]
        ax.fill_between(
            xs,
            lower_vals,
            upper_vals,
            color="#1f77b4",
            alpha=0.18,
            label="95% CI",
        )

    ax.set_xlabel("Time since run start (minutes)")
    ax.set_ylabel("Fraction of pairs with formed relationship")
    ax.set_ylim(0.0, 1.0)
    ax.set_title(f"Relationship Formation Curve: {scenario}")
    ax.grid(alpha=0.25)
    ax.legend(loc="best")
    fig.tight_layout()

    out_path = output_dir / f"{_safe_slug(scenario)}_relationship_formation_curve.png"
    fig.savefig(out_path, dpi=180)
    plt.close(fig)
    return str(out_path)


def _aggregate_curve_from_runs(
    run_formation_minutes: List[List[float | None]],
    run_durations: List[int],
    step_minutes: int = 30,
) -> Dict:
    valid_durations = [d for d in run_durations if isinstance(d, int) and d > 0]
    max_duration = max(valid_durations) if valid_durations else 0
    if max_duration <= 0:
        return {
            "time_points_minutes": [],
            "mean_fraction_formed": [],
            "fraction_ci95": [],
            "mean_hazard_rate": [],
            "hazard_ci95": [],
            "step_minutes": step_minutes,
            "run_count": 0,
        }

    time_points = list(range(0, max_duration + step_minutes, step_minutes))
    fraction_by_time: List[List[float]] = [[] for _ in time_points]
    hazard_by_time: List[List[float]] = [[] for _ in time_points]

    for pair_minutes in run_formation_minutes:
        total_pairs = len(pair_minutes)
        if total_pairs == 0:
            continue

        formed_counts = []
        for t in time_points:
            formed = sum(1 for minute in pair_minutes if isinstance(minute, (int, float)) and minute <= t)
            formed_counts.append(formed)

        for idx, formed in enumerate(formed_counts):
            fraction = formed / total_pairs
            fraction_by_time[idx].append(fraction)
            if idx == 0:
                hazard_by_time[idx].append(0.0)
                continue
            previous_formed = formed_counts[idx - 1]
            at_risk = total_pairs - previous_formed
            new_formations = formed - previous_formed
            hazard = (new_formations / at_risk) if at_risk > 0 else None
            if hazard is not None:
                hazard_by_time[idx].append(hazard)

    fraction_stats = [_stats(values) for values in fraction_by_time]
    hazard_stats = [_stats(values) for values in hazard_by_time]

    return {
        "time_points_minutes": time_points,
        "mean_fraction_formed": [item["mean"] for item in fraction_stats],
        "fraction_ci95": [item["ci95"] for item in fraction_stats],
        "mean_hazard_rate": [item["mean"] for item in hazard_stats],
        "hazard_ci95": [item["ci95"] for item in hazard_stats],
        "step_minutes": step_minutes,
        "run_count": len(run_formation_minutes),
    }


def _aggregate_pair_formation_by_catalog(
    run_catalog_minutes: List[Dict[str, List[float | None]]],
    run_durations: List[int],
    step_minutes: int = 30,
) -> Dict:
    valid_durations = [d for d in run_durations if isinstance(d, int) and d > 0]
    max_duration = max(valid_durations) if valid_durations else 0
    if max_duration <= 0:
        return {
            "time_points_minutes": [],
            "cells": {},
            "step_minutes": step_minutes,
            "run_count": 0,
        }

    time_points = list(range(0, max_duration + step_minutes, step_minutes))
    cell_keys = sorted({key for row in run_catalog_minutes for key in row.keys()})

    curves: Dict[str, Dict] = {}
    for cell_key in cell_keys:
        count_by_time: List[List[float]] = [[] for _ in time_points]
        fraction_by_time: List[List[float]] = [[] for _ in time_points]
        pair_counts: List[int] = []

        for row in run_catalog_minutes:
            minutes = row.get(cell_key, []) or []
            total_pairs = len(minutes)
            pair_counts.append(total_pairs)
            for idx, t in enumerate(time_points):
                formed = sum(1 for minute in minutes if _is_finite_number(minute) and float(minute) <= t)
                count_by_time[idx].append(float(formed))
                fraction = (float(formed) / float(total_pairs)) if total_pairs > 0 else 0.0
                fraction_by_time[idx].append(fraction)

        stats_per_t = [_stats(v) for v in count_by_time]
        fraction_stats_per_t = [_stats(v) for v in fraction_by_time]
        curves[cell_key] = {
            "pair_count_per_run": _stats([float(v) for v in pair_counts]),
            "mean_count_formed": [item["mean"] for item in stats_per_t],
            "count_formed_ci95": [item["ci95"] for item in stats_per_t],
            "mean_fraction_formed": [item["mean"] for item in fraction_stats_per_t],
            "fraction_formed_ci95": [item["ci95"] for item in fraction_stats_per_t],
        }

    return {
        "time_points_minutes": time_points,
        "cells": curves,
        "step_minutes": step_minutes,
        "run_count": len(run_catalog_minutes),
    }


def _generate_pair_formation_by_catalog_plot(
    scenario: str,
    summary: Dict,
    output_dir: Path,
) -> Optional[str]:
    time_points = summary.get("time_points_minutes", []) or []
    cells = summary.get("cells", {}) or {}
    if not time_points or not cells:
        return None

    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return None

    fig, ax = plt.subplots(figsize=(10, 6))
    for idx, (cell_key, row) in enumerate(sorted(cells.items())):
        ys = row.get("mean_count_formed", []) or []
        if not ys:
            continue
        y_vals = [float(v) if _is_finite_number(v) else 0.0 for v in ys]
        pair_count_mean = _stats_mean(row.get("pair_count_per_run"))
        label = f"{cell_key} (pairs~{pair_count_mean:.1f})" if _is_finite_number(pair_count_mean) else cell_key
        ax.plot(
            time_points,
            y_vals,
            linewidth=2,
            color=f"C{idx % 10}",
            label=label,
        )

    ax.set_xlabel("Time since run start (minutes)")
    ax.set_ylabel("Formed pair count")
    ax.set_title(f"Pair Relationship Formation by Catalog Combination: {scenario}")
    ax.grid(alpha=0.25)
    ax.legend(loc="best", fontsize=8)
    fig.tight_layout()

    out_path = output_dir / f"{_safe_slug(scenario)}_pair_relationship_formation_by_catalog.png"
    fig.savefig(out_path, dpi=180)
    plt.close(fig)
    return str(out_path)


def _generate_pair_formation_fraction_by_catalog_plot(
    scenario: str,
    summary: Dict,
    output_dir: Path,
) -> Optional[str]:
    time_points = summary.get("time_points_minutes", []) or []
    cells = summary.get("cells", {}) or {}
    if not time_points or not cells:
        return None

    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return None

    fig, ax = plt.subplots(figsize=(10, 6))
    for idx, (cell_key, row) in enumerate(sorted(cells.items())):
        ys = row.get("mean_fraction_formed", []) or []
        if not ys:
            continue
        y_vals = [float(v) if _is_finite_number(v) else 0.0 for v in ys]
        pair_count_mean = _stats_mean(row.get("pair_count_per_run"))
        label = f"{cell_key} (pairs~{pair_count_mean:.1f})" if _is_finite_number(pair_count_mean) else cell_key
        ax.plot(
            time_points,
            y_vals,
            linewidth=2,
            color=f"C{idx % 10}",
            label=label,
        )

    ax.set_xlabel("Time since run start (minutes)")
    ax.set_ylabel("Formed pair fraction")
    ax.set_ylim(0.0, 1.0)
    ax.set_title(f"Pair Relationship Formation Fraction by Catalog Combination: {scenario}")
    ax.grid(alpha=0.25)
    ax.legend(loc="best", fontsize=8)
    fig.tight_layout()

    out_path = output_dir / f"{_safe_slug(scenario)}_pair_relationship_formation_fraction_by_catalog.png"
    fig.savefig(out_path, dpi=180)
    plt.close(fig)
    return str(out_path)


def _generate_network_eta_change_plot(
    scenario: str,
    eta_runs: List[Dict],
    output_dir: Path,
) -> Optional[str]:
    if not eta_runs:
        return None

    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return None

    fig, ax = plt.subplots(figsize=(8, 5.5))
    xs = [0, 1]
    xticks = ["Start", "End"]

    for row in eta_runs:
        start = row.get("eta_start")
        end = row.get("eta_end")
        if not _is_finite_number(start) or not _is_finite_number(end):
            continue
        ax.plot(xs, [float(start), float(end)], color="#9ecae1", linewidth=1.2, alpha=0.7)

    eta_start_vals = [float(row["eta_start"]) for row in eta_runs if _is_finite_number(row.get("eta_start"))]
    eta_end_vals = [float(row["eta_end"]) for row in eta_runs if _is_finite_number(row.get("eta_end"))]
    if eta_start_vals and eta_end_vals:
        ax.plot(
            xs,
            [sum(eta_start_vals) / len(eta_start_vals), sum(eta_end_vals) / len(eta_end_vals)],
            color="#08519c",
            linewidth=2.8,
            marker="o",
            label="Mean across runs",
        )

    ax.set_xticks(xs, xticks)
    ax.set_ylabel("Network density η")
    ax.set_ylim(0.0, 1.0)
    ax.set_title(f"Network Formation Change (η): {scenario}")
    ax.grid(alpha=0.25)
    ax.legend(loc="best")
    fig.tight_layout()

    out_path = output_dir / f"{_safe_slug(scenario)}_network_eta_change.png"
    fig.savefig(out_path, dpi=180)
    plt.close(fig)
    return str(out_path)


def _build_aggregate_matrix_from_cells(cells: Dict[str, Dict]) -> Dict:
    matrix: Dict[str, Dict] = {}
    for cell_key, row in (cells or {}).items():
        stripped = str(cell_key).strip()
        if not (stripped.startswith("(") and stripped.endswith(")") and "," in stripped):
            continue
        raw_left, raw_right = stripped[1:-1].split(",", 1)
        left = raw_left.strip()
        right = raw_right.strip()

        pair_count_raw = row.get("pair_count_per_run")
        if isinstance(pair_count_raw, list):
            pair_count = sum(float(v) for v in pair_count_raw if _is_finite_number(v)) / max(
                1, sum(1 for v in pair_count_raw if _is_finite_number(v))
            )
        elif _is_finite_number(pair_count_raw):
            pair_count = float(pair_count_raw)
        else:
            pair_count = 0.0

        matrix[cell_key] = {
            "catalogs": [left, right],
            "agent_pairs": [],
            "aggregated": {
                "relationship_pair_count": _stats_mean(row.get("relationship_pair_count")),
                "mean_relationship_score": _stats_mean(row.get("relationship_score")),
                "mean_conversation_lines": _stats_mean(row.get("conversation_lines")),
                "pair_count": pair_count,
            },
        }
    return matrix


def _stats(values: List[float]) -> Dict:
    n = len(values)
    if n == 0:
        return {
            "n_samples": 0,
            "mean": None,
            "std_dev": None,
            "ci95": None,
        }

    m = sum(values) / n
    if n == 1:
        return {
            "n_samples": 1,
            "mean": m,
            "std_dev": 0.0,
            "ci95": [m, m],
        }

    var = sum((x - m) ** 2 for x in values) / (n - 1)
    std = math.sqrt(var)
    margin = 1.96 * (std / math.sqrt(n))
    return {
        "n_samples": n,
        "mean": m,
        "std_dev": std,
        "ci95": [m - margin, m + margin],
    }


def _eq_mean(rows: List[Dict], key: str) -> float | None:
    vals = [float(r[key]) for r in rows if isinstance(r.get(key), (int, float))]
    if not vals:
        return None
    return sum(vals) / len(vals)


def aggregate_runs(all_results: List[Dict]) -> Dict:
    grouped: Dict[str, List[Path]] = {}
    for item in all_results:
        grouped.setdefault(item["scenario"], []).append(Path(item["run_dir"]))

    out = {
        "scenarios": {},
    }

    for scenario, run_dirs in grouped.items():
        cell_rel: Dict[str, List[float]] = {}
        cell_conv: Dict[str, List[float]] = {}
        cell_pair_counts: Dict[str, List[int]] = {}
        cell_rel_pair_count: Dict[str, List[float]] = {}
        scenario_manifest: Dict = {}
        a4_vals: List[float] = []
        pair_scatter_points: List[Dict[str, float]] = []
        run_formation_minutes: List[List[float | None]] = []
        run_catalog_formation_minutes: List[Dict[str, List[float | None]]] = []
        run_durations: List[int] = []
        network_metrics_runs: List[Dict] = []
        network_eta_runs: List[Dict] = []

        within_rel_run_level: List[float] = []
        within_conv_run_level: List[float] = []
        cross_rel_run_level: List[float] = []
        cross_conv_run_level: List[float] = []

        for run_dir in run_dirs:
            metrics_path = run_dir / "metrics_results.json"
            if not metrics_path.exists():
                continue

            with open(metrics_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)

            metrics = data.get("metrics", {}) or {}
            matrix = metrics.get("catalog_pair_matrix", {}) or {}
            manifest = data.get("manifest", {}) or {}
            if not scenario_manifest and manifest:
                scenario_manifest = manifest
            duration_minutes = int(data.get("duration_minutes") or 0)

            collector = MetricsCollector(run_dir)
            pair_formation_minutes = collector.pair_relationship_formation_minutes()
            run_formation_minutes.append(list(pair_formation_minutes.values()))
            run_catalog_formation_minutes.append(collector.pair_relationship_formation_minutes_by_catalog(manifest))
            run_durations.append(duration_minutes)
            network_metrics_runs.append(collector.network_structure_metrics(manifest=manifest))
            network_eta_runs.append(collector.network_density_change(manifest=manifest))

            within_rows = []
            cross_rows = []

            for cell_key, cell in matrix.items():
                aggr = (cell or {}).get("aggregated", {}) or {}
                catalogs = (cell or {}).get("catalogs", []) or []
                rel = aggr.get("mean_relationship_score")
                conv = aggr.get("mean_conversation_lines")
                pair_count = int(aggr.get("pair_count") or 0)
                rel_pair_count = aggr.get("relationship_pair_count")

                cell_pair_counts.setdefault(cell_key, []).append(pair_count)
                if isinstance(rel, (int, float)):
                    cell_rel.setdefault(cell_key, []).append(float(rel))
                if isinstance(conv, (int, float)):
                    cell_conv.setdefault(cell_key, []).append(float(conv))
                if isinstance(rel_pair_count, (int, float)):
                    cell_rel_pair_count.setdefault(cell_key, []).append(float(rel_pair_count))

                row = {
                    "mean_relationship_score": rel,
                    "mean_conversation_lines": conv,
                }
                if len(catalogs) == 2 and catalogs[0] == catalogs[1]:
                    within_rows.append(row)
                else:
                    cross_rows.append(row)

            wr = _eq_mean(within_rows, "mean_relationship_score")
            wc = _eq_mean(within_rows, "mean_conversation_lines")
            xr = _eq_mean(cross_rows, "mean_relationship_score")
            xc = _eq_mean(cross_rows, "mean_conversation_lines")

            if isinstance(wr, (int, float)):
                within_rel_run_level.append(float(wr))
            if isinstance(wc, (int, float)):
                within_conv_run_level.append(float(wc))
            if isinstance(xr, (int, float)):
                cross_rel_run_level.append(float(xr))
            if isinstance(xc, (int, float)):
                cross_conv_run_level.append(float(xc))

            a4 = metrics.get("a4", {}) or {}
            corr = a4.get("pearson_correlation")
            if isinstance(corr, (int, float)):
                a4_vals.append(float(corr))

            # Dot-plot uses pair-level samples across all runs, not run-level matrix aggregates.
            agent_catalog = {
                str(agent.get("name")): str(agent.get("catalog"))
                for agent in (manifest.get("agents", []) or [])
                if agent.get("name") and agent.get("catalog")
            }
            pair_metrics = a4.get("pair_metrics", {}) or {}
            for pair_key, pair_data in pair_metrics.items():
                conv = pair_data.get("conversation_lines")
                rel = pair_data.get("relationship_score")
                if not _is_finite_number(conv) or not _is_finite_number(rel):
                    continue

                catalog_pair = "unknown"
                agents = pair_data.get("agents", []) or []
                if len(agents) == 2:
                    c1 = agent_catalog.get(str(agents[0]), "")
                    c2 = agent_catalog.get(str(agents[1]), "")
                    if c1 and c2:
                        left, right = sorted((c1, c2))
                        catalog_pair = f"({left},{right})"

                pair_scatter_points.append(
                    {
                        "conversation_lines": float(conv),
                        "relationship_score": float(rel),
                        "catalog_pair": catalog_pair,
                        "run_dir": str(run_dir),
                        "pair_key": str(pair_key),
                    }
                )



        cells = {}
        for cell_key in sorted(
            set(
                list(cell_rel.keys())
                + list(cell_conv.keys())
                + list(cell_pair_counts.keys())
                + list(cell_rel_pair_count.keys())
            )
        ):
            pcs = cell_pair_counts.get(cell_key, [])
            unique_counts = sorted(set(pcs))
            cells[cell_key] = {
                "pair_count_per_run": unique_counts[0] if len(unique_counts) == 1 else unique_counts,
                "relationship_score": _stats(cell_rel.get(cell_key, [])),
                "conversation_lines": _stats(cell_conv.get(cell_key, [])),
                "relationship_pair_count": _stats(cell_rel_pair_count.get(cell_key, [])),
            }

        scenario_artifact_dir = SUMMARY_DIR / "aggregate_artifacts" / _safe_slug(scenario)
        scenario_artifact_dir.mkdir(parents=True, exist_ok=True)

        aggregate_matrix = _build_aggregate_matrix_from_cells(cells)
        aggregate_heatmap_files: List[str] = []
        if scenario_manifest:
            aggregate_heatmap_files = generate_metric_matrix_heatmaps(
                matrix=aggregate_matrix,
                manifest=scenario_manifest,
                run_dir=scenario_artifact_dir,
            )

        dotplot_path = _generate_relationship_vs_conversation_dotplot(
            scenario=scenario,
            points=pair_scatter_points,
            output_dir=scenario_artifact_dir,
        )

        curve_summary = _aggregate_curve_from_runs(
            run_formation_minutes=run_formation_minutes,
            run_durations=run_durations,
        )
        curve_plot_path = _generate_relationship_formation_curve_plot(
            scenario=scenario,
            time_points=curve_summary["time_points_minutes"],
            mean_fraction=curve_summary["mean_fraction_formed"],
            lower_ci=[ci[0] if isinstance(ci, list) and len(ci) == 2 else None for ci in curve_summary["fraction_ci95"]],
            upper_ci=[ci[1] if isinstance(ci, list) and len(ci) == 2 else None for ci in curve_summary["fraction_ci95"]],
            output_dir=scenario_artifact_dir,
        )

        by_catalog_curve_summary = _aggregate_pair_formation_by_catalog(
            run_catalog_minutes=run_catalog_formation_minutes,
            run_durations=run_durations,
        )
        by_catalog_curve_plot = _generate_pair_formation_by_catalog_plot(
            scenario=scenario,
            summary=by_catalog_curve_summary,
            output_dir=scenario_artifact_dir,
        )
        by_catalog_fraction_plot = _generate_pair_formation_fraction_by_catalog_plot(
            scenario=scenario,
            summary=by_catalog_curve_summary,
            output_dir=scenario_artifact_dir,
        )

        network_summary: Dict[str, Dict] = {}
        if network_metrics_runs:
            metric_keys = [
                "node_count",
                "edge_count",
                "density",
                "average_clustering",
                "transitivity",
                "modularity",
                "catalog_assortativity",
                "same_catalog_edge_ratio",
                "same_catalog_weight_ratio",
            ]
            for key in metric_keys:
                vals = [run.get(key) for run in network_metrics_runs if isinstance(run.get(key), (int, float))]
                network_summary[key] = _stats([float(v) for v in vals])

        network_eta_summary = {
            "eta_start": _stats([float(r["eta_start"]) for r in network_eta_runs if _is_finite_number(r.get("eta_start"))]),
            "eta_end": _stats([float(r["eta_end"]) for r in network_eta_runs if _is_finite_number(r.get("eta_end"))]),
            "eta_delta": _stats([float(r["eta_delta"]) for r in network_eta_runs if _is_finite_number(r.get("eta_delta"))]),
            "edge_count_start": _stats([float(r["edge_count_start"]) for r in network_eta_runs if _is_finite_number(r.get("edge_count_start"))]),
            "edge_count_end": _stats([float(r["edge_count_end"]) for r in network_eta_runs if _is_finite_number(r.get("edge_count_end"))]),
            "node_count": _stats([float(r["node_count"]) for r in network_eta_runs if _is_finite_number(r.get("node_count"))]),
            "formula": "eta = 2|E| / (|V|(|V|-1))",
            "per_run": network_eta_runs,
        }
        network_eta_plot = _generate_network_eta_change_plot(
            scenario=scenario,
            eta_runs=network_eta_runs,
            output_dir=scenario_artifact_dir,
        )

        valid_scatter = [
            p
            for p in pair_scatter_points
            if _is_finite_number(p.get("conversation_lines"))
            and _is_finite_number(p.get("relationship_score"))
        ]
        scatter_xs = [float(p["conversation_lines"]) for p in valid_scatter]
        scatter_ys = [float(p["relationship_score"]) for p in valid_scatter]
        merged_logs = _merge_logs_for_scenario(scenario, run_dirs, scenario_artifact_dir)

        out["scenarios"][scenario] = {
            "run_count": len(run_dirs),
            "run_dirs": [str(p) for p in run_dirs],
            "aggregate_artifact_dir": str(scenario_artifact_dir),
            "catalog_pair_cells": cells,
            "stratified_equal_weighted": {
                "within_catalog": {
                    "relationship_score": _stats(within_rel_run_level),
                    "conversation_lines": _stats(within_conv_run_level),
                },
                "cross_catalog": {
                    "relationship_score": _stats(cross_rel_run_level),
                    "conversation_lines": _stats(cross_conv_run_level),
                },
            },
            "a4_correlation": _stats(a4_vals),
            "relationship_formation_curve": {
                **curve_summary,
                "plot": curve_plot_path,
            },
            "pair_relationship_formation_by_catalog": {
                **by_catalog_curve_summary,
                "plot": by_catalog_curve_plot,
                "fraction_plot": by_catalog_fraction_plot,
            },
            "network_structure_metrics": network_summary,
            "network_density_eta_change": {
                **network_eta_summary,
                "plot": network_eta_plot,
            },
            "relationship_vs_conversation": {
                "dotplot": dotplot_path,
                "n_points": len(valid_scatter),
                "pearson_correlation": _pearson(scatter_xs, scatter_ys),
            },
            "artifacts": {
                "aggregate_heatmaps": aggregate_heatmap_files,
                "merged_logs": merged_logs,
                "aggregate_matrix": aggregate_matrix,
            },
        }

    return out


def run_all(
    scenarios: List[str],
    n_runs: int,
    duration: int,
    speed: float | None,
    start_run: int,
    seed: int | None,
) -> Dict:
    all_results = []
    for scenario in scenarios:
        for idx in range(start_run, start_run + n_runs):
            run_dir = run_once(
                scenario_name=scenario,
                duration_minutes=duration,
                simulation_speed=speed,
                run_index=idx,
                n_runs=n_runs,
                seed=(seed + (idx - start_run)) if seed is not None else None,
            )
            all_results.append(
                {
                    "scenario": scenario,
                    "run_index": idx,
                    "run_dir": str(run_dir),
                }
            )

    summary = {
        "scenarios": scenarios,
        "n_runs": n_runs,
        "duration_minutes": duration,
        "simulation_speed": speed,
        "runs": all_results,
    }

    aggregate = aggregate_runs(all_results)
    summary["aggregate"] = aggregate

    summary_path = SUMMARY_DIR / "metrics_batch_summary.json"
    with open(summary_path, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2, ensure_ascii=False)

    aggregate_path = SUMMARY_DIR / "aggregate_metrics.json"
    with open(aggregate_path, "w", encoding="utf-8") as fh:
        json.dump(aggregate, fh, indent=2, ensure_ascii=False)

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run all metric scenarios in batch")
    parser.add_argument("--scenario", action="append", dest="scenarios", help="Optional scenario name, repeatable")
    parser.add_argument("--n-runs", type=int, default=1)
    parser.add_argument("--start-run", type=int, default=1)
    parser.add_argument("--duration", type=int, default=IN_GAME_DAY_MINUTES)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument(
        "--speed",
        type=float,
        default=None,
        help="Optional override. If omitted, uses sandbox/app default speed (typically 60).",
    )
    args = parser.parse_args()

    scenario_names = args.scenarios or sorted(get_scenarios().keys())
    summary = run_all(
        scenarios=scenario_names,
        n_runs=args.n_runs,
        duration=args.duration,
        speed=args.speed,
        start_run=args.start_run,
        seed=args.seed,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
