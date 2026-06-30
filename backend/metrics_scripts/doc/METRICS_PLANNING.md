# Simulation Metrics Planning

## Overview
This document outlines the planned metrics for analyzing agent behavior, relationship formation, information diffusion, and conversation patterns in the multi-agent simulation. Metrics are divided into two categories: **Overall Population Metrics** and **Agent-Specific Metrics**.

---

## A. Overall Population Metrics

### A.1 Information Diffusion ($)
**Objective**: Measure how quickly and widely important events spread through the agent population.

**Implementation**:
- Hard-coded important event (e.g., mayor election news published in paper)
- Track event awareness at simulation start and end
- Identify which agents know the event and their information sources

**Metrics to Collect**:
- **Initial Knowledge Count**: Number of agents aware at simulation start
- **Final Knowledge Count**: Number of agents aware at simulation end
- **Spread Rate**: (Final - Initial) / simulation duration
- **Information Chains**: Trace propagation paths from source to final agents
- **Bottleneck Analysis**: Identify key agents in information dissemination

**Output Format**:
```json
{
  "event": "mayor_election",
  "start_count": 1,
  "end_count": 15,
  "spread_rate": 0.7_agents_per_timestep,
  "propagation_chains": [...]
}
```

---

### A.2 Relationship Formation Density ($)
**Objective**: Measure global network density using graph density formula.

**Formula**:
$$\eta = \frac{2|E|}{|V|(|V|-1)}$$

Where:
- $|V|$ = total number of agents in simulation
- $|E|$ = number of relationship pairs (edges)
- $\eta$ ranges from 0 (no relationships) to 1 (complete graph)

**Metrics to Collect**:
- **Initial Density** ($\eta_{start}$): Network density at simulation start
- **Final Density** ($\eta_{end}$): Network density at simulation end
- **Density Change** ($\Delta\eta$): $\eta_{end} - \eta_{start}$
- **Relationship Growth Rate**: % increase in relationship pairs over time
- **Network Component Analysis**: 
  - Number of connected components
  - Size of largest connected component
  - Isolated nodes (agents with 0 relationships)

**Output Format**:
```json
{
  "network_density": {
    "start": 0.15,
    "end": 0.42,
    "change": 0.27,
    "total_agents": 20,
    "relationships_start": 57,
    "relationships_end": 159,
    "isolated_agents_start": 2,
    "isolated_agents_end": 0
  }
}
```

---

### A.3 Hallucination Detection (Interview-based) ($)
**Objective**: Detect false memories or incorrect relationship knowledge in agents.

**Interview Protocol**:
- Query agents about their known relationships and memories
- Cross-check against actual simulation records
- Verify memory timestamps and accuracy
- Check for invented relationships (agents claiming to know others they never interacted with)

**Hallucination Categories**:
1. **False Relationships**: Agent claims connection to agent never met
2. **False Memories**: Agent recalls events that didn't occur in simulation
3. **Incorrect Timestamps**: Memory timestamp mismatches
4. **Identity Confusion**: Confusing one agent identity with another

**Metrics to Collect**:
- **Total Hallucination Percentage**: (False items / Total claimed items) × 100
- **Hallucination by Type**:
  - False relationship hallucination rate
  - False memory hallucination rate
  - Timestamp error rate
- **Hallucination by Agent**: Per-agent hallucination percentage
- **Hallucination Trends**: Whether hallucination increases/decreases over time

**Output Format**:
```json
{
  "hallucination_analysis": {
    "total_hallucination_percentage": 8.5,
    "by_type": {
      "false_relationships": 12.3,
      "false_memories": 5.2,
      "incorrect_timestamps": 3.1
    },
    "by_agent": {
      "Ada": 5.0,
      "Bob": 12.5,
      "Calvin": 3.2
    },
    "interview_sample_size": 150
  }
}
```

---

### A.4 Relationship Scores vs Conversation Line Count
**Objective**: Analyze correlation between conversation intensity and relationship strength.

**Metrics to Collect**:
- **Conversation Count**: Total lines of dialogue between agent pairs
- **Average Relationship Score**: Mean score across all interactions
- **Correlation Coefficient**: Pearson/Spearman correlation between conversation count and relationship score
- **Conversation Efficiency**: Average score gain per conversation line
- **Score Distribution by Conversation Count**:
  - High conversation, high score
  - High conversation, low score (ineffective conversations)
  - Low conversation, high score (efficient bonding)

**Output Format**:
```json
{
  "relationship_conversation_analysis": {
    "correlation_coefficient": 0.78,
    "avg_lines_per_relationship": 45,
    "avg_relationship_score": 3.2,
    "conversation_efficiency": 0.071_score_per_line,
    "outlier_analysis": {
      "high_conversation_low_score": [...],
      "low_conversation_high_score": [...]
    }
  }
}
```

---

## B. Agent-Specific Metrics (Personality/Hobby Comparison)

### B.1 Time to Form First Relationship ($)
**Objective**: Measure how quickly agents establish their first relationship.

**Definition**: Timestamp of first successful relationship formation (score > 0)

**Metrics to Collect Per Agent**:
- **Time to First Relationship**: Simulation timestep or in-game time
- **First Interaction Type**: 
  - Conversation
  - Shared activity
  - Proximity

**Output Format**:
```json
{
  "time_to_first_relationship": {
    "agent_id": "Ada",
    "timestep": 15,
    "in_game_time": "09:15 AM",
    "target_agent": "Daniel",
    "interaction_type": "conversation"
  }
}
```

---

### B.2 Difficulty to Form Relationships ($)
**Objective**: Measure relationship formation difficulty based on quantity and quality of relationships.

**Metrics to Collect Per Agent**:
- **Total Relationship Count**: Number of agents they have formed relationships with
- **Relationship Score Distribution**:
  - Mean score
  - Median score
  - Std deviation
- **Relationship Types Formed**:
  - Classmate, friend, rival, team member, etc.
- **Failed Interactions**: Proximity without conversation
- **Rejection Rate**: % of interactions that resulted in negative score change

**Output Format**:
```json
{
  "relationship_difficulty": {
    "agent_id": "Ada",
    "total_relationships": 8,
    "mean_score": 2.8,
    "median_score": 2.5,
    "std_dev": 1.2,
    "types_formed": {
      "classmate": 3,
      "friend": 2,
      "acquaintance": 3
    },
    "failed_interactions": 4,
    "rejection_rate": 0.15
  }
}
```

---

### B.3 Distribution of Relationship Scores
**Objective**: Analyze the spread and characteristics of relationship strength distribution.

**Metrics to Collect Per Agent**:
- **Score Distribution Statistics**:
  - Min score
  - Max score
  - Mean
  - Median
  - Mode
  - Standard deviation
  - Skewness
- **Score Ranges**:
  - Count of relationships in [0-1], [1-2], [2-3], [3-4], [4-5]
  - Percentage in each range
- **Time Evolution**: Score distribution changes over simulation progression

**Output Format**:
```json
{
  "relationship_score_distribution": {
    "agent_id": "Ada",
    "statistics": {
      "min": 0.0,
      "max": 4.5,
      "mean": 2.1,
      "median": 2.0,
      "std_dev": 1.1,
      "skewness": 0.3
    },
    "score_ranges": {
      "[0-1]": 15,
      "[1-2]": 20,
      "[2-3]": 35,
      "[3-4]": 25,
      "[4-5]": 5
    }
  }
}
```

---

### B.4 Number of Conversation Lines
**Objective**: Measure conversation involvement and social engagement.

**Metrics to Collect Per Agent**:
- **Total Conversation Lines**: Total dialogue lines generated
- **Average Lines per Conversation**: Total lines / conversation count
- **Conversation Initiation Rate**: % of conversations initiated by agent
- **Lines by Conversation Partner**: Break down by interlocutor
- **Talk-to-Listen Ratio**: Lines initiated vs received
- **Unique Conversation Partners**: Number of different agents spoken with

**Output Format**:
```json
{
  "conversation_analysis": {
    "agent_id": "Ada",
    "total_lines": 156,
    "conversation_count": 12,
    "avg_lines_per_conversation": 13,
    "initiation_rate": 0.58,
    "talk_to_listen_ratio": 1.2,
    "unique_partners": 8,
    "lines_by_partner": {
      "Daniel": 45,
      "Bob": 23,
      "Calvin": 21
    }
  }
}
```

---

## Comparative Analysis Framework

### Key Concept: Pairwise Comparison Across Catalogs

**Measurement Approach**:
- For a metric component $x'$ (e.g., relationship score, conversation lines), measure it **for each agent pair interaction**
- Compare $x'$ values across all catalog pairs $(w_i, w_j)$ to understand how personality/hobby combinations affect the metric
- $x'_{i,j}$ = component value for agents from catalog $w_i$ interacting with agents from catalog $w_j$

**Why This Matters**:
- Captures interaction **between different personality types** (not just individual agent stats)
- Reveals synergistic or antagonistic effects (e.g., polite+polite vs polite+rude)
- Each catalog pair $(w_i, w_j)$ tests a specific hypothesis about personality/hobby effects

**⚠️ IMPORTANT - Symmetric Matrix Treatment**:
- **$(w_i, w_j)$ and $(w_j, w_i)$ represent the SAME catalog pair combination**
- When calculating metrics, treat them as symmetric interactions (not directional)
- Use **upper triangular matrix storage**: compute only pairs where $i \leq j$
- This reduces computation from $N^2$ to $\frac{N(N+1)}{2}$ pairs
- Example: For 3 catalogs, compute 6 pairs instead of 9:
  - $(w_0, w_0), (w_0, w_1), (w_0, w_2), (w_1, w_1), (w_1, w_2), (w_2, w_2)$

### Population Structure

**Agent Configuration**: 
- Catalog W = {$w_1, w_2, ..., w_n, w_0$}
- Total agents: $2(N+1)$ where $N$ = number of personality types
- **Each catalog $w_i$ has exactly 2 agents**
- $w_0$ = control setup (no personality label)

**Example**: With 2 personality types (N=2) + control:
- $w_1$ (Extrovert): agents ext_1, ext_2
- $w_2$ (Introvert): agents int_1, int_2
- $w_0$ (Control): agents ctrl_1, ctrl_2
- **Total: 6 agents**

### Comparison Methodology

**For each metric component $x'$ (e.g., relationship score, conversation lines):**
- Compute $x'$ for **all agent pair comparisons** across catalogs $(w_i, w_j)$ where $i \in \{1...n,0\}$ and $j \in \{1...n,0\}$ (including $i = j$)
- Within each $(w_i, w_j)$ pair: agents from catalog $w_i$ interact with agents from catalog $w_j$

**Example Analysis Grid** (for 2 personality types + control):

| Pair | Catalog 1 | Catalog 2 | Agents Involved | Purpose |
|------|-----------|-----------|-----------------|---------|
| (w₁,w₁) | Extrovert | Extrovert | {ext_1, ext_2} | Same personality interaction |
| (w₁,w₂) | Extrovert | Introvert | {ext_1 or ext_2} ↔ {int_1 or int_2} | Cross-personality interaction |
| (w₁,w₀) | Extrovert | Control | {ext_1 or ext_2} ↔ {ctrl_1 or ctrl_2} | Effect of personality vs baseline |
| (w₂,w₂) | Introvert | Introvert | {int_1, int_2} | Same personality interaction |
| (w₂,w₀) | Introvert | Control | {int_1 or int_2} ↔ {ctrl_1 or ctrl_2} | Effect of personality vs baseline |
| (w₀,w₀) | Control | Control | {ctrl_1, ctrl_2} | Baseline interaction |

### Comparison Dimensions

#### B.5.1 Personality Comparisons

**Personality Catalogs to Compare** (suggest 2-3 high-contrast pairs):

1. **Extrovert ($w_1$) vs Introvert ($w_2$) vs Control ($w_0$)**
   - **Metrics to measure x' across all pairs**:
     - Time to form first relationship (between agent pairs)
     - Relationship score at simulation end
     - Total conversation lines exchanged
     - Relationship initiation rate
   
   - **Expected Findings**:
     - $x'(w_1, w_1)$ > $x'(w_1, w_2)$ > $x'(w_2, w_2)$ for conversation lines
     - $x'(w_1, w_0)$ shows if extroversion helps with control agents
     - $x'(w_2, w_2)$ = high relationship scores but low conversation lines (deeper bonds, less talk)

2. **Polite ($w_1$) vs Rude ($w_2$) vs Control ($w_0$)**
   - **Metrics to measure x' across all pairs**:
     - Relationship score change over simulation
     - Frequency of successful (positive score) interactions
     - Rejection rate (failed interactions)
     - Relationship type distribution
   
   - **Expected Findings**:
     - $x'(w_1, w_1)$ = highest final scores (polite-to-polite)
     - $x'(w_2, w_2)$ = lowest final scores (rude-to-rude)
     - $x'(w_1, w_2)$ = intermediate (polite can soften rudeness)

3. **Additional Pairs** (if implementing):
   - Generous ($w_i$) vs Selfish ($w_j$)
   - Patient ($w_i$) vs Impatient ($w_j$)
   - Honest ($w_i$) vs Deceptive ($w_j$)

---

#### B.5.2 Hobby/Habit Comparisons

**Catalog Structure for Hobbies**:
- $w_1$: Agents with hobby A (e.g., basketball) - 2 agents
- $w_2$: Agents with hobby B (e.g., reading) - 2 agents
- $w_0$: Control agents (no specific hobby) - 2 agents

**Metrics to measure x' across all pairs**:
- Relationship score between pairs
- Time to form first relationship
- Conversation line count
- Relationship type distribution

**Pair Comparisons**:

| Pair | Group | Component x' Meaning |
|------|-------|---------------------|
| $(w_1, w_1)$ | Basketball ↔ Basketball | Same hobby bonus |
| $(w_1, w_2)$ | Basketball ↔ Reading | Different hobby penalty |
| $(w_1, w_0)$ | Basketball ↔ Control | Hobby vs no hobby |
| $(w_2, w_2)$ | Reading ↔ Reading | Same hobby bonus |
| $(w_2, w_0)$ | Reading ↔ Control | Hobby vs no hobby |
| $(w_0, w_0)$ | Control ↔ Control | Baseline |

**Expected Findings**:
- $x'(w_1, w_1) > x'(w_0, w_0)$ for relationship score (shared interests help)
- $x'(w_1, w_1) > x'(w_1, w_2)$ (same hobby easier than different)
- Quantify the hobby bonus/penalty effect on relationship formation

---

### B.6 Multi-Simulation Requirement ($)

**Rationale**: With small agent populations, single runs risk bias. Multiple runs provide statistical robustness for comparing $x'$ values across catalog pairs $(w_i, w_j)$.

**Simulation Design**:

1. **Multiple Runs per Catalog Configuration**:
   - Run **5-10 simulations** per personality/hobby setup
   - Each run uses the **same agent personalities/hobbies** (fixed)
   - Randomize: map seed, agent positions, conversation topics, behavioral stochasticity

2. **Aggregation Across Runs**:
   - For each catalog pair $(w_i, w_j)$, collect $x'$ values across all runs
   - Calculate aggregate statistics:
     - Mean $\bar{x'_{i,j}}$
     - Std deviation $\sigma_{i,j}$
     - Confidence intervals (95% CI)
     - Statistical significance (t-test between pairs)

3. **Result Interpretation**:
   - Compare $\bar{x'_{i,j}}$ values to identify personality/hobby effects
   - Stability check: low $\sigma_{i,j}$ = robust finding, high = high variability
   - Identify which pairs $(w_i, w_j)$ show significant differences

**Output Format**:
```json
{
  "comparison_results": {
    "personality_config": "extrovert_vs_introvert",
    "runs": 7,
    "catalog_pairs": {
      "(w_1, w_1)": {
        "label": "Extrovert-Extrovert",
        "metrics": {
          "relationship_score": {
            "mean": 3.4,
            "std_dev": 0.8,
            "ci_95": [2.8, 4.0],
            "sample_size": 7
          },
          "conversation_lines": {
            "mean": 68.2,
            "std_dev": 12.5,
            "ci_95": [59.3, 77.1]
          }
        }
      },
      "(w_1, w_2)": {
        "label": "Extrovert-Introvert",
        "metrics": {
          "relationship_score": {
            "mean": 2.1,
            "std_dev": 0.9,
            "ci_95": [1.4, 2.8]
          },
          "conversation_lines": {
            "mean": 34.5,
            "std_dev": 8.2,
            "ci_95": [28.1, 40.9]
          }
        }
      },
      "(w_2, w_2)": {
        "label": "Introvert-Introvert",
        "metrics": {
          "relationship_score": {
            "mean": 2.8,
            "std_dev": 0.7,
            "ci_95": [2.3, 3.3]
          },
          "conversation_lines": {
            "mean": 29.3,
            "std_dev": 6.1,
            "ci_95": [24.0, 34.6]
          }
        }
      }
    },
    "statistical_tests": {
      "(w_1,w_1) vs (w_1,w_2)": {
        "t_statistic": 2.85,
        "p_value": 0.019,
        "significant": true
      }
    }
  }
}
```

---

## C. Missing Metric: 3.4 - Temporal Behavior & Event Logging ($)

### C.1 Interval Snapshots
**Objective**: Capture agent behavior progression throughout simulation time.

**Implementation Requirements**:
- Logging interval: Every 30 in-game minutes (configurable)
- Snapshot contains: Position, venue, activity, conversation, movement, relationships
- Event marker: Flag significant events (new relationship, left conversation, etc.)

**Snapshot Format** (based on actual simulation logs):
```json
{
  "timestamp": "05-01 09:30",
  "kind": "snapshot",
  "agent": "Ada",
  "state": {
    "position": [10, 9],
    "venue": {"area": "Basketball Court", "facility": "Basketball Hoop"},
    "movement": {
      "active": true,
      "target_venue": {"area": "Basketball Court", "facility": "Basketball Hoop"},
      "objective": "Meet Daniel",
      "paused": false
    },
    "activity": {
      "active": false,
      "activity_name": "idle",
      "duration": 0,
      "start_time": 0,
      "paused": false,
      "waiting": false,
      "involved_agents": [],
      "elapsed_minutes": 0,
      "remaining_minutes": 0,
      "progress_percent": 0
    },
    "conversation": {
      "active": true,
      "conversation_id": 1,
      "turn": 6,
      "paused": false
    }
  },
  "relationships": {
    "known_count": 2,
    "by_type": {"rival": 1, "classmate": 1},
    "scored_count": 2,
    "avg_score": 1.5,
    "strongest": {"agent": "Daniel", "score": 3.0, "type": "classmate"},
    "weakest": {"agent": "Bob", "score": 0.0, "type": "rival"}
  }
}
```

### C.2 Event Timeline
**Objective**: Comprehensive event log for behavior analysis.

**Event Types to Track**:
- Conversation events (joined, left, sent message)
- Movement events (arrived, started moving)
- Activity events (started, completed, was interrupted)
- Relationship events (formed, score change)
- Memory events (created, accessed)
- Hallucination events (detected)

**Output Format**:
```json
{
  "agent_timeline": {
    "agent": "Ada",
    "event_sequence": [
      {
        "timestamp": "2026-05-01 08:58:47",
        "type": "movement_started",
        "details": {
          "from": ["School", "Desk"],
          "to": ["Basketball Court", "Basketball Hoop"],
          "objective": "Meet Daniel"
        }
      },
      {
        "timestamp": "2026-05-01 09:09:17",
        "type": "conversation_joined",
        "details": {
          "conversation_id": 1,
          "participants": ["Ada", "Daniel"]
        }
      }
    ]
  }
}
```

---

## Implementation Roadmap

### Phase 1: Data Collection Enhancement ($)
- [ ] Add timestamped snapshots to agent logs (every 5 min)
- [ ] Add event markers for significant state changes
- [ ] Create information diffusion tracking for hardcoded events
- [ ] Collect relationship score history for each pair

### Phase 2: Metrics Computation
- [ ] Implement network density calculation ($\eta$)
- [ ] Build hallucination detection interview system
- [ ] Calculate all B.1-B.4 metrics per agent
- [ ] Generate conversation line statistics

### Phase 3: Comparative Analysis ($)
- [ ] Create personality configurations (introvert/extrovert, polite/rude)
- [ ] Implement multi-simulation framework (5-10 runs per config)
- [ ] Build aggregation/statistical analysis module
- [ ] Generate comparative reports

### Phase 4: Temporal Analysis ($)
- [ ] Implement interval snapshot logging
- [ ] Build event timeline aggregation
- [ ] Create behavior evolution visualizations

### Phase 5: Report Generation
- [ ] Aggregate all metrics into analysis report
- [ ] Generate visualizations (charts, graphs, networks)
- [ ] Create comparison tables (personality vs metrics)
- [ ] Document findings and insights

---

## Code Changes Required ($)

### Agent Logging
- Modify `SimulationLogger.py` to capture interval snapshots
- Add event markers to agent state logs
- Implement event timeline collection

### Information Diffusion
- Create hardcoded "important event" generation system
- Add event awareness tracking to agent memory

### Network Analysis
- Create graph density computation module
- Build relationship network visualization

### Hallucination Detection
- Implement interview protocol (LLM-based questioning)
- Build memory verification logic
- Compare agent claims vs simulation facts

### Multi-Simulation Framework
- Create configuration management for personality presets
- Build batch simulation runner
- Implement result aggregation

---

## Metrics Output Structure (Final Report)

```
simulation_metrics_report/
├── overall_metrics.json
│   ├── information_diffusion
│   ├── network_density
│   ├── hallucination_analysis
│   └── conversation_relationship_correlation
├── agent_metrics.json
│   ├── [agent_name]
│   │   ├── relationship_stats
│   │   ├── conversation_stats
│   │   ├── timeline_events
│   │   └── interval_snapshots
├── comparative_analysis.json
│   ├── personality_comparisons
│   └── hobby_comparisons
└── visualizations/
    ├── network_graph.png
    ├── score_distribution.png
    ├── timeline_chart.png
    └── comparison_charts.png
```

---

## Mapping to Thesis Objectives

- **Section 2.1**: Information Diffusion metrics (A.1)
- **Section 2.3**: Relationship Formation (A.2), Hallucination (A.3)
- **Section 3.1**: Personality comparison framework (B.5.1)
- **Section 3.2**: Hobby/habit comparison (B.5.2)
- **Section 3.3**: Agent-specific metrics (B.1-B.4)
- **Section 3.4**: Temporal behavior & event logging (C.1, C.2)

---

## Notes

- Personality labels should be configured in agent initialization
- Multi-simulation runs should use the same agent personality configs but randomized environments
- Statistical significance: Consider effect sizes, not just p-values
- Hallucination detection may require LLM-based interview system
- Visualization recommendations: Network graphs, time series, score distributions, comparison charts
