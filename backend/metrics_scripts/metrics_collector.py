from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Dict, Iterable, List, Optional, Tuple


def _parse_ts(ts: str) -> Optional[datetime]:
    if not ts:
        return None
    fmts = [
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%m-%d %H:%M",
    ]
    for fmt in fmts:
        try:
            dt = datetime.strptime(ts, fmt)
            if fmt == "%m-%d %H:%M":
                return dt.replace(year=2026)
            return dt
        except ValueError:
            continue
    return None


def _safe_mean(values: List[float]) -> Optional[float]:
    return mean(values) if values else None


def _safe_std(values: List[float]) -> Optional[float]:
    return pstdev(values) if len(values) > 1 else 0.0 if values else None


def _safe_median(values: List[float]) -> Optional[float]:
    return median(values) if values else None


class MetricsCollector:
    """Collect A4 and B1-B4 metrics from one simulation run directory."""

    def __init__(self, run_dir: Path) -> None:
        self.run_dir = run_dir
        self.events_by_agent: Dict[str, List[Dict]] = {}
        self._load_agent_jsonl()

    def _load_agent_jsonl(self) -> None:
        for path in sorted(self.run_dir.glob("agent_*.jsonl")):
            agent_name = path.stem.replace("agent_", "", 1)
            entries: List[Dict] = []
            with open(path, "r", encoding="utf-8") as fh:
                for raw in fh:
                    raw = raw.strip()
                    if not raw:
                        continue
                    try:
                        entries.append(json.loads(raw))
                    except json.JSONDecodeError:
                        continue
            self.events_by_agent[agent_name] = entries

    def _event_iter(self, agent: str, event_type: Optional[str] = None) -> Iterable[Dict]:
        for ev in self.events_by_agent.get(agent, []):
            if ev.get("kind") != "event":
                continue
            if event_type and ev.get("event_type") != event_type:
                continue
            yield ev

    def _first_ts(self, agent: str) -> Optional[datetime]:
        for item in self.events_by_agent.get(agent, []):
            ts = _parse_ts(str(item.get("timestamp", "")))
            if ts is not None:
                return ts
        return None

    def _conversation_sent_count(self, agent: str) -> int:
        return sum(1 for _ in self._event_iter(agent, "conversation_message"))

    def _relationship_scores_latest(self, agent: str) -> Dict[str, float]:
        scores: Dict[str, float] = {}
        for ev in self._event_iter(agent):
            et = ev.get("event_type")
            if et not in {"relationship_created", "relationship_updated"}:
                continue
            details = ev.get("details", {}) or {}
            target = str(details.get("target", "")).strip()
            if not target:
                continue
            val = details.get("new_score")
            if isinstance(val, (int, float)):
                scores[target] = float(val)
        return scores

    def b1_time_to_first_relationship_minutes(self, agent: str) -> Optional[int]:
        start = self._first_ts(agent)
        if start is None:
            return None

        first_rel: Optional[datetime] = None
        for ev in self._event_iter(agent):
            if ev.get("event_type") not in {"relationship_created", "relationship_updated"}:
                continue
            details = ev.get("details", {}) or {}
            is_new = bool(details.get("was_new_relationship", False))
            if ev.get("event_type") == "relationship_created" or is_new:
                ts = _parse_ts(str(ev.get("timestamp", "")))
                if ts is not None and (first_rel is None or ts < first_rel):
                    first_rel = ts

        if first_rel is None:
            return None
        return int((first_rel - start).total_seconds() / 60)

    def b2_relationship_difficulty(self, agent: str) -> Dict:
        rel_scores = list(self._relationship_scores_latest(agent).values())
        created = list(self._event_iter(agent, "relationship_created"))
        updated = list(self._event_iter(agent, "relationship_updated"))
        positive_updates = 0
        negative_updates = 0
        for ev in updated:
            d = ev.get("details", {}) or {}
            old = d.get("old_score")
            new = d.get("new_score")
            if isinstance(old, (int, float)) and isinstance(new, (int, float)):
                if new > old:
                    positive_updates += 1
                elif new < old:
                    negative_updates += 1
        total_changes = positive_updates + negative_updates

        return {
            "total_relationships": len(rel_scores),
            "created_count": len(created),
            "mean_score": _safe_mean(rel_scores),
            "median_score": _safe_median(rel_scores),
            "std_dev": _safe_std(rel_scores),
            "positive_updates": positive_updates,
            "negative_updates": negative_updates,
            "rejection_rate": (negative_updates / total_changes) if total_changes else None,
        }

    def b3_score_distribution(self, agent: str) -> Dict:
        values = list(self._relationship_scores_latest(agent).values())
        buckets = {
            "[0,1)": 0,
            "[1,2)": 0,
            "[2,3)": 0,
            "[3,4)": 0,
            "[4,5]": 0,
            "<0": 0,
        }
        for v in values:
            if v < 0:
                buckets["<0"] += 1
            elif v < 1:
                buckets["[0,1)"] += 1
            elif v < 2:
                buckets["[1,2)"] += 1
            elif v < 3:
                buckets["[2,3)"] += 1
            elif v < 4:
                buckets["[3,4)"] += 1
            else:
                buckets["[4,5]"] += 1

        return {
            "count": len(values),
            "min": min(values) if values else None,
            "max": max(values) if values else None,
            "mean": _safe_mean(values),
            "median": _safe_median(values),
            "std_dev": _safe_std(values),
            "score_ranges": buckets,
        }

    def b4_conversation_lines(self, agent: str) -> Dict:
        sent = 0
        received = 0
        partner_counts: Dict[str, int] = defaultdict(int)
        conv_ids = set()
        initiated_conv = set()

        for ev in self._event_iter(agent):
            et = ev.get("event_type")
            details = ev.get("details", {}) or {}
            if et == "conversation_message":
                conv_id = details.get("conversation_id")
                if conv_id is not None:
                    conv_ids.add(conv_id)
                sender = details.get("sender")
                recipients = details.get("recipients", []) or []
                if sender == agent:
                    sent += 1
                    for r in recipients:
                        partner_counts[str(r)] += 1
                else:
                    received += 1
            elif et == "conversation_started":
                participants = details.get("participants", []) or []
                conv_id = details.get("conversation_id")
                if participants and participants[0] == agent and conv_id is not None:
                    initiated_conv.add(conv_id)

        total_lines = sent + received
        conv_count = len(conv_ids)
        return {
            "total_lines": total_lines,
            "sent_lines": sent,
            "received_lines": received,
            "conversation_count": conv_count,
            "avg_lines_per_conversation": (total_lines / conv_count) if conv_count else None,
            "initiation_rate": (len(initiated_conv) / conv_count) if conv_count else None,
            "talk_to_listen_ratio": (sent / received) if received else (float("inf") if sent else None),
            "unique_partners": len(partner_counts),
            "lines_by_partner": dict(sorted(partner_counts.items())),
        }

    def per_agent_metrics(self) -> Dict[str, Dict]:
        out: Dict[str, Dict] = {}
        for agent in sorted(self.events_by_agent.keys()):
            out[agent] = {
                "time_to_first_relationship_minutes": self.b1_time_to_first_relationship_minutes(agent),
                "relationship_difficulty": self.b2_relationship_difficulty(agent),
                "score_distribution": self.b3_score_distribution(agent),
                "conversation": self.b4_conversation_lines(agent),
            }
        return out

    def _pair_relationship_score(self, a: str, b: str) -> Optional[float]:
        sa = self._relationship_scores_latest(a).get(b)
        sb = self._relationship_scores_latest(b).get(a)
        vals = [v for v in [sa, sb] if isinstance(v, (int, float))]
        return _safe_mean([float(v) for v in vals]) if vals else None

    def a4_pair_metrics(self) -> Dict[str, Dict]:
        agents = sorted(self.events_by_agent.keys())
        pair_data: Dict[str, Dict] = {}
        for i in range(len(agents)):
            for j in range(i + 1, len(agents)):
                a = agents[i]
                b = agents[j]
                conv = self._pair_conversation_lines(a, b)
                rel = self._pair_relationship_score(a, b)
                pair_data[f"{a}__{b}"] = {
                    "agents": [a, b],
                    "conversation_lines": conv,
                    "relationship_score": rel,
                    "efficiency": (rel / conv) if (rel is not None and conv > 0) else None,
                }
        return pair_data

    def _pair_conversation_lines(self, a: str, b: str) -> int:
        total = 0
        for ev in self._event_iter(a, "conversation_message"):
            details = ev.get("details", {}) or {}
            sender = details.get("sender")
            recipients = details.get("recipients", []) or []
            if sender == a and b in recipients:
                total += 1
            elif sender == b and a in recipients:
                total += 1
        return total

    def a4_correlation(self) -> Dict:
        pairs = self.a4_pair_metrics()
        xs: List[float] = []
        ys: List[float] = []
        for v in pairs.values():
            conv = v.get("conversation_lines")
            rel = v.get("relationship_score")
            if isinstance(conv, (int, float)) and isinstance(rel, (int, float)):
                xs.append(float(conv))
                ys.append(float(rel))

        corr = None
        if len(xs) >= 2:
            mx = mean(xs)
            my = mean(ys)
            num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
            denx = math.sqrt(sum((x - mx) ** 2 for x in xs))
            deny = math.sqrt(sum((y - my) ** 2 for y in ys))
            if denx > 0 and deny > 0:
                corr = num / (denx * deny)

        return {
            "pair_metrics": pairs,
            "pearson_correlation": corr,
            "sample_size": len(xs),
        }

    def _run_start_ts(self) -> Optional[datetime]:
        starts = [self._first_ts(agent) for agent in sorted(self.events_by_agent.keys())]
        starts = [ts for ts in starts if ts is not None]
        return min(starts) if starts else None

    def _pair_first_relationship_ts(self, a: str, b: str) -> Optional[datetime]:
        first_ts: Optional[datetime] = None
        for agent, target in ((a, b), (b, a)):
            for ev in self._event_iter(agent):
                et = ev.get("event_type")
                if et not in {"relationship_created", "relationship_updated"}:
                    continue
                details = ev.get("details", {}) or {}
                if str(details.get("target", "")).strip() != target:
                    continue
                is_new = bool(details.get("was_new_relationship", False))
                if et != "relationship_created" and not is_new:
                    continue
                ts = _parse_ts(str(ev.get("timestamp", "")))
                if ts is not None and (first_ts is None or ts < first_ts):
                    first_ts = ts
        return first_ts

    def pair_relationship_formation_minutes(self) -> Dict[str, Optional[float]]:
        start = self._run_start_ts()
        pair_minutes: Dict[str, Optional[float]] = {}
        for pair_key, pair_data in self.a4_pair_metrics().items():
            agents = pair_data.get("agents", []) or []
            if len(agents) != 2:
                pair_minutes[pair_key] = None
                continue
            ts = self._pair_first_relationship_ts(str(agents[0]), str(agents[1]))
            if start is None or ts is None:
                pair_minutes[pair_key] = None
            else:
                pair_minutes[pair_key] = (ts - start).total_seconds() / 60.0
        return pair_minutes

    @staticmethod
    def _eta(edge_count: int, node_count: int) -> Optional[float]:
        if node_count < 2:
            return None
        return (2.0 * float(edge_count)) / (float(node_count) * float(node_count - 1))

    def network_density_change(self, manifest: Optional[Dict] = None) -> Dict:
        nodes = sorted(self.events_by_agent.keys())
        if manifest and isinstance(manifest.get("agents"), list):
            nodes = sorted({str(a.get("name")) for a in manifest.get("agents", []) if a.get("name")}) or nodes

        node_count = len(nodes)
        if node_count < 2:
            return {
                "node_count": node_count,
                "edge_count_start": 0,
                "edge_count_end": 0,
                "eta_start": None,
                "eta_end": None,
                "eta_delta": None,
            }

        run_start = self._run_start_ts()
        edge_count_start = 0
        edge_count_end = 0

        for i in range(len(nodes)):
            for j in range(i + 1, len(nodes)):
                a = nodes[i]
                b = nodes[j]
                first_rel_ts = self._pair_first_relationship_ts(a, b)
                if first_rel_ts is None:
                    continue
                edge_count_end += 1
                if run_start is not None and first_rel_ts <= run_start:
                    edge_count_start += 1

        eta_start = self._eta(edge_count_start, node_count)
        eta_end = self._eta(edge_count_end, node_count)
        eta_delta = (eta_end - eta_start) if (eta_start is not None and eta_end is not None) else None

        return {
            "node_count": node_count,
            "edge_count_start": edge_count_start,
            "edge_count_end": edge_count_end,
            "eta_start": eta_start,
            "eta_end": eta_end,
            "eta_delta": eta_delta,
        }

    def pair_relationship_formation_minutes_by_catalog(self, scenario_manifest: Dict) -> Dict[str, List[Optional[float]]]:
        agents = scenario_manifest.get("agents", []) or []
        agent_catalog = {
            str(agent.get("name")): str(agent.get("catalog"))
            for agent in agents
            if agent.get("name") and agent.get("catalog")
        }
        catalog_order = list((scenario_manifest.get("catalogs") or {}).keys())
        if not catalog_order:
            catalog_order = sorted({c for c in agent_catalog.values() if c})

        by_catalog: Dict[str, List[Optional[float]]] = {
            f"({left},{right})": []
            for left, right in self._catalog_pairs(catalog_order)
        }

        run_start = self._run_start_ts()
        agent_names = sorted({str(a.get("name")) for a in agents if a.get("name")}) or sorted(self.events_by_agent.keys())
        for i in range(len(agent_names)):
            for j in range(i + 1, len(agent_names)):
                left = agent_names[i]
                right = agent_names[j]
                c1 = agent_catalog.get(left)
                c2 = agent_catalog.get(right)
                if not c1 or not c2:
                    continue
                c_left, c_right = sorted((c1, c2))
                cell_key = f"({c_left},{c_right})"
                if cell_key not in by_catalog:
                    by_catalog[cell_key] = []

                ts = self._pair_first_relationship_ts(left, right)
                if run_start is None or ts is None:
                    by_catalog[cell_key].append(None)
                else:
                    by_catalog[cell_key].append((ts - run_start).total_seconds() / 60.0)

        return by_catalog

    def network_structure_metrics(
        self,
        manifest: Optional[Dict] = None,
        relationship_threshold: float = 0.0,
    ) -> Dict:
        pair_metrics = self.a4_pair_metrics()
        nodes = sorted(self.events_by_agent.keys())
        if manifest and isinstance(manifest.get("agents"), list):
            nodes = sorted({str(a.get("name")) for a in manifest.get("agents", []) if a.get("name")}) or nodes

        agent_catalog: Dict[str, str] = {}
        if manifest and isinstance(manifest.get("agents"), list):
            for agent in manifest.get("agents", []):
                name = str(agent.get("name", "")).strip()
                catalog = str(agent.get("catalog", "")).strip()
                if name:
                    agent_catalog[name] = catalog

        adjacency = {node: set() for node in nodes}
        edge_weights: Dict[tuple[str, str], float] = {}
        node_strengths = {node: 0.0 for node in nodes}
        same_catalog_weight = 0.0
        total_weight = 0.0
        same_catalog_edges = 0
        total_edges = 0

        for pair_data in pair_metrics.values():
            agents = pair_data.get("agents", []) or []
            if len(agents) != 2:
                continue
            a, b = str(agents[0]), str(agents[1])
            rel = pair_data.get("relationship_score")
            if not isinstance(rel, (int, float)):
                continue
            weight = max(float(rel), 0.0)
            if weight <= relationship_threshold:
                continue
            if a not in adjacency:
                adjacency[a] = set()
                node_strengths[a] = 0.0
            if b not in adjacency:
                adjacency[b] = set()
                node_strengths[b] = 0.0
            key = tuple(sorted((a, b)))
            edge_weights[key] = weight
            adjacency[a].add(b)
            adjacency[b].add(a)
            node_strengths[a] += weight
            node_strengths[b] += weight
            total_weight += weight
            total_edges += 1
            if agent_catalog.get(a, "") and agent_catalog.get(a, "") == agent_catalog.get(b, ""):
                same_catalog_weight += weight
                same_catalog_edges += 1

        n_nodes = len(adjacency)
        edge_count = len(edge_weights)
        density = (2.0 * edge_count / (n_nodes * (n_nodes - 1))) if n_nodes > 1 else None

        clustering_values: List[float] = []
        triangle_count = 0
        triplet_count = 0
        for node, neighbors in adjacency.items():
            degree = len(neighbors)
            if degree < 2:
                continue
            possible = degree * (degree - 1) / 2.0
            triplet_count += possible
            local_triangles = 0
            neighbor_list = sorted(neighbors)
            for i, left in enumerate(neighbor_list):
                for right in neighbor_list[i + 1 :]:
                    if right in adjacency.get(left, set()):
                        local_triangles += 1
            triangle_count += local_triangles
            clustering_values.append(local_triangles / possible if possible > 0 else 0.0)

        average_clustering = _safe_mean(clustering_values)
        transitivity = (triangle_count / triplet_count) if triplet_count > 0 else None

        modularity = None
        catalog_modularity = None
        if total_weight > 0 and agent_catalog:
            communities: Dict[str, List[str]] = {}
            for node in adjacency.keys():
                communities.setdefault(agent_catalog.get(node, "__unknown__"), []).append(node)

            internal_weight_by_comm: Dict[str, float] = {community: 0.0 for community in communities}
            strength_by_comm: Dict[str, float] = {community: 0.0 for community in communities}
            for community, members in communities.items():
                member_set = set(members)
                strength_by_comm[community] = sum(node_strengths.get(member, 0.0) for member in members)
                for (left, right), weight in edge_weights.items():
                    if left in member_set and right in member_set:
                        internal_weight_by_comm[community] += weight

            modularity = 0.0
            two_w = 2.0 * total_weight
            for community in communities:
                internal = internal_weight_by_comm.get(community, 0.0)
                strength = strength_by_comm.get(community, 0.0)
                modularity += (internal / total_weight) - ((strength / two_w) ** 2)
            catalog_modularity = modularity

        catalog_assortativity = None
        if total_weight > 0 and agent_catalog:
            cats = sorted({label for label in agent_catalog.values() if label})
            if cats:
                cat_index = {cat: idx for idx, cat in enumerate(cats)}
                e_matrix = [[0.0 for _ in cats] for _ in cats]
                for (left, right), weight in edge_weights.items():
                    cat_left = agent_catalog.get(left, "")
                    cat_right = agent_catalog.get(right, "")
                    if not cat_left or not cat_right:
                        continue
                    i = cat_index[cat_left]
                    j = cat_index[cat_right]
                    if i == j:
                        e_matrix[i][j] += weight / total_weight
                    else:
                        e_matrix[i][j] += weight / (2.0 * total_weight)
                        e_matrix[j][i] += weight / (2.0 * total_weight)

                row_sums = [sum(row) for row in e_matrix]
                trace = sum(e_matrix[i][i] for i in range(len(cats)))
                sum_sq = sum(v * v for v in row_sums)
                if 1.0 - sum_sq != 0:
                    catalog_assortativity = (trace - sum_sq) / (1.0 - sum_sq)

        same_catalog_edge_ratio = (same_catalog_edges / total_edges) if total_edges else None
        same_catalog_weight_ratio = (same_catalog_weight / total_weight) if total_weight else None

        return {
            "node_count": n_nodes,
            "edge_count": edge_count,
            "density": density,
            "average_clustering": average_clustering,
            "transitivity": transitivity,
            "modularity": catalog_modularity,
            "catalog_assortativity": catalog_assortativity,
            "same_catalog_edge_ratio": same_catalog_edge_ratio,
            "same_catalog_weight_ratio": same_catalog_weight_ratio,
            "relationship_threshold": relationship_threshold,
        }

    @staticmethod
    def _catalog_pairs(catalog_ids: List[str]) -> List[Tuple[str, str]]:
        pairs = []
        for i, a in enumerate(catalog_ids):
            for b in catalog_ids[i:]:
                pairs.append((a, b))
        return pairs

    def catalog_pair_matrix(self, scenario_manifest: Dict) -> Dict:
        agents = scenario_manifest.get("agents", [])
        by_catalog: Dict[str, List[str]] = defaultdict(list)
        for a in agents:
            by_catalog[str(a["catalog"])].append(str(a["name"]))

        catalog_order = list(scenario_manifest.get("catalogs", {}).keys())
        matrix = {}
        for c1, c2 in self._catalog_pairs(catalog_order):
            names1 = by_catalog.get(c1, [])
            names2 = by_catalog.get(c2, [])
            pair_rows = []
            for n1 in names1:
                for n2 in names2:
                    if c1 == c2 and n1 >= n2:
                        continue
                    rel = self._pair_relationship_score(n1, n2)
                    conv = self._pair_conversation_lines(n1, n2)
                    pair_rows.append(
                        {
                            "agent1": n1,
                            "agent2": n2,
                            "relationship_score": rel,
                            "conversation_lines": conv,
                        }
                    )
            matrix[f"({c1},{c2})"] = {
                "catalogs": [c1, c2],
                "agent_pairs": pair_rows,
                "aggregated": {
                    "relationship_pair_count": sum(
                        1 for p in pair_rows if isinstance(p.get("relationship_score"), (int, float))
                    ),
                    "mean_relationship_score": _safe_mean([
                        p["relationship_score"]
                        for p in pair_rows
                        if isinstance(p.get("relationship_score"), (int, float))
                    ]),
                    "mean_conversation_lines": _safe_mean([
                        float(p["conversation_lines"]) for p in pair_rows
                    ]),
                    "pair_count": len(pair_rows),
                },
            }
        return matrix

    @staticmethod
    def _weighted_mean(values: List[float], weights: List[float]) -> Optional[float]:
        if not values or not weights or len(values) != len(weights):
            return None
        denom = sum(weights)
        if denom <= 0:
            return None
        return sum(v * w for v, w in zip(values, weights)) / denom

    def catalog_pair_normalized_summary(self, matrix: Dict) -> Dict:
        """Build fair summaries so i=j cells are not drowned by i!=j cells.

        Method:
        - Equal-weighted by matrix cell: each (wi,wj) contributes once.
        - Stratified views for within-catalog (i=j) and cross-catalog (i!=j).
        - Pair-weighted view is retained for transparency.
        """
        cell_rows = []
        for key, cell in (matrix or {}).items():
            aggr = (cell or {}).get("aggregated", {}) or {}
            catalogs = (cell or {}).get("catalogs", []) or []
            if len(catalogs) != 2:
                continue
            rel = aggr.get("mean_relationship_score")
            conv = aggr.get("mean_conversation_lines")
            pair_count = int(aggr.get("pair_count") or 0)
            same_catalog = catalogs[0] == catalogs[1]
            cell_rows.append(
                {
                    "cell": key,
                    "same_catalog": same_catalog,
                    "pair_count": pair_count,
                    "mean_relationship_score": rel,
                    "mean_conversation_lines": conv,
                }
            )

        def _eq_weight(rows: List[Dict]) -> Dict:
            rel_vals = [float(r["mean_relationship_score"]) for r in rows if isinstance(r.get("mean_relationship_score"), (int, float))]
            conv_vals = [float(r["mean_conversation_lines"]) for r in rows if isinstance(r.get("mean_conversation_lines"), (int, float))]
            return {
                "cell_count": len(rows),
                "mean_relationship_score": _safe_mean(rel_vals),
                "mean_conversation_lines": _safe_mean(conv_vals),
            }

        def _pair_weight(rows: List[Dict]) -> Dict:
            rel_vals = [float(r["mean_relationship_score"]) for r in rows if isinstance(r.get("mean_relationship_score"), (int, float))]
            rel_w = [float(r["pair_count"]) for r in rows if isinstance(r.get("mean_relationship_score"), (int, float))]
            conv_vals = [float(r["mean_conversation_lines"]) for r in rows if isinstance(r.get("mean_conversation_lines"), (int, float))]
            conv_w = [float(r["pair_count"]) for r in rows if isinstance(r.get("mean_conversation_lines"), (int, float))]
            return {
                "cell_count": len(rows),
                "total_pair_count": sum(int(r.get("pair_count") or 0) for r in rows),
                "mean_relationship_score": self._weighted_mean(rel_vals, rel_w),
                "mean_conversation_lines": self._weighted_mean(conv_vals, conv_w),
            }

        within = [r for r in cell_rows if r["same_catalog"]]
        cross = [r for r in cell_rows if not r["same_catalog"]]

        return {
            "method": "cell_level_equal_weighting",
            "overall_equal_weighted": _eq_weight(cell_rows),
            "within_catalog_equal_weighted": _eq_weight(within),
            "cross_catalog_equal_weighted": _eq_weight(cross),
            "overall_pair_weighted": _pair_weight(cell_rows),
            "cells": cell_rows,
        }
