from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
import random
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Optional
from urllib import error, request

try:
    from .academic_validator import (
        validate_academic_minimum,
        validate_metric_signal,
        validate_matrix_symmetry,
        validate_scenario_design,
    )
    from .metrics_collector import MetricsCollector
    from .heatmap_generator import generate_metric_matrix_heatmaps
    from .scenario_config import IN_GAME_DAY_MINUTES
except ImportError:  # pragma: no cover
    from academic_validator import (
        validate_academic_minimum,
        validate_metric_signal,
        validate_matrix_symmetry,
        validate_scenario_design,
    )
    from metrics_collector import MetricsCollector
    from heatmap_generator import generate_metric_matrix_heatmaps
    from scenario_config import IN_GAME_DAY_MINUTES


ROOT = Path(__file__).resolve().parents[1]
SIM_LOG_DIR = ROOT / "database" / "simulation_log"
EXPERIMENTS_DIR = ROOT / "database" / "agents_experiments"
BACKEND_APP = ROOT / "app.py"
BASE_URL = "http://127.0.0.1:5001"


def _snapshot_pyc_files(base_dir: Path) -> set[str]:
    return {str(p) for p in base_dir.rglob("*.pyc")}


def _cleanup_new_pyc_files(base_dir: Path, before_snapshot: set[str]) -> int:
    removed = 0
    current_snapshot = _snapshot_pyc_files(base_dir)
    for path_str in sorted(current_snapshot - before_snapshot):
        path = Path(path_str)
        try:
            if path.exists():
                path.unlink()
                removed += 1
        except OSError:
            continue

    # Best-effort cleanup for empty __pycache__ folders created during this run.
    for cache_dir in sorted(base_dir.rglob("__pycache__"), reverse=True):
        try:
            if cache_dir.is_dir() and not any(cache_dir.iterdir()):
                cache_dir.rmdir()
        except OSError:
            continue

    return removed


class RunProgressLogger:
    def __init__(self, started_wallclock: float) -> None:
        self.started_wallclock = started_wallclock
        self.run_dir: Optional[Path] = None
        self.log_path: Optional[Path] = None
        self._pending_lines: list[str] = []

    def _attach_run_dir_if_ready(self) -> None:
        if self.log_path is not None:
            return
        latest = _latest_run_dir(self.started_wallclock)
        if latest is None:
            return
        self.run_dir = latest
        self.log_path = latest / "progress_log.txt"
        if self._pending_lines:
            with open(self.log_path, "a", encoding="utf-8") as fh:
                for line in self._pending_lines:
                    fh.write(line + "\n")
            self._pending_lines.clear()

    def emit(self, message: str) -> None:
        print(message)
        self._attach_run_dir_if_ready()
        if self.log_path is None:
            self._pending_lines.append(message)
            return
        with open(self.log_path, "a", encoding="utf-8") as fh:
            fh.write(message + "\n")

    def finalize(self, fallback_run_dir: Optional[Path] = None) -> None:
        self._attach_run_dir_if_ready()
        if self.log_path is None and fallback_run_dir is not None:
            self.run_dir = fallback_run_dir
            self.log_path = fallback_run_dir / "progress_log.txt"
        if self.log_path is not None and self._pending_lines:
            with open(self.log_path, "a", encoding="utf-8") as fh:
                for line in self._pending_lines:
                    fh.write(line + "\n")
            self._pending_lines.clear()


def _http_get(path: str) -> Dict:
    with request.urlopen(f"{BASE_URL}{path}", timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _http_post(path: str, payload: Dict) -> Dict:
    data = json.dumps(payload).encode("utf-8")
    req = request.Request(
        f"{BASE_URL}{path}",
        method="POST",
        data=data,
        headers={"Content-Type": "application/json"},
    )
    with request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _wait_backend_ready(timeout_seconds: int = 60) -> None:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        try:
            _http_get("/api/worldstatus/time")
            return
        except Exception:
            time.sleep(1)
    raise RuntimeError("Backend did not become ready in time")


def _minutes_elapsed(start_iso: str, now_iso: str) -> float:
    s = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
    n = datetime.fromisoformat(now_iso.replace("Z", "+00:00"))
    return (n - s).total_seconds() / 60.0


def _latest_run_dir(after_wallclock: float) -> Optional[Path]:
    candidates = []
    for p in SIM_LOG_DIR.glob("simulation_*"):
        if p.is_dir() and p.stat().st_mtime >= after_wallclock:
            candidates.append(p)
    if not candidates:
        return None
    return sorted(candidates, key=lambda p: p.stat().st_mtime)[-1]


def _read_file_tail(path: Path, max_chars: int = 20000) -> str:
    if not path.exists():
        return ""
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        content = fh.read()
    if len(content) <= max_chars:
        return content
    return content[-max_chars:]


def _load_valid_positions_for_random_start() -> list[list[int]]:
    map_path = ROOT / "database" / "world_map.json"
    if not map_path.exists():
        map_path = ROOT / "database" / "world_map_default.json"
    if not map_path.exists():
        return []

    with open(map_path, "r", encoding="utf-8") as fh:
        data = json.load(fh)

    config_ref = data.get("config_ref", "map_config.json")
    config_path = map_path.parent / str(config_ref)
    if not config_path.exists():
        return []

    with open(config_path, "r", encoding="utf-8") as fh:
        config = json.load(fh)

    area_types = config.get("area_types", {}) or {}
    palette: Dict[int, Dict] = {}

    for area_key, area_config in area_types.items():
        area_id = area_config.get("id")
        if isinstance(area_id, int) and area_id < 100:
            palette[area_id] = {
                "walled": area_config.get("walled", True),
            }

    for key, value in (data.get("areas") or data.get("palette") or {}).items():
        try:
            tile_id = int(key)
        except (TypeError, ValueError):
            continue
        area_type_key = value.get("area_type")
        area_config = area_types.get(area_type_key, {}) if isinstance(area_type_key, str) else {}
        palette[tile_id] = {
            "walled": area_config.get("walled", True),
        }

    valid_positions: list[list[int]] = []
    grids = data.get("grids") or []
    for y, row in enumerate(grids):
        for x, tile_id in enumerate(row):
            tile_info = palette.get(abs(int(tile_id)))
            if tile_info and not tile_info.get("walled", True):
                valid_positions.append([x, y])
    return valid_positions


def _prepare_randomized_agents_dir(scenario_dir: Path, run_seed: int | None, run_index: int) -> tuple[tempfile.TemporaryDirectory, Path, int]:
    agent_files = sorted([p for p in scenario_dir.glob("*.json") if p.name != "manifest.json"])
    if not agent_files:
        raise RuntimeError(f"No agent JSON files found in scenario folder: {scenario_dir}")

    valid_positions = _load_valid_positions_for_random_start()
    if not valid_positions:
        raise RuntimeError("No valid map positions available for random starting positions")

    rng_seed = run_seed if run_seed is not None else None
    rng = random.Random(rng_seed)

    if len(valid_positions) >= len(agent_files):
        chosen_positions = rng.sample(valid_positions, len(agent_files))
    else:
        chosen_positions = [rng.choice(valid_positions) for _ in agent_files]

    temp_dir = tempfile.TemporaryDirectory(prefix=f"{scenario_dir.name}_run_{run_index}_")
    temp_path = Path(temp_dir.name)

    for agent_path, position in zip(agent_files, chosen_positions):
        with open(agent_path, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
        payload["current_position"] = list(position)
        with open(temp_path / agent_path.name, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)

    return temp_dir, temp_path, len(agent_files)


def run_once(
    scenario_name: str,
    duration_minutes: int = IN_GAME_DAY_MINUTES,
    simulation_speed: float | None = None,
    run_index: int = 1,
    n_runs: int = 1,
    seed: int | None = None,
    strict_academic: bool = False,
) -> Path:
    pyc_before = _snapshot_pyc_files(ROOT)

    scenario_dir = EXPERIMENTS_DIR / scenario_name
    manifest_path = scenario_dir / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Missing scenario manifest: {manifest_path}")

    with open(manifest_path, "r", encoding="utf-8") as fh:
        manifest = json.load(fh)

    design_check = validate_scenario_design(manifest)
    if not design_check["ok"]:
        raise RuntimeError(f"Scenario design invalid: {design_check['issues']}")

    randomized_agents_dir = None
    randomized_agents_tmp = None
    if seed is not None:
        randomized_agents_tmp, randomized_agents_dir, agent_count = _prepare_randomized_agents_dir(
            scenario_dir=scenario_dir,
            run_seed=seed,
            run_index=run_index,
        )
    else:
        randomized_agents_tmp, randomized_agents_dir, agent_count = _prepare_randomized_agents_dir(
            scenario_dir=scenario_dir,
            run_seed=None,
            run_index=run_index,
        )

    env = os.environ.copy()
    env["SIM_AGENTS_FOLDER"] = str(randomized_agents_dir)
    env["SIM_MAX_AGENT"] = str(agent_count)
    if simulation_speed is not None:
        env["SIM_SIMULATION_SPEED"] = str(simulation_speed)
    env.setdefault("TOKENIZERS_PARALLELISM", "false")
    env.setdefault("SIM_DISABLE_AUTOPLAN", "1")
    env.setdefault("SIM_DISABLE_EMBEDDINGS", "1")

    started_wall = time.time()
    progress_logger = RunProgressLogger(started_wallclock=started_wall)
    stdout_log_tmp = tempfile.NamedTemporaryFile(
        mode="w+",
        encoding="utf-8",
        prefix="run_experiment_backend_stdout_",
        suffix=".log",
        delete=False,
    )
    stderr_log_tmp = tempfile.NamedTemporaryFile(
        mode="w+",
        encoding="utf-8",
        prefix="run_experiment_backend_stderr_",
        suffix=".log",
        delete=False,
    )
    stdout_log_path = Path(stdout_log_tmp.name)
    stderr_log_path = Path(stderr_log_tmp.name)

    proc = subprocess.Popen(
        [sys.executable, str(BACKEND_APP)],
        cwd=str(ROOT),
        env=env,
        stdout=stdout_log_tmp,
        stderr=stderr_log_tmp,
        text=True,
    )

    try:
        _wait_backend_ready()
        time_payload = _http_get("/api/worldstatus/time")["data"]
        effective_speed = float(time_payload.get("simulation_speed", 0.0) or 0.0)
        start_iso = time_payload["current_time_iso"]
        start_dt = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
        target_dt = start_dt + timedelta(minutes=duration_minutes)

        progress_logger.emit(
            "[run_experiment] Start: "
            f"{start_dt.isoformat()} | Target: {target_dt.isoformat()} | "
            f"Effective speed: {effective_speed}"
        )

        expected_wall_seconds = 0.0
        if effective_speed > 0:
            expected_wall_seconds = (duration_minutes * 60.0) / effective_speed
        # Safety bound: avoid endless runs if time stops advancing.
        max_wall_seconds = max(180.0, expected_wall_seconds * 4.0) if expected_wall_seconds > 0 else 3600.0
        wall_deadline = time.time() + max_wall_seconds

        last_printed_wall_bucket = -1

        while True:
            if time.time() > wall_deadline:
                raise RuntimeError(
                    "Run exceeded wall-time safety limit. "
                    f"expected~{expected_wall_seconds:.1f}s, max={max_wall_seconds:.1f}s"
                )

            payload = _http_get("/api/worldstatus/time")["data"]
            elapsed = _minutes_elapsed(start_iso, payload["current_time_iso"])

            # Print every 1 real-world minute
            wall_elapsed_seconds = time.time() - started_wall
            wall_bucket = int(wall_elapsed_seconds // 60)
            if wall_bucket > last_printed_wall_bucket:
                last_printed_wall_bucket = wall_bucket
                wall_time_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                progress_logger.emit(
                    f"[run_experiment][Run {run_index}/{n_runs}][{wall_time_now}] "
                    f"Progress: {elapsed:.1f}/{duration_minutes} in-game min "
                    f"({elapsed / max(duration_minutes, 1) * 100:.1f}%)"
                )

            if elapsed >= duration_minutes:
                break
            time.sleep(0.5)

        _http_post("/api/worldstatus/pause", {"paused": True})

    except Exception:
        # Capture backend output if startup failed
        stdout_log_tmp.flush()
        stderr_log_tmp.flush()
        stdout_content = _read_file_tail(stdout_log_path)
        stderr_content = _read_file_tail(stderr_log_path)
        if stdout_content:
            progress_logger.emit("[BACKEND STDOUT]\n" + stdout_content)
        if stderr_content:
            progress_logger.emit("[BACKEND STDERR]\n" + stderr_content)
        raise
    
    finally:
        if proc.poll() is None:
            proc.send_signal(signal.SIGTERM)
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
        stdout_log_tmp.close()
        stderr_log_tmp.close()
        if randomized_agents_tmp is not None:
            randomized_agents_tmp.cleanup()
        removed_pyc = _cleanup_new_pyc_files(ROOT, pyc_before)
        if removed_pyc > 0:
            progress_logger.emit(f"[run_experiment] Cleaned {removed_pyc} newly generated .pyc file(s)")

    run_dir = _latest_run_dir(started_wall)
    if run_dir is None:
        raise RuntimeError("Could not locate latest simulation run directory")
    progress_logger.finalize(fallback_run_dir=run_dir)

    collector = MetricsCollector(run_dir)
    per_agent = collector.per_agent_metrics()
    pair_matrix = collector.catalog_pair_matrix(manifest)
    pair_matrix_normalized = collector.catalog_pair_normalized_summary(pair_matrix)
    a4 = collector.a4_correlation()
    heatmap_files = []
    if n_runs <= 1:
        heatmap_files = generate_metric_matrix_heatmaps(
            matrix=pair_matrix,
            manifest=manifest,
            run_dir=run_dir,
        )

    matrix_check = validate_matrix_symmetry(pair_matrix)
    academic_check = validate_academic_minimum(n_runs=n_runs)
    signal_check = validate_metric_signal(per_agent=per_agent, a4=a4)

    if strict_academic and (not matrix_check["ok"] or not signal_check["ok"]):
        raise RuntimeError(
            "Academic validation failed: "
            f"matrix={matrix_check['issues']}, signal={signal_check['issues']}"
        )

    result = {
        "scenario": scenario_name,
        "run_index": run_index,
        "duration_minutes": duration_minutes,
        "simulation_speed": simulation_speed,
        "effective_simulation_speed": effective_speed,
        "agent_count": len(manifest.get("agents", [])),
        "manifest": manifest,
        "metrics": {
            "per_agent": per_agent,
            "catalog_pair_matrix": pair_matrix,
            "catalog_pair_normalized": pair_matrix_normalized,
            "a4": a4,
        },
        "artifacts": {
            "metric_matrix_heatmaps": heatmap_files,
        },
        "validation": {
            "scenario_design": design_check,
            "matrix_symmetry": matrix_check,
            "academic_minimum": academic_check,
            "metric_signal": signal_check,
        },
    }

    with open(run_dir / "metrics_results.json", "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2, ensure_ascii=False)
    with open(run_dir / "metric_matrix.json", "w", encoding="utf-8") as fh:
        json.dump(pair_matrix, fh, indent=2, ensure_ascii=False)
    with open(run_dir / "metric_matrix_normalized.json", "w", encoding="utf-8") as fh:
        json.dump(pair_matrix_normalized, fh, indent=2, ensure_ascii=False)
    with open(run_dir / "test_config.json", "w", encoding="utf-8") as fh:
        json.dump(
            {
                "scenario": scenario_name,
                "duration_minutes": duration_minutes,
                "simulation_speed": simulation_speed,
                "effective_simulation_speed": effective_speed,
                "run_index": run_index,
                "n_runs": n_runs,
                "seed": seed,
                "agents_folder": str(scenario_dir),
                "metric_matrix_heatmaps": heatmap_files,
            },
            fh,
            indent=2,
            ensure_ascii=False,
        )

    progress_logger.emit(f"[run_experiment] Progress log saved to: {run_dir / 'progress_log.txt'}")

    return run_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Run experiment scenario(s) and collect A4/B metrics")
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--duration", type=int, default=IN_GAME_DAY_MINUTES)
    parser.add_argument(
        "--speed",
        type=float,
        default=None,
        help="Optional override. If omitted, uses sandbox/app default speed (typically 60).",
    )
    parser.add_argument("--run-index", type=int, default=1)
    parser.add_argument("--n-runs", type=int, default=1)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--strict-academic", action="store_true")
    args = parser.parse_args()

    all_run_dirs = []
    all_results = []
    for idx in range(args.run_index, args.run_index + args.n_runs):
        # Generate different seed for each run if seed is provided
        current_seed = None
        if args.seed is not None:
            current_seed = args.seed + (idx - args.run_index)
        
        run_dir = run_once(
            scenario_name=args.scenario,
            duration_minutes=args.duration,
            simulation_speed=args.speed,
            run_index=idx,
            n_runs=args.n_runs,
            seed=current_seed,
            strict_academic=args.strict_academic,
        )
        all_run_dirs.append(run_dir)
        all_results.append(
            {
                "scenario": args.scenario,
                "run_index": idx,
                "run_dir": str(run_dir),
            }
        )
    
    print(f"\n{'='*60}")
    print(f"All {args.n_runs} run(s) completed!")
    for i, run_dir in enumerate(all_run_dirs, 1):
        print(f"  Run {i}: {run_dir}")

    if args.n_runs > 1:
        try:
            try:
                from .run_all_metrics_tests import aggregate_runs
            except ImportError:  # pragma: no cover
                from run_all_metrics_tests import aggregate_runs

            aggregate = aggregate_runs(all_results)
            scenario_slug = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in args.scenario).strip("_")
            aggregate_path = SIM_LOG_DIR / f"{scenario_slug or 'scenario'}_aggregate_metrics.json"
            with open(aggregate_path, "w", encoding="utf-8") as fh:
                json.dump(aggregate, fh, indent=2, ensure_ascii=False)
            print(f"Aggregate summary: {aggregate_path}")
        except Exception as exc:
            print(f"[WARN] Failed to build aggregate summary: {exc}")

    print(f"{'='*60}")


if __name__ == "__main__":
    main()
