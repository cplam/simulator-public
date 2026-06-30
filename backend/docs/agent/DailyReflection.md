# Daily Reflection System

## Overview

Daily Reflection is an agent memory consolidation process that generates high-level insights from an agent's daily experiences. It's designed to create meaningful long-term memories from accumulated short-term events, simulating how humans reflect on their day and extract wisdom from experiences.

## Trigger Conditions

Daily Reflection is automatically triggered once per simulated day by the `AgentManager` time listener:

- **When**: At the start of a new calendar day (detected by comparing `current_day` between time ticks)
- **Where**: `SimulationEngine._check_daily_consolidation()` → `SimulationEngine._perform_daily_consolidation()` (in `backend/src/management/_simulation_engine.py`)
- **Implementation**: `AgentRelationshipMixin.daily_reflection()` in `backend/src/agent/_relationships.py`
- **Frequency**: Once per simulated day for each agent

## Process Flow

### 1. **Memory Preparation**

The reflection process works with two types of memories:

| Memory Type | Source | Size |
|---|---|---|
| **Short-term (STM)** | Recent events from current day | All available |
| **Long-term (LTM)** | Historical memories from previous days | Random sample of K items |

### 2. **Insight Generation Loop**

For each of M insights to generate (method signature default M=5, but SimulationEngine calls with M=3):

```
For i = 1 to M:
    ├─ Select K random LTM events (default K=3)
    │
    ├─ Gather agent profile data
    │
    ├─ Format both STM and sampled LTM as JSON
    │
    ├─ Call LLM with:
    │  ├─ System prompt: Agent personality/context
    │  └─ User prompt: Template requesting reflection + memory summary
    │
    ├─ Parse LLM response (expected JSON):
    │  ├─ insight: The reflection text
    │  ├─ importance: Numeric importance score (default 5.0)
    │  └─ happiness: Emotional valence (default 0.0)
    │
    └─ Store insight directly to LTM memory
```

### 3. **Output & Storage**

Generated insights are:
- Stored as memory pieces in the agent's `long_term_memory`
- Tagged with type `"reflection"` for tracking
- Timestamped with the current sandbox datetime
- Added via `MemorySystem.add_long_term_memory()`

**Insight Memory Structure:**
```json
{
  "timestamp": "2026-01-02 08:00:00",
  "details": "Reflected on how different communities have unique traditions...",
  "involved_agents": [],
  "importance": 6.5,
  "happiness": 2.0,
  "type": "reflection"
}
```

## Integration with Memory Consolidation

Daily Reflection works alongside **Short-to-Long Memory Consolidation**:

| Process | Trigger | Action | Purpose |
|---|---|---|---|
| **Consolidation** | Daily | Moves top STM by importance/happiness/relevance → LTM | Preserve important experiences |
| **Reflection** | Daily | Generates insights from STM + random LTM → LTM | Create abstract wisdom |

### Sequence
```
Daily consolidation trigger:
  1. agent.move_short_to_long() — consolidate critical experiences
  2. agent.daily_reflection(M=3, K=3) — generate insights from consolidated + sampled memories
```

## Parameters

### Default Configuration

```python
# In SimulationEngine._perform_daily_consolidation()
insights = agent.daily_reflection(M=3, K=3)
```

| Parameter | Default | Meaning |
|---|---|---|
| **M** | 3 | Number of insights to generate per day |
| **K** | 3 | Number of random LTM memories to consider per insight |

### Customization

To change insight generation rates, modify the call in `backend/src/management/_simulation_engine.py`:

```python
# Generate 5 insights, sampling from 4 LTM memories each
insights = agent.daily_reflection(M=5, K=4)
```

## Prompt Template

The reflection prompt (from `prompts.json`) requests:

1. **Analysis Phase**: "Given these memories, what patterns or lessons do you notice?"
2. **Reflection Output**: JSON with `insight`, `importance`, and `happiness`

**Expected Format:**
```json
{
  "insight": "Today taught me the value of community collaboration...",
  "importance": 7,
  "happiness": 3
}
```

## Error Handling

### Common Issues

| Error | Cause | Handling |
|---|---|---|
| **Prompt not found** | `daily_reflection` missing in `prompts.json` | Warning logged, reflection skipped |
| **JSON parse failure** | LLM response not valid JSON | Default values used (importance=5.0, happiness=0.0) |
| **No memory system** | `agent.memory_system` is None | Warning logged, insight not persisted |

### Logging

Success and failures are tracked:
```python
self.store_log(f"Generated Insight: {insight_text}")
```

## Behavioral Impact

### Agent Learning

Reflections enable agents to:
- Synthesize experience into abstract knowledge
- Form connections between disparate past events
- Develop philosophical views about their world

### Memory System

Reflections increase LTM diversity by:
- Adding abstract memories alongside concrete event records
- Creating non-temporal insight chains
- Building narrative-like memory structures

### Retrieved Memories

When agents retrieve memories via `retrieve_scorebased()`:
- Reflection insights are scored like other LTM events
- High importance reflections appear in relevant queries
- Agents naturally reference their own insights in decisions

## Testing

Test suite: `backend/tests/memory_test/test_daily_reflection.py`

Tests validate:
- Insight generation count matches M parameter
- All insights stored in LTM
- JSON parsing of LLM responses
- Prompt substitution with agent attributes

**Run tests:**
```bash
pytest backend/tests/memory_test/test_daily_reflection.py -v
```

## Related Components

- **MemorySystem**: Handles memory storage/retrieval
- **Agent.move_short_to_long()**: Complementary consolidation process
- **Agent.get_profile()**: Provides agent context for prompts
- **LLM/MODEL**: Generates reflection insights via system prompting

## Example Output

```
[AgentManager] New day detected (2026-01-02). Running daily memory consolidation...
  [Alice] Consolidated 4 memories to LTM
  [Alice] Generated 3 insights
  [Bob] Consolidated 2 memories to LTM
  [Bob] Generated 3 insights
```

Corresponding LTM additions:
```
Alice's Insights (timestamped 2026-01-02):
- "Murals can bring communities together in unexpected ways..."
- "Creativity is a shared language that transcends differences..."
- "Small art projects can inspire larger community movements..."
```
