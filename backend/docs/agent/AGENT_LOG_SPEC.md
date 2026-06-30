# Agent Log Specification

This document explains what gets generated in each agent log file for one simulation run.

## Where the files are

For each simulation run, logs are written under:

- `backend/database/simulation_log/simulation_YYYY-MM-DD_HH-MM-SS/`

Agent logs are JSON Lines files:

- `agent_<agent_name>.jsonl`

Each line is one JSON object (append-only timeline).

## Format overview

Every line has this high-level shape:

```json
{
  "timestamp": "2026-05-01 07:15:00",
  "kind": "snapshot | event",
  "agent": "Ada",
  "...": "payload fields"
}
```

- `timestamp`: simulation datetime string
- `kind`: 
  - `snapshot`: periodic state capture
  - `event`: interaction/update event
- `agent`: agent name (owner of this log line)

---

## 1) Snapshot entries

Generated at each `time_unit` tick for each agent.

```json
{
  "timestamp": "2026-05-01 07:15:00",
  "kind": "snapshot",
  "agent": "Ada",
  "state": {
    "position": [12, 34],
    "venue": { "area": "Park", "facility": "Bench" },
    "movement": { "active": true, "target_venue": "Library" },
    "activity": { "active": true, "activity_name": "walking" },
    "conversation": { "active": false, "conversation_id": null }
  },
  "relationships": {
    "known_count": 3,
    "by_type": { "friend": 2, "acquaintance": 1 },
    "scored_count": 3,
    "avg_score": 42.7,
    "strongest": { "agent": "Bob", "score": 78.0, "type": "friend" },
    "weakest": { "agent": "Carl", "score": 15.0, "type": "acquaintance" }
  }
}
```

### Snapshot fields

- `state.position`: current tile/grid position
- `state.venue`: current venue object (if available)
- `state.movement`: movement state dict
- `state.activity`: activity state dict
- `state.conversation`: conversation state dict
- `relationships.known_count`: number of relationship entries
- `relationships.by_type`: count by relationship type
- `relationships.scored_count`: number of relationships with numeric score
- `relationships.avg_score`: mean relationship score
- `relationships.strongest/weakest`: strongest and weakest links by score

---

## 2) Event entries

Event entries record key timeline events.

### 2.1 Conversation events

Generated in conversation lifecycle handling.

Possible `event_type` values:

- `conversation_started`
- `conversation_joined`
- `conversation_message`
- `conversation_left`
- `conversation_ended`

Example:

```json
{
  "timestamp": "2026-05-01 07:18:00",
  "kind": "event",
  "agent": "Ada",
  "event_type": "conversation_message",
  "details": {
    "conversation_id": 12,
    "turn": 3,
    "sender": "Ada",
    "recipients": ["Bob"],
    "content": "Good morning!"
  }
}
```

### 2.2 Relationship update events

Generated when relationship update logic runs after joint activity.

`event_type`:

- `relationship_created`
- `relationship_updated`

Example:

```json
{
  "timestamp": "2026-05-01 07:30:00",
  "kind": "event",
  "agent": "Ada",
  "event_type": "relationship_updated",
  "details": {
    "target": "Bob",
    "source": "joint_activity",
    "activity": "chatting",
    "location": "Park - Bench",
    "old_score": 41,
    "new_score": 48,
    "old_type": "acquaintance",
    "new_type": "friend"
  }
}
```

`relationship_created` uses the same `details` shape, with `old_score`/`old_type`
typically null for first-time relationship records.

### 2.3 Memory lifecycle events

Generated when a memory is created and later scored.

`event_type`:

- `memory_created`
- `memory_scored`

Example:

```json
{
  "timestamp": "2026-05-01 07:35:00",
  "kind": "event",
  "agent": "Ada",
  "event_type": "memory_scored",
  "details": {
    "source": "create_memory_from_event",
    "memory": {
      "timestamp": "2026-05-01 07:35:00",
      "details": "Spent time doing 'chatting' at Park - Bench with Bob.",
      "involved_agents": ["Bob"],
      "importance": 7,
      "happiness": 4,
      "memory_kind": "generic"
    },
    "stream": {
      "short_term_count": 15,
      "long_term_count": 3
    }
  }
}
```

---

## 3) How to use this for analysis

### For pattern analysis (2A)

Use snapshots and event counts to compute:

- relationship count trend over time (`known_count`)
- relationship type evolution (`by_type`)
- avg score trend (`avg_score`)
- interaction intensity by event type
- frequent interaction partners from `conversation_message` + `relationship_created/relationship_updated`
- memory scoring trend from `memory_created` + `memory_scored`

### For qualitative case studies (2B)

Use timeline reconstruction per agent:

- movement trajectory from `state.position` / `state.venue`
- social arc from conversation lifecycle events
- turning points from `relationship_created/relationship_updated` (especially type changes, large score jump)
- reflection arc from memory events (what gets remembered and how strongly it is scored)

### Daily report support

The analysis script also generates per-day summaries in `analysis_report.md` and
`analysis_summary.json` under `daily`.

Daily summary includes:

- global snapshots/events count by day
- global event type counts by day
- per-agent daily snapshots/events count
- per-agent daily relationship deltas (known_count and avg_score)

---

## 4) Notes

- File format is JSONL (one JSON per line), so streaming and incremental parsing are easy.
- Timestamps are simulation-time strings from backend sandbox clock.
- `details` keys can vary by `event_type`; consumers should parse by `event_type` first.
- If no conversations/relationship updates occur, a file may contain only snapshot entries.
- If agent log generation is disabled in settings, these files may not be produced.
