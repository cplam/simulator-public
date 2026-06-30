from __future__ import annotations

from pathlib import Path
from typing import Dict, List


def _build_symmetric_matrix(
    matrix: Dict,
    catalog_order: List[str],
    metric_key: str,
) -> List[List[float | None]]:
    values: List[List[float | None]] = []
    for c1 in catalog_order:
        row: List[float | None] = []
        for j, c2 in enumerate(catalog_order):
            i = len(values)
            # Show only unique DoF cells (upper triangle, including diagonal).
            if j < i:
                row.append(None)
                continue
            direct = matrix.get(f"({c1},{c2})")
            cell = direct if isinstance(direct, dict) else None
            aggr = (cell or {}).get("aggregated", {}) if isinstance(cell, dict) else {}
            raw = aggr.get(metric_key)
            row.append(float(raw) if isinstance(raw, (int, float)) else None)
        values.append(row)
    return values


def _build_pair_coverage_matrix(
    matrix: Dict,
    catalog_order: List[str],
) -> List[List[float | None]]:
    """Build normalized relationship pair coverage in [0, 1] per catalog cell."""
    values: List[List[float | None]] = []
    for c1 in catalog_order:
        row: List[float | None] = []
        for j, c2 in enumerate(catalog_order):
            i = len(values)
            if j < i:
                row.append(None)
                continue

            direct = matrix.get(f"({c1},{c2})")
            cell = direct if isinstance(direct, dict) else None
            aggr = (cell or {}).get("aggregated", {}) if isinstance(cell, dict) else {}

            formed_pairs = aggr.get("relationship_pair_count")
            total_pairs = aggr.get("pair_count")
            if not isinstance(formed_pairs, (int, float)) or not isinstance(total_pairs, (int, float)):
                row.append(None)
                continue
            if total_pairs <= 0:
                row.append(None)
                continue

            ratio = float(formed_pairs) / float(total_pairs)
            # Clamp to [0, 1] to avoid tiny numeric overshoot.
            row.append(max(0.0, min(1.0, ratio)))
        values.append(row)
    return values


def _format_value(v: float | None, digits: int = 2) -> str:
    if v is None:
        return "N/A"
    if float(v).is_integer():
        return str(int(v))
    return f"{v:.{digits}f}"


def _render_heatmap(
    values: List[List[float | None]],
    labels: List[str],
    title: str,
    out_path: Path,
    cmap_name: str,
    center_zero: bool = False,
) -> None:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
    except Exception:
        return False

    n = len(labels)
    arr = np.full((n, n), np.nan)
    for i in range(n):
        for j in range(n):
            if values[i][j] is not None:
                arr[i, j] = float(values[i][j])

    fig, ax = plt.subplots(figsize=(max(5, n * 1.5), max(4, n * 1.2)))

    cmap = plt.get_cmap(cmap_name).copy()
    # Lower-triangle (non-DoF) and missing cells are shown as light gray.
    cmap.set_bad(color="#f2f2f2")

    arr_masked = np.ma.masked_invalid(arr)

    if np.isfinite(arr).any():
        vmin = np.nanmin(arr)
        vmax = np.nanmax(arr)
        if center_zero:
            vmax_abs = max(abs(vmin), abs(vmax))
            vmin, vmax = -vmax_abs, vmax_abs
        im = ax.imshow(arr_masked, cmap=cmap, vmin=vmin, vmax=vmax)
    else:
        im = ax.imshow(arr_masked, cmap=cmap)

    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.ax.set_ylabel("Value", rotation=90)

    ax.set_xticks(range(n), labels)
    ax.set_yticks(range(n), labels)
    ax.set_xlabel("Catalog")
    ax.set_ylabel("Catalog")
    ax.set_title(title)

    # Draw grid lines for clearer cell boundaries.
    ax.set_xticks([x - 0.5 for x in range(1, n)], minor=True)
    ax.set_yticks([y - 0.5 for y in range(1, n)], minor=True)
    ax.grid(which="minor", color="white", linestyle="-", linewidth=1)
    ax.tick_params(which="minor", bottom=False, left=False)

    for i in range(n):
        for j in range(n):
            if j < i:
                ax.text(j, i, "", ha="center", va="center", color="black", fontsize=10)
                continue
            text = _format_value(values[i][j])
            # Pick high-contrast text color based on normalized value if available.
            color = "black"
            if np.isfinite(arr[i, j]) and np.isfinite(arr).any():
                denom = (np.nanmax(arr) - np.nanmin(arr))
                norm = ((arr[i, j] - np.nanmin(arr)) / denom) if denom > 0 else 0.5
                color = "white" if norm > 0.6 else "black"
            ax.text(j, i, text, ha="center", va="center", color=color, fontsize=10)

    fig.tight_layout()
    fig.savefig(out_path, dpi=180)
    plt.close(fig)
    return True


def generate_metric_matrix_heatmaps(
    matrix: Dict,
    manifest: Dict,
    run_dir: Path,
) -> List[str]:
    """Generate annotated heatmaps from catalog pair matrix.

    Returns a list of generated file paths (as strings).
    """
    catalogs = manifest.get("catalogs", {}) or {}
    catalog_order = list(catalogs.keys())
    if not catalog_order:
        return []

    labels = [f"{cid}:{catalogs.get(cid, cid)}" for cid in catalog_order]

    try:
        import matplotlib  # noqa: F401
    except Exception:
        return []

    rel_values = _build_symmetric_matrix(
        matrix=matrix,
        catalog_order=catalog_order,
        metric_key="mean_relationship_score",
    )
    conv_values = _build_symmetric_matrix(
        matrix=matrix,
        catalog_order=catalog_order,
        metric_key="mean_conversation_lines",
    )
    pair_count_values = _build_pair_coverage_matrix(
        matrix=matrix,
        catalog_order=catalog_order,
    )

    rel_path = run_dir / "metric_matrix_heatmap_relationship_score.png"
    conv_path = run_dir / "metric_matrix_heatmap_conversation_lines.png"
    pair_count_path = run_dir / "metric_matrix_heatmap_relationship_pair_count.png"

    if not _render_heatmap(
        values=rel_values,
        labels=labels,
        title="Catalog Pair Heatmap: Mean Relationship Score",
        out_path=rel_path,
        cmap_name="coolwarm",
        center_zero=True,
    ):
        return []
    if not _render_heatmap(
        values=conv_values,
        labels=labels,
        title="Catalog Pair Heatmap: Mean Conversation Lines",
        out_path=conv_path,
        cmap_name="YlGnBu",
        center_zero=False,
    ):
        return [str(rel_path)]
    if not _render_heatmap(
        values=pair_count_values,
        labels=labels,
        title="Catalog Pair Heatmap: Relationship Pair Coverage (Normalized)",
        out_path=pair_count_path,
        cmap_name="OrRd",
        center_zero=False,
    ):
        return [str(rel_path), str(conv_path)]

    return [str(rel_path), str(conv_path), str(pair_count_path)]
