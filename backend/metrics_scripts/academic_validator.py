from __future__ import annotations

from typing import Dict, List


def validate_scenario_design(manifest: Dict) -> Dict:
    issues: List[str] = []
    warnings: List[str] = []

    catalogs = manifest.get("catalogs", {})
    agents = manifest.get("agents", [])

    by_catalog: Dict[str, int] = {k: 0 for k in catalogs.keys()}
    for a in agents:
        c = a.get("catalog")
        by_catalog[c] = by_catalog.get(c, 0) + 1

    # 2 agents per catalog is required by study design.
    for c, cnt in by_catalog.items():
        if cnt != 2:
            issues.append(f"Catalog {c} has {cnt} agents; expected exactly 2")

    n = len(catalogs)
    expected_agents = 2 * n
    if len(agents) != expected_agents:
        issues.append(f"Total agents is {len(agents)}; expected {expected_agents} (2 per catalog)")

    return {
        "ok": not issues,
        "issues": issues,
        "warnings": warnings,
    }


def validate_matrix_symmetry(matrix: Dict) -> Dict:
    issues: List[str] = []
    seen = set()
    for key in matrix.keys():
        if not (key.startswith("(") and key.endswith(")") and "," in key):
            issues.append(f"Invalid matrix key format: {key}")
            continue
        a, b = key[1:-1].split(",", 1)
        norm = tuple(sorted([a, b]))
        if norm in seen:
            issues.append(f"Duplicate symmetric combination detected: {key}")
        seen.add(norm)

    return {
        "ok": not issues,
        "issues": issues,
    }


def validate_academic_minimum(n_runs: int) -> Dict:
    issues: List[str] = []
    warnings: List[str] = []

    if n_runs < 5:
        warnings.append(
            "n_runs < 5: weak statistical power; recommend at least 5-10 runs per condition"
        )

    return {
        "ok": not issues,
        "issues": issues,
        "warnings": warnings,
    }


def validate_metric_signal(per_agent: Dict, a4: Dict) -> Dict:
    """Detect loopholes where simulation produced no social signal."""
    issues: List[str] = []
    warnings: List[str] = []

    total_lines = 0
    formed_rel = 0
    first_rel_observed = 0

    for _, metrics in (per_agent or {}).items():
        conv = (metrics or {}).get("conversation", {}) or {}
        diff = (metrics or {}).get("relationship_difficulty", {}) or {}
        t_first = (metrics or {}).get("time_to_first_relationship_minutes")

        total_lines += int(conv.get("total_lines") or 0)
        formed_rel += int(diff.get("created_count") or 0)
        if isinstance(t_first, int):
            first_rel_observed += 1

    if total_lines == 0:
        issues.append("No conversation lines detected; experiment has no social interaction signal")
    if formed_rel == 0:
        issues.append("No relationship creation detected; B.1/B.2/B.3 cannot support conclusions")
    if first_rel_observed == 0:
        issues.append("No agent formed first relationship; B.1 is unmeasurable in this run")

    a4_corr = (a4 or {}).get("pearson_correlation")
    a4_n = int((a4 or {}).get("sample_size") or 0)
    if a4_n < 3:
        warnings.append("A4 sample_size < 3; correlation is statistically weak")
    if a4_corr is None:
        warnings.append("A4 correlation is undefined; likely due low variance or missing interactions")

    return {
        "ok": not issues,
        "issues": issues,
        "warnings": warnings,
    }
