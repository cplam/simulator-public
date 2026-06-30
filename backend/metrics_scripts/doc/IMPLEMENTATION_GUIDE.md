# Metrics Implementation Guide - A.4, B.1, B.2, B.3, B.4

## ⚠️ COMPREHENSIVE PLAN IN SEPARATE FILE

**See `METRICS_SCRIPTS_DETAILED_PLAN.md` for:**
- Complete script architecture
- All test configurations (personality + hobby)
- Agent JSON templates with examples
- Output directory structure
- Execution flow and validation

---

## Quick Reference - What to Implement

### Core Components

#### 1. Base Metrics Collector
**File**: `backend/metrics_scripts/base_metrics_collector.py`

**Key Methods**:
- `calculate_time_to_first_relationship(agent)` → int (minutes)
- `calculate_relationship_difficulty(agent)` → dict
- `calculate_score_distribution(agent)` → dict
- `calculate_conversation_lines(agent)` → dict
- `compute_catalog_pair_metrics(agents_by_catalog)` → dict (symmetric matrix)

#### 2. Simulation Runner Scripts

**Personality Tests** (3 separate scripts):
- `run_personality_test.py --dimension "social_openness"` (6 agents)
- `run_personality_test.py --dimension "agreeableness"` (6 agents)
- `run_personality_test.py --dimension "openness_to_change"` (6 agents)

**Hobby Test** (1 script):
- `run_hobby_test.py` (8 agents)

#### 3. Agent JSON Templates
Create in `backend/database/agents/`:
- `Test1_Extrovert_Ella.json`, `Test1_Extrovert_Ethan.json`
- `Test1_Introvert_Iris.json`, `Test1_Introvert_Isaac.json`
- `Test1_Control_Alex.json`, `Test1_Control_Casey.json`
- (Similar for Test 2, Test 3, and Hobby test)

---

## Critical Implementation Details

### A. Time to First Relationship (B.1)

**Definition**: In-game simulation minutes from start until relationship score > 0 for FIRST time

**Calculation**:
```python
def calculate_time_to_first_relationship(agent, simulation_events):
    start_time = simulation_events[0]["timestamp"]  # "2026-05-01 08:50:00"
    
    for event in simulation_events:
        if event["event_type"] == "relationship_created":
            event_time = event["timestamp"]
            minutes_elapsed = (event_time - start_time).total_seconds() / 60
            return int(minutes_elapsed)
    
    return None  # Never formed
```

**Expected Result Format**:
```json
{
  "agent": "Ella",
  "catalog": "w_2_extrovert",
  "time_to_first_relationship_minutes": 27,
  "first_relationship_with": "Daniel"
}
```

### B. Catalog Pair Metrics (x'(w_i, w_j))

**Symmetric Matrix Treatment**:
```
n_catalogs = 3  (control + 2 types)
pairs = (3 * 4) / 2 = 6

Compute only:
(0,0), (0,1), (0,2), (1,1), (1,2), (2,2)
```

**Storage**:
```json
{
  "catalog_pairs": {
    "(0,1)": {
      "catalogs": ["control", "introvert"],
      "agent_pairs": [
        {"agent1": "Alex", "agent2": "Iris", "metrics": {...}},
        {"agent1": "Alex", "agent2": "Isaac", "metrics": {...}},
        {"agent1": "Casey", "agent2": "Iris", "metrics": {...}},
        {"agent1": "Casey", "agent2": "Isaac", "metrics": {...}}
      ],
      "aggregated": {
        "mean_relationship_score": 1.8,
        "mean_conversation_lines": 23.5
      }
    }
  }
}
```

### C. Agent Constraints

**SAME across all tests**:
- Age: 14
- Goals: "make friends"
- Habits: "study 2h/week", "attend school"

**VARY by test**:
- Personality traits (personality tests)
- Hobbies (hobby test)

---

## Output File Requirements

### Per-Test Output Directory
```
backend/database/simulation_log/[test_name]/
├── simulation_log/
│   ├── agent_[NAME].jsonl           # Full event logs
│   └── simulation_metadata.json      # Timing, seed, config
├── agent_metrics_summary.json        # B.1-B.4 per agent
├── catalog_pair_metrics.json         # (w_i, w_j) aggregated
├── a4_correlation_analysis.json      # For A.4 test only
└── test_config.json                  # Agents used, settings
```

### File Locations
- Agent configs: `backend/database/agents/`
- Simulation outputs: `backend/database/simulation_log/`
- Metrics results: `[same folder as simulation_log]/`

---

## Testing Validation

### Checklist Before Running

- [ ] 2(N+1) agents created (6 for personality, 8 for hobby)
- [ ] Each agent has unique name, same age/gender distribution
- [ ] Personality traits or hobbies vary by catalog
- [ ] Catalog pair matrix is symmetric (i ≤ j)
- [ ] Simulation duration set to 1440 in-game minutes (1 in-game day)
- [ ] Random seed documented

### Checklist After Running

- [ ] Output JSON valid (no parse errors)
- [ ] Time to first relationship in minutes (not timesteps)
- [ ] Relationship scores between -5 to 5
- [ ] Conversation line counts > 0 for talkative agents
- [ ] All 6 or 8 agents have metrics
- [ ] Symmetric pairs have same metrics: x'(0,1) ≈ would equal x'(1,0)
- [ ] No NaN values in averages
- [ ] Test config JSON matches actual agents used

---

## Example Test Execution

```bash
# Single personality test
python backend/metrics_scripts/run_personality_test.py \
  --dimension "social_openness" \
  --duration 1440 \
  --seed 42

# All tests
python backend/metrics_scripts/run_all_metrics_tests.py

# Validate results
python backend/metrics_scripts/validate_metrics_output.py \
  --test_dir backend/database/simulation_log/personality_social_openness/
```

---

## Academic Rigor: Missing Items

### Currently Addressed
✓ Personality variation (3 dimensions × 2 types)
✓ Hobby classification (4 types)
✓ Control group (no personality/hobby)
✓ Symmetric pair treatment
✓ Time-to-first-relationship measurement
✓ Agent conservation (age, name, gender)

### Recommended Additions for Stronger Work

1. **Multiple runs per condition** (5-10 runs each)
   - Different random seeds but identical personality/hobby assignments
   - Report confidence intervals and statistical significance
   
2. **Effect size reporting**
   - Include Cohen's d (not just p-values)
   - Calculate relative effect on control group
   
3. **Interaction analysis**
   - If possible: Does personality + hobby combination matter?
   - Two-way ANOVA if extending tests

4. **Confounding checks**
   - Verify control group shows neutral/moderate values
   - Check unrelated metrics show no differences

5. **Temporal stability**
   - Do effects remain consistent throughout simulation?
   - Early-game vs late-game analysis

6. **Reproducibility documentation**
   - Version control agent config files
   - Record LLM temperature/parameters
   - Document map configuration used

7. **Outlier analysis**
   - Which agents deviate from personality profile?
   - Are there sub-types?

8. **Mechanism analysis**
   - Why do extroverts form relationships faster?
   - Deep analysis of conversation patterns

---

## Next Implementation Steps

1. **Week 1**: Create BaseMetricsCollector class
2. **Week 2**: Implement PersonalityTestRunner and HobbyTestRunner
3. **Week 3**: Generate all agent JSON files (22 total agents across tests)
4. **Week 4**: Run validation tests (120 min duration)
5. **Week 5**: Full battery run (1440 min duration, multiple seeds)
6. **Week 6**: Statistical analysis and report generation

---

## File Dependencies

```
base_metrics_collector.py
├── run_personality_test.py
├── run_hobby_test.py
└── run_a4_correlation_test.py

Agent JSON files (stored in backend/database/agents/)
├── personality_test_agents.json
├── hobby_test_agents.json
└── a4_baseline_agents.json

Simulation engine
└── Generates .jsonl logs → Parsed by BaseMetricsCollector
    └── Outputs metrics JSON
```

---

**For full details and exact agent configurations, see: `METRICS_SCRIPTS_DETAILED_PLAN.md`**
