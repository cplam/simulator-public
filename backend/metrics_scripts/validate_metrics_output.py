from __future__ import annotations

import argparse
import json
from pathlib import Path


REQUIRED_TOP = {"scenario", "metrics", "validation"}
REQUIRED_METRICS = {"per_agent", "catalog_pair_matrix", "catalog_pair_normalized", "a4"}


def validate_file(path: Path) -> None:
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)

    missing = [k for k in REQUIRED_TOP if k not in data]
    if missing:
        raise ValueError(f"Missing top-level keys: {missing}")

    metrics = data.get("metrics", {})
    missing_metrics = [k for k in REQUIRED_METRICS if k not in metrics]
    if missing_metrics:
        raise ValueError(f"Missing metrics keys: {missing_metrics}")

    if not isinstance(metrics.get("per_agent"), dict) or not metrics["per_agent"]:
        raise ValueError("per_agent metrics missing or empty")

    matrix = metrics.get("catalog_pair_matrix", {})
    if not isinstance(matrix, dict) or not matrix:
        raise ValueError("catalog_pair_matrix missing or empty")

    a4 = metrics.get("a4", {})
    if "pair_metrics" not in a4:
        raise ValueError("a4.pair_metrics missing")

    normalized = metrics.get("catalog_pair_normalized", {})
    if "overall_equal_weighted" not in normalized:
        raise ValueError("catalog_pair_normalized.overall_equal_weighted missing")


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate metrics_results.json output")
    parser.add_argument("--file", help="Path to metrics_results.json")
    parser.add_argument(
        "--test-dir",
        help="Path to a run directory containing metrics_results.json",
    )
    args = parser.parse_args()

    if not args.file and not args.test_dir:
        parser.error("one of --file or --test-dir is required")

    if args.file:
        path = Path(args.file)
    else:
        path = Path(args.test_dir) / "metrics_results.json"

    if not path.exists():
        raise FileNotFoundError(path)

    validate_file(path)
    print(f"Validation passed: {path}")


if __name__ == "__main__":
    main()
