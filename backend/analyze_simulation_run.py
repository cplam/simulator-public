#!/usr/bin/env python3
"""
Analyze one simulation run folder and generate:
1) coarse-grained pattern metrics (2A)
2) qualitative trajectory case-study timelines (2B)

Expected run folder structure:
  simulation_YYYY-MM-DD_HH-MM-SS/
    simulation_...txt
    simulation_...(conv).txt
    agent_<name>.jsonl
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


@dataclass
class AgentLog:
    name: str
    snapshots: List[Dict[str, Any]]
    events: List[Dict[str, Any]]


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Analyze simulation run agent logs for patterns and trajectory stories."
    )
    parser.add_argument(
        "--run-dir",
        type=str,
        default=None,
        help="Path to one simulation run folder. If omitted, auto-select latest folder.",
    )
    parser.add_argument(
        "--log-root",
        type=str,
        default="database/simulation_log",
        help="Root folder containing simulation run folders.",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=5,
        help="Top K items for rankings in summary.",
    )
    parser.add_argument(
        "--max-timeline-events",
        type=int,
        default=15,
        help="Maximum notable timeline events per agent in the report.",
    )
    return parser.parse_args()


def _to_dt(value: str) -> Optional[datetime]:
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    for candidate in (
        text,
        text.replace("Z", "+00:00"),
        text.replace("/", "-"),
    ):
        try:
            return datetime.fromisoformat(candidate)
        except Exception:
            continue
    return None


def _extract_run_year(run_name: str) -> Optional[str]:
    match = re.search(r"simulation_(\d{4})-\d{2}-\d{2}", run_name or "")
    return match.group(1) if match else None


def _day_key(timestamp: Any, run_year: Optional[str] = None) -> str:
    ts = str(timestamp or "").strip()
    if not ts:
        return "unknown"

    dt = _to_dt(ts)
    if dt is not None:
        return dt.strftime("%Y-%m-%d")

    m_full = re.match(r"^(\d{4}-\d{2}-\d{2})", ts)
    if m_full:
        return m_full.group(1)

    m_short = re.match(r"^(\d{2}-\d{2})", ts)
    if m_short:
        return f"{run_year}-{m_short.group(1)}" if run_year else m_short.group(1)

    return "unknown"


def _sort_key(record: Dict[str, Any], index: int) -> Tuple[int, str, int]:
    ts = str(record.get("timestamp", ""))
    dt = _to_dt(ts)
    if dt is None:
        return (1, ts, index)
    return (0, dt.isoformat(), index)


def _find_latest_run(log_root: Path) -> Optional[Path]:
    if not log_root.exists():
        return None
    candidates = [p for p in log_root.iterdir() if p.is_dir() and p.name.startswith("simulation_")]
    if not candidates:
        return None
    return sorted(candidates, key=lambda p: p.name)[-1]


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows

    with path.open("r", encoding="utf-8") as fh:
        for idx, raw in enumerate(fh, start=1):
            line = raw.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except Exception:
                rows.append(
                    {
                        "kind": "parse_error",
                        "timestamp": "",
                        "event_type": "invalid_json_line",
                        "details": {"line": idx, "raw": line[:200]},
                    }
                )
                continue
            rows.append(obj)
    return rows


def _load_agent_logs(run_dir: Path) -> Dict[str, AgentLog]:
    data: Dict[str, AgentLog] = {}

    for file_path in sorted(run_dir.glob("agent_*.jsonl")):
        rows = _read_jsonl(file_path)
        snapshots: List[Dict[str, Any]] = []
        events: List[Dict[str, Any]] = []

        for i, row in enumerate(rows):
            if not isinstance(row, dict):
                continue
            kind = row.get("kind")
            if kind == "snapshot":
                snapshots.append(row)
            else:
                events.append(row)

        snapshots = [
            row
            for _, row in sorted(
                enumerate(snapshots), key=lambda pair: _sort_key(pair[1], pair[0])
            )
        ]
        events = [
            row
            for _, row in sorted(
                enumerate(events), key=lambda pair: _sort_key(pair[1], pair[0])
            )
        ]

        if rows:
            inferred_name = rows[0].get("agent") if isinstance(rows[0], dict) else None
        else:
            inferred_name = None

        if not inferred_name:
            inferred_name = file_path.stem.replace("agent_", "", 1)

        data[str(inferred_name)] = AgentLog(
            name=str(inferred_name), snapshots=snapshots, events=events
        )

    return data


def _safe_num(value: Any) -> Optional[float]:
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _venue_transitions(snapshots: Iterable[Dict[str, Any]]) -> List[str]:
    venues: List[str] = []
    last = None
    for s in snapshots:
        venue = ((s.get("state") or {}).get("venue"))
        if venue is None:
            continue
        venue_text = str(venue)
        if venue_text != last:
            venues.append(venue_text)
            last = venue_text
    return venues


def _agent_pattern_summary(agent_log: AgentLog, top_k: int) -> Dict[str, Any]:
    snapshots = agent_log.snapshots
    events = agent_log.events

    known_series: List[float] = []
    avg_score_series: List[float] = []
    type_first: Dict[str, int] = {}
    type_last: Dict[str, int] = {}

    if snapshots:
        first_rel = snapshots[0].get("relationships") or {}
        last_rel = snapshots[-1].get("relationships") or {}
        type_first = dict((first_rel.get("by_type") or {}))
        type_last = dict((last_rel.get("by_type") or {}))

    for s in snapshots:
        rel = s.get("relationships") or {}
        known_count = _safe_num(rel.get("known_count"))
        avg_score = _safe_num(rel.get("avg_score"))
        if known_count is not None:
            known_series.append(known_count)
        if avg_score is not None:
            avg_score_series.append(avg_score)

    event_counter: Counter[str] = Counter()
    partner_counter: Counter[str] = Counter()

    for e in events:
        event_type = str(e.get("event_type") or "unknown")
        event_counter[event_type] += 1

        details = e.get("details") or {}
        target = details.get("target")
        if target:
            partner_counter[str(target)] += 1
        recipients = details.get("recipients")
        if isinstance(recipients, list):
            for r in recipients:
                if r:
                    partner_counter[str(r)] += 1

    known_delta = None
    if len(known_series) >= 2:
        known_delta = known_series[-1] - known_series[0]

    avg_delta = None
    if len(avg_score_series) >= 2:
        avg_delta = avg_score_series[-1] - avg_score_series[0]

    top_partners = [
        {"agent": name, "interaction_count": count}
        for name, count in partner_counter.most_common(top_k)
    ]

    return {
        "agent": agent_log.name,
        "snapshot_count": len(snapshots),
        "event_count": len(events),
        "relationship_known": {
            "start": known_series[0] if known_series else None,
            "end": known_series[-1] if known_series else None,
            "delta": known_delta,
            "max": max(known_series) if known_series else None,
        },
        "relationship_avg_score": {
            "start": avg_score_series[0] if avg_score_series else None,
            "end": avg_score_series[-1] if avg_score_series else None,
            "delta": avg_delta,
        },
        "relationship_type_evolution": {
            "start": type_first,
            "end": type_last,
        },
        "event_type_counts": dict(event_counter),
        "top_interaction_partners": top_partners,
        "venue_transitions": _venue_transitions(snapshots),
    }


def _extract_notable_events(agent_log: AgentLog, max_events: int) -> List[Dict[str, Any]]:
    notable: List[Dict[str, Any]] = []

    # Build venue transitions from snapshots as story anchors.
    last_venue = None
    for s in agent_log.snapshots:
        venue = ((s.get("state") or {}).get("venue"))
        if venue is None:
            continue
        venue_text = str(venue)
        if venue_text != last_venue:
            notable.append(
                {
                    "timestamp": s.get("timestamp"),
                    "event": "venue_changed",
                    "details": {"venue": venue_text},
                }
            )
            last_venue = venue_text

    for e in agent_log.events:
        event_type = str(e.get("event_type") or "unknown")
        details = e.get("details") or {}

        if event_type in {
            "conversation_started",
            "conversation_joined",
            "conversation_left",
            "conversation_ended",
            "relationship_created",
        }:
            notable.append(
                {
                    "timestamp": e.get("timestamp"),
                    "event": event_type,
                    "details": details,
                }
            )
            continue

        if event_type == "relationship_updated":
            old_score = _safe_num(details.get("old_score"))
            new_score = _safe_num(details.get("new_score"))
            old_type = details.get("old_type")
            new_type = details.get("new_type")

            is_type_change = old_type is not None and new_type is not None and old_type != new_type
            large_jump = (
                old_score is not None
                and new_score is not None
                and abs(new_score - old_score) >= 15
            )

            if is_type_change or large_jump:
                notable.append(
                    {
                        "timestamp": e.get("timestamp"),
                        "event": event_type,
                        "details": details,
                    }
                )

    notable_sorted = [
        row
        for _, row in sorted(
            enumerate(notable), key=lambda pair: _sort_key(pair[1], pair[0])
        )
    ]
    return notable_sorted[:max_events]


def _pair_key(a: str, b: str) -> Tuple[str, str]:
    if a <= b:
        return (a, b)
    return (b, a)


def _global_summary(agent_logs: Dict[str, AgentLog], top_k: int) -> Dict[str, Any]:
    event_type_counter: Counter[str] = Counter()
    pair_counter: Counter[Tuple[str, str]] = Counter()

    total_snapshots = 0
    total_events = 0

    for agent_name, log in agent_logs.items():
        total_snapshots += len(log.snapshots)
        total_events += len(log.events)

        for e in log.events:
            event_type = str(e.get("event_type") or "unknown")
            event_type_counter[event_type] += 1

            details = e.get("details") or {}
            if event_type == "conversation_message":
                recipients = details.get("recipients")
                if isinstance(recipients, list):
                    for r in recipients:
                        if r:
                            pair_counter[_pair_key(agent_name, str(r))] += 1
            if event_type in {"relationship_updated", "relationship_created"}:
                target = details.get("target")
                if target:
                    pair_counter[_pair_key(agent_name, str(target))] += 1

    top_pairs = [
        {"pair": [a, b], "weight": count}
        for (a, b), count in pair_counter.most_common(top_k)
    ]

    return {
        "agent_count": len(agent_logs),
        "total_snapshots": total_snapshots,
        "total_events": total_events,
        "event_type_counts": dict(event_type_counter),
        "top_interaction_pairs": top_pairs,
    }


def _daily_analysis(agent_logs: Dict[str, AgentLog], run_name: str) -> Dict[str, Any]:
    run_year = _extract_run_year(run_name)
    global_by_day: Dict[str, Dict[str, Any]] = {}
    per_agent_by_day: Dict[str, Dict[str, Dict[str, Any]]] = {}

    for agent_name, log in agent_logs.items():
        day_buckets: Dict[str, Dict[str, Any]] = {}

        for s in log.snapshots:
            day = _day_key(s.get("timestamp"), run_year=run_year)
            if day not in day_buckets:
                day_buckets[day] = {
                    "snapshot_count": 0,
                    "event_count": 0,
                    "event_type_counts": Counter(),
                    "relationship_known_start": None,
                    "relationship_known_end": None,
                    "relationship_avg_score_start": None,
                    "relationship_avg_score_end": None,
                }
            bucket = day_buckets[day]
            bucket["snapshot_count"] += 1

            rel = s.get("relationships") or {}
            known = _safe_num(rel.get("known_count"))
            avg = _safe_num(rel.get("avg_score"))

            if known is not None and bucket["relationship_known_start"] is None:
                bucket["relationship_known_start"] = known
            if known is not None:
                bucket["relationship_known_end"] = known

            if avg is not None and bucket["relationship_avg_score_start"] is None:
                bucket["relationship_avg_score_start"] = avg
            if avg is not None:
                bucket["relationship_avg_score_end"] = avg

        for e in log.events:
            day = _day_key(e.get("timestamp"), run_year=run_year)
            if day not in day_buckets:
                day_buckets[day] = {
                    "snapshot_count": 0,
                    "event_count": 0,
                    "event_type_counts": Counter(),
                    "relationship_known_start": None,
                    "relationship_known_end": None,
                    "relationship_avg_score_start": None,
                    "relationship_avg_score_end": None,
                }
            bucket = day_buckets[day]
            bucket["event_count"] += 1
            bucket["event_type_counts"][str(e.get("event_type") or "unknown")] += 1

        per_agent_by_day[agent_name] = {}
        for day in sorted(day_buckets.keys()):
            b = day_buckets[day]
            known_delta = None
            if b["relationship_known_start"] is not None and b["relationship_known_end"] is not None:
                known_delta = b["relationship_known_end"] - b["relationship_known_start"]

            avg_delta = None
            if b["relationship_avg_score_start"] is not None and b["relationship_avg_score_end"] is not None:
                avg_delta = b["relationship_avg_score_end"] - b["relationship_avg_score_start"]

            per_agent_by_day[agent_name][day] = {
                "snapshot_count": b["snapshot_count"],
                "event_count": b["event_count"],
                "event_type_counts": dict(b["event_type_counts"]),
                "relationship_known_delta": known_delta,
                "relationship_avg_score_delta": avg_delta,
            }

            if day not in global_by_day:
                global_by_day[day] = {
                    "snapshot_count": 0,
                    "event_count": 0,
                    "event_type_counts": Counter(),
                    "active_agents": 0,
                }
            gb = global_by_day[day]
            gb["snapshot_count"] += b["snapshot_count"]
            gb["event_count"] += b["event_count"]
            gb["event_type_counts"].update(b["event_type_counts"])
            gb["active_agents"] += 1

    return {
        "days": {
            day: {
                "snapshot_count": item["snapshot_count"],
                "event_count": item["event_count"],
                "event_type_counts": dict(item["event_type_counts"]),
                "active_agents": item["active_agents"],
            }
            for day, item in sorted(global_by_day.items())
        },
        "per_agent": per_agent_by_day,
    }


def _make_case_studies(agent_logs: Dict[str, AgentLog], max_events: int) -> List[Dict[str, Any]]:
    studies: List[Dict[str, Any]] = []

    for _, log in sorted(agent_logs.items(), key=lambda x: x[0]):
        trajectory = _venue_transitions(log.snapshots)
        notable = _extract_notable_events(log, max_events=max_events)

        studies.append(
            {
                "agent": log.name,
                "story_arc": {
                    "trajectory": trajectory,
                    "notable_events": notable,
                },
            }
        )

    return studies


def _render_markdown(summary: Dict[str, Any]) -> str:
    lines: List[str] = []

    run_name = summary.get("run_name")
    lines.append(f"# Simulation Run Analysis: {run_name}")
    lines.append("")

    lines.append("## 2A Pattern Summary")
    global_data = summary.get("global", {})
    lines.append(f"- Agent count: {global_data.get('agent_count', 0)}")
    lines.append(f"- Total snapshots: {global_data.get('total_snapshots', 0)}")
    lines.append(f"- Total events: {global_data.get('total_events', 0)}")

    lines.append("- Event type counts:")
    for k, v in sorted((global_data.get("event_type_counts") or {}).items()):
        lines.append(f"  - {k}: {v}")

    lines.append("- Top interaction pairs:")
    for item in global_data.get("top_interaction_pairs", []):
        pair = item.get("pair", ["?", "?"])
        weight = item.get("weight", 0)
        lines.append(f"  - {pair[0]} <-> {pair[1]}: {weight}")

    lines.append("")
    lines.append("### Per-Agent Pattern Highlights")
    for item in summary.get("agents", []):
        rel_known = item.get("relationship_known", {})
        lines.append(
            f"- {item.get('agent')}: snapshots={item.get('snapshot_count', 0)}, "
            f"events={item.get('event_count', 0)}, "
            f"known_relationship_delta={rel_known.get('delta')}"
        )

    lines.append("")
    lines.append("## Daily Analysis")
    daily = summary.get("daily", {})
    days = daily.get("days", {})
    per_agent_daily = daily.get("per_agent", {})

    if not days:
        lines.append("- (no daily buckets)")
    else:
        for day, item in days.items():
            lines.append(f"### {day}")
            lines.append(
                f"- Global: snapshots={item.get('snapshot_count', 0)}, events={item.get('event_count', 0)}, active_agents={item.get('active_agents', 0)}"
            )
            lines.append("- Global event type counts:")
            for k, v in sorted((item.get("event_type_counts") or {}).items()):
                lines.append(f"  - {k}: {v}")

            lines.append("- Per-agent:")
            for agent_name in sorted(per_agent_daily.keys()):
                agent_day = (per_agent_daily.get(agent_name) or {}).get(day)
                if not agent_day:
                    continue
                lines.append(
                    f"  - {agent_name}: snapshots={agent_day.get('snapshot_count', 0)}, events={agent_day.get('event_count', 0)}, known_delta={agent_day.get('relationship_known_delta')}, avg_score_delta={agent_day.get('relationship_avg_score_delta')}"
                )

    lines.append("")
    lines.append("## 2B Qualitative Case Studies")
    for case in summary.get("case_studies", []):
        lines.append(f"### Agent: {case.get('agent')}")

        trajectory = ((case.get("story_arc") or {}).get("trajectory")) or []
        if trajectory:
            lines.append(f"- Venue trajectory: {' -> '.join(trajectory)}")
        else:
            lines.append("- Venue trajectory: (no snapshot trajectory)")

        lines.append("- Notable events:")
        events = ((case.get("story_arc") or {}).get("notable_events")) or []
        if not events:
            lines.append("  - (none)")
        else:
            for e in events:
                lines.append(
                    f"  - [{e.get('timestamp')}] {e.get('event')} | {json.dumps(e.get('details', {}), ensure_ascii=False)}"
                )

    lines.append("")
    lines.append("---")
    lines.append("Generated by analyze_simulation_run.py")
    lines.append("")
    return "\n".join(lines)


def generate_analysis_for_run(
    run_dir: Path,
    top_k: int = 5,
    max_timeline_events: int = 15,
) -> Tuple[Path, Path]:
    """Generate analysis artifacts for one simulation run directory."""
    run_dir = Path(run_dir).expanduser().resolve()
    if not run_dir.exists() or not run_dir.is_dir():
        raise ValueError(f"Invalid run directory: {run_dir}")

    agent_logs = _load_agent_logs(run_dir)
    summary = {
        "run_name": run_dir.name,
        "run_dir": str(run_dir),
        "global": _global_summary(agent_logs, top_k=top_k),
        "daily": _daily_analysis(agent_logs, run_name=run_dir.name),
        "agents": [
            _agent_pattern_summary(log, top_k=top_k)
            for _, log in sorted(agent_logs.items(), key=lambda x: x[0])
        ],
        "case_studies": _make_case_studies(
            agent_logs, max_events=max_timeline_events
        ),
    }

    out_json = run_dir / "analysis_summary.json"
    out_md = run_dir / "analysis_report.md"

    out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    out_md.write_text(_render_markdown(summary), encoding="utf-8")
    return out_json, out_md


def main() -> int:
    args = _parse_args()

    if args.run_dir:
        run_dir = Path(args.run_dir).expanduser().resolve()
    else:
        log_root = Path(args.log_root).expanduser().resolve()
        latest = _find_latest_run(log_root)
        if latest is None:
            print(f"No simulation run folder found under: {log_root}")
            return 1
        run_dir = latest

    try:
        out_json, out_md = generate_analysis_for_run(
            run_dir=run_dir,
            top_k=args.top_k,
            max_timeline_events=args.max_timeline_events,
        )
    except ValueError as exc:
        print(str(exc))
        return 1

    print(f"Run dir: {run_dir}")
    print(f"Wrote: {out_json}")
    print(f"Wrote: {out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
