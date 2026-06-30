# Refactor Code Review – Agent & AgentManager Decomposition

## Overview

Both `Agent.py` (1,977 lines) and `AgentManager.py` (1,168 lines) had grown into
*god-classes* – single files responsible for every aspect of their domain with no
internal boundaries.  This refactor splits each file into a focused sub-package
using two complementary patterns:

| Original | Strategy | New location |
|---|---|---|
| `Agent.py` | **Mixin inheritance** | `backend/src/agent/` |
| `AgentManager.py` | **Composition** | `backend/src/management/` |

Both `Agent.py` and `AgentManager.py` now contain 9-line backward-compat shims so
that **no call-site outside the two packages needs to change**.

---

## 1  `backend/src/agent/` – Agent package

The `Agent` class is rebuilt by inheriting ten single-responsibility *mixin*
classes assembled via Python's MRO.

### File map

```
src/agent/
├── __init__.py          ← public surface (re-exports Agent + constants)
├── _constants.py        ← module-level constants, LLM singleton, utilities
├── _state.py            ← AgentStateMixin  – multi-layer state machine
├── _activity.py         ← AgentActivityMixin  – activity lifecycle
├── _conversation.py     ← AgentConversationMixin  – LLM conversation logic
├── _memory.py           ← AgentMemoryMixin  – scoring, storage, retrieval
├── _movement.py         ← AgentMovementMixin  – pathfinding, navigation, vision
├── _ticking.py          ← AgentTickingMixin  – event buffer, job dispatch, tick handlers
├── _planning.py         ← AgentPlanningMixin  – todo-list generation
├── _relationships.py    ← AgentRelationshipMixin  – pair-score updates
├── _llm_invoke.py       ← AgentLLMMixin  – core invoke loop + vision
├── _persistence.py      ← AgentPersistenceMixin  – file-locked JSON save
└── _core.py             ← Agent  – __init__ + mixin assembly
```

### `_constants.py`

**Responsibility:** Single source of truth for all module-level constants and the
shared LLM singleton.

| Symbol | Purpose |
|---|---|
| `RECENT_MEMORY_K = 3` | How many memories to retrieve per invoke |
| `GROUP_CONV_*` | Four group-conversation throttle limits |
| `MOVING_SPEED = 6` | World-units per tick |
| `PROMPTS_PATH` | Relative path to `prompts.json` |
| `CONVERSATION_INSTRUCTION` | System-prompt suffix for 1-on-1 chat |
| `GROUP_CONVERSATION_INSTRUCTION` | System-prompt suffix for group chat |
| `DEFAULT_RELATIONSHIP` | Template dict for new agent relationships |
| `MemoryEvent` | `TypedDict` for structured memory entries |
| `MODEL` | Global `LLM('DeepSeek-V3')` singleton |
| `synchronized_method` | Decorator – wraps a method in `self._lock` |
| `load_prompts()` | Loads `prompts.json` at import time |

---

### `_state.py` – `AgentStateMixin`

**Responsibility:** Three-layer concurrent state machine
(`activity_state`, `conversation_state`, `movement_state`).

| Method | Responsibility |
|---|---|
| `get_active_states` | List of active state strings (chatting, moving, activity, waiting, idle) |
| `get_display_state` | UI-friendly state label |
| `is_idle / is_doing_activity / is_having_conversation / is_moving / is_waiting` | Boolean predicates |
| `get_activity_state / get_conversation_state / get_movement_state` | State dict accessors |
| `reset_action_states` | Reset all three state layers to defaults |
| `_start_activity` | Mark activity active, create start memory |
| `_complete_activity` | Mark complete, create memory, trigger relationship updates |
| `_end_moving` | Clear movement path and state |
| `_start_conversation` | Set conversation active, clear movement |

---

### `_movement.py` – `AgentMovementMixin`

**Responsibility:** Movement state, pathfinding, navigation, and agent visibility/sighting.

| Method | Responsibility |
|---|---|
| `_mark_agents_seen` | Record which agents were seen and when |
| `_is_newly_seen` | Check if agent was recently seen (cooldown) |
| `is_newly_seen_cooldown_finished` | Check if cooldown has elapsed for a named agent |
| `newly_seen_cooldown_remaining_minutes` | Minutes left in newly-seen cooldown |
| `_init_movement` | Initialize movement-related fields |
| `get_visible_agents` | Return agents within vision radius |
| `get_agents_in_same_venue` | Return co-located agents in same facility |
| `move_to_area` | Begin pathfinding toward a map area/facility |
| `_tick_movement` | Advance pathfinding one step per tick |
| `_reached_destination` | Callback when movement finishes |

---

### `_ticking.py` – `AgentTickingMixin`

**Responsibility:** Event buffer management, job dispatch, and per-tick progress handlers.

| Method | Responsibility |
|---|---|
| `queue_event` | Push an event (conversation message, etc.) into the event buffer |
| `clear_conversation_events` | Remove all conversation-related events from buffer |
| `_sort_event_buffer` | Sort events by priority/turn order |
| `_dequeue_event` | Pop the next event from the buffer |
| `_count_time_passed` | Calculate elapsed minutes from a start time string |
| `handle_job` | Main dispatcher for non-continuous jobs each tick |
| `handle_continuous_job` | Dispatcher for continuous jobs (runs every minute) |
| `_process_next_event` | Pop one message from buffer and dispatch it |
| `_process_conversation_event` | Handle a conversation-type event |
| `_tick_activity_progress` | Advance activity progress by one time-unit, complete if duration elapsed |
| `_tick_waiting_state` | Handle timeout for idle/waiting agents |

---

### `_activity.py` – `AgentActivityMixin`

**Responsibility:** Activity lifecycle management.

| Method | Responsibility |
|---|---|
| `do_activity` | External call: start or continue an activity |
| `decide_activity` | LLM call → choose next activity from todo-list |

---

### `_conversation.py` – `AgentConversationMixin`

**Responsibility:** LLM-driven conversation responses and willingness scoring.

| Method | Responsibility |
|---|---|
| `speak_to_others` | Speak to another person nearby to start or continue a conversation |
| `leave_conversation` | Handle agent leaving a conversation (cleanup + notify manager) |
| `end_conversation` | Remove agent from a conversation and reset conversation state |
| `decide_on_visual_event` | Decide whether to approach an overheard conversation |

---

### `_memory.py` – `AgentMemoryMixin`

**Responsibility:** LLM-scored memory creation and MemorySystem pass-throughs.

| Method | Responsibility |
|---|---|
| `create_memory_from_event` | Build and store a scored memory from a narrative string |
| `score_event` | LLM-rate an event's importance (0–10) |
| `update_action_icon` | Update UI icon from activity description |
| `store_memory / store_log` | Raw passes to `MemorySystem` |
| `move_short_to_long` | Synchronized flush of STM → LTM |
| `clear_short_term` | Wipe STM deque |
| `reflect` | LLM reflection over recent memories |
| `retrieve_keysearch` | Keyword-based memory retrieval |
| `retrieve_scorebased` | Score-weighted retrieval |
| `retrieve / retrieve_recent` | Convenience wrappers |

---

### `_planning.py` – `AgentPlanningMixin`

**Responsibility:** LLM-generated todo-list management.

| Method | Responsibility |
|---|---|
| `restore_defaults` | Reset all transient fields to default values |
| `plan_todo_list` | LLM call → full daily agenda |
| `update_todo_list` | Append / modify specific todo items |
| `plan_daily` | Convenience alias for `plan_todo_list` |
| `plan_weekly` | Extended planning horizon |

---

### `_relationships.py` – `AgentRelationshipMixin`

**Responsibility:** Relationship storage and LLM-driven score updates.

| Method | Responsibility |
|---|---|
| `get_relationship_status` | Return relationship dict for a named agent |
| `get_relationship_description` | Flat summary string for prompts |
| `daily_reflection` (synchronized) | LLM introspection → insight memories |
| `interview` | Admin Q&A to any question about the agent |
| `update_relationships` | LLM call to update all known agent relations |
| `update_relationship_for` | LLM call for a single agent relationship |
| `_apply_relationship_update` | Write parsed score deltas back to `self.relationships` |

---

### `_llm_invoke.py` – `AgentLLMMixin`

**Responsibility:** Core LLM invoke loop and agent serialisation.

| Method | Responsibility |
|---|---|
| `get_profile` | Serialize agent state to a prompt-ready dict |
| `invoke` | Big loop: check distance → build context → LLM → parse actions |

Key `invoke` behaviours:
- Filters conversation history to the current session (30-min gap heuristic)
- Tracks `_last_processed_message_index` to avoid reprocessing
- Silently leaves 1-on-1 conversations when both sides fall silent
- Writes a `MemoryEvent` after each exchange

---

### `_persistence.py` – `AgentPersistenceMixin`

**Responsibility:** Cross-platform file-locked agent profile save.

| Method | Responsibility |
|---|---|
| `save_profile` | Write `self`'s fields to `database/agents/<name>.json` using `fcntl`/`msvcrt` locking |

---

### `_core.py` – `Agent`

**Responsibility:** Thin assembly class; provides only `__init__`.

MRO (left = highest priority):
```
Agent
  → AgentLLMMixin
  → AgentPersistenceMixin
  → AgentRelationshipMixin
  → AgentPlanningMixin
  → AgentMemoryMixin
  → AgentConversationMixin
  → AgentActivityMixin
  → AgentMovementMixin
  → AgentStateMixin
  → AgentTickingMixin
```

Class attribute `prompts: Dict[str, Any] = load_prompts()` is shared across all
instances (loaded once at import time).

`__init__` initialises (in order):
1. Personal info (`name`, `user_id`, `age`, …)
2. Three state layers
4. Spatial data (`current_venue`, `current_position`, `_path`, …)
5. `MemorySystem` instance
6. Transient flags (`event_buffer`, `_just_spoke`, …)
7. Feature flags (`cot_enabled`)
8. Concurrency primitives (`_lock`, `_busy`)
9. Calls `self.restore_defaults()`

---

## 2  `backend/src/management/` – AgentManager package

`AgentManager` is rebuilt as a thin **façade** that owns four specialist helpers
wired via back-reference:

```
self.conv_store   → ConversationStore
self.rel_updater  → RelationshipUpdater
self.notifier     → NotificationService
self.engine       → SimulationEngine
```

### File map

```
src/management/
├── __init__.py              ← public surface (re-exports AgentManager + helpers)
├── _conversation_store.py   ← ConversationStore  – CRUD + deduplication
├── _relationship_updater.py ← RelationshipUpdater  – post-conversation score updates
├── _notification_service.py ← NotificationService  – ring-buffer + fan-out
├── _simulation_engine.py    ← SimulationEngine  – tick loop + job scheduling
└── _manager.py              ← AgentManager  – composition façade
```

---

### `_conversation_store.py` – `ConversationStore`

**Responsibility:** All conversation CRUD under a single `RLock`; deduplication.

| Method | Responsibility |
|---|---|
| `_key(*names)` | Build canonical `FrozenSet[str]` conversation key |
| `create_conversation_session(participants)` | Allocate new conversation dict, update indexes |
| `kill_conversation(conv_id, reason)` | Mark ended, clean indexes, broadcast, trigger rel updates |
| `add_participant(conv_id, name)` | Add to `participants` + `active_participants`; broadcast |
| `request_leave_conversation(conv_id, name, reason)` | Remove from `active_participants`; end if < 2 remain |
| `get_conversation_id_by_participants(participants_name)` | Look up active conv_id by participant set |
| `list_conversations(participants)` | Snapshot + optional participant filter |
| `reset()` | Wipe all state (test helper) |

---

### `_relationship_updater.py` – `RelationshipUpdater`

**Responsibility:** Apply LLM-driven relationship score updates after interactions.

| Method | Responsibility |
|---|---|
| `update_after_joint_activity(agent, activity, venue, co_located)` | Update agent → each co-located partner; create activity memory |
| `get_agents_in_same_venue(agent_name, venue)` | Proximity lookup (area + facility match) |

---

### `_notification_service.py` – `NotificationService`

**Responsibility:** Ring-buffer notification store + fan-out to SSE/WebSocket listeners.

| Method | Responsibility |
|---|---|
| `record(payload, time_component, agents, failures)` | Append to deque; push to all listeners |
| `get_recent()` | Return snapshot of last 100 entries |
| `register_listener()` | Create `queue.Queue`; pre-fill with history; add to list |
| `unregister_listener(q)` | Remove from listener list |
| `shutdown()` | Send `None` sentinel to all listeners on `stop()` |
| `extract_time_component(ts)` (static) | Parse `'YYYY-MM-DD HH:MM'` → `'HH:MM'` |

---

### `_simulation_engine.py` – `SimulationEngine`

**Responsibility:** Background time-listener thread, per-tick job dispatch, daily
memory consolidation.

| Method | Responsibility |
|---|---|
| `start()` | Spawn `agent-manager-time` daemon thread (idempotent) |
| `stop()` | Set stop event, join thread, unregister sandbox queue, shut down notifier |
| `drain_time_notifications(timeout)` | Blocking drain (used in tests) |
| `_time_loop()` | Blocking queue consumer; calls `_dispatch_time_update` |
| `_dispatch_time_update(payload)` | Check pause; daily consolidation; group-turn timeouts; schedule agent jobs |
| `_schedule_agent_job(agent, method)` | Submit to thread pool with inflight-job dedup guard |
| `_threaded_wrapper(func, …)` | Run agent method; manage `_active_agent_threads`; discard job key |
| `_check_daily_consolidation(time)` | Compare date prefix; return `True` once per day-change |
| `_perform_daily_consolidation(agent)` | Flush STM → LTM, generate daily insights |
| `active_thread_count` / `inflight_jobs` | Diagnostic read-only properties |

---

### `_manager.py` – `AgentManager`

**Responsibility:** Public façade — instantiate helpers and delegate every call.

**Construction:**
```python
manager = AgentManager(agents, sandbox=sandbox)
# creates internally:
#   manager.conv_store   = ConversationStore(self)
#   manager.rel_updater  = RelationshipUpdater(self)
#   manager.notifier     = NotificationService(self)
#   manager.engine       = SimulationEngine(self)
```

**Backward-compat properties** (delegate to helpers):
`conversations`, `_conversations_by_id`,
`_agent_conversations`, `notification_gap`,
`_active_agent_threads`, `_inflight_jobs`

**Façade methods by domain:**

| Group | Methods |
|---|---|
| Agent lookup | `get_agent_by_name` |
| Conversation CRUD | `reset_conversations`, `record_message`, `end_conversation`, `add_participant_to_conversation`, `participant_left`, , `list_conversations` |
| Message delivery | `send_message` (1-on-1 and group with overheard fan-out) |
| Relationships | `get_agents_in_same_venue`, `update_relationships_after_joint_activity` |
| Direct dispatchers | `request_chat`, `invoke` |
| Engine lifecycle | `start`, `stop`, `drain_time_notifications`, `perform_daily_consolidation` |
| Notifications | `get_recent_notifications`, `register_notification_listener`, `unregister_notification_listener` |

---

## 3  Backward Compatibility

| Original file | New content | Effect |
|---|---|---|
| `src/Agent.py` | 28-line shim: `from .agent import Agent` | All existing `from .Agent import Agent` imports still resolve |
| `src/AgentManager.py` | 9-line shim: `from .management import AgentManager` | All existing imports still resolve |

Backup copies are at `src/Agent.py.bak` and `src/AgentManager.py.bak`.

---

## 4  Import Graph

```
src/
├── Agent.py              ← shim → agent/
├── AgentManager.py       ← shim → management/
│
├── agent/
│   ├── _constants.py     (leaf – imports LLM, SimulationLogger, Utils)
│   ├── _state.py         → _constants
│   ├── _activity.py      → _constants, _state
│   ├── _conversation.py  → _constants
│   ├── _memory.py        → _constants
│   ├── _planning.py      → _constants
│   ├── _relationships.py → _constants
│   ├── _llm_invoke.py    → _constants, ws
│   ├── _persistence.py   → (stdlib only)
│   └── _core.py          → all mixins above
│
└── management/
    ├── _conversation_store.py → ws, SimulationLogger, Utils
    ├── _relationship_updater.py → ws
    ├── _notification_service.py → (stdlib only)
    ├── _simulation_engine.py  → (stdlib only)
    └── _manager.py            → Agent (shim), ws, SimulationLogger,
                                  + all four helpers above
```

No circular imports exist: `management/` references `Agent` (for type hints) but
`agent/` never imports from `management/`.

---

## 5  Design Decisions

### Mixin vs Composition
`Agent` uses **mixin inheritance** because its behaviour is
inherently self-referential (every mixin accesses `self.*`).  Python's MRO gives a
natural linearisation without the overhead of passing `self` into helper objects.

`AgentManager` uses **composition** because its helpers operate on *other objects*
(agents, conversations, the sandbox) rather than on themselves.  Composition also
makes unit-testing each helper in isolation straightforward.

### Shared lock
`ConversationStore` and `SimulationEngine` both borrow `manager._lock` rather than
creating their own.  This preserves the original single-lock atomic guarantees
across all conversation operations.

### Deduplication in ConversationStore
The 85% `SequenceMatcher` threshold and 30-minute time window were preserved
exactly from the original to avoid any behaviour change; they live in
`ConversationStore._is_duplicate`.
