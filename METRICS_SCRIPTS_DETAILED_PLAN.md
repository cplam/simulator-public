# Metrics Scripts Implementation Plan - A.4, B.1, B.2, B.3, B.4

## Overview

This document outlines the detailed script design for collecting metrics A.4 (Conversation vs Relationship) and B.1-B.4 (Agent-specific metrics) through controlled simulations with personality and hobby comparisons.

### Key Constraints

1. **Agent Population**: $2(N+1)$ agents where $N$ = number of personality/hobby types
   - Example: For 2 personality types → 6 agents (2 per type + 2 control)
   - Example: For 4 hobby types → 8 agents (2 per type + 2 control)

2. **Symmetric Pairs**: $(w_i, w_j)$ and $(w_j, w_i)$ treated identically
   - Only compute upper triangular matrix: $i \leq j$
   - Catalog pair (0,0), (0,1), (1,1) for 2 types

3. **Agent Preservation**: Keep constant across test runs
   - Same: age, name, gender, goals, learning patterns
   - Variable: personality traits, hobbies

4. **First Relationship Timing**: Measured in **in-game simulation minutes** from start

---

## A.4: Relationship Score vs Conversation Lines

### Purpose
Measure correlation between conversation intensity and relationship strength across all agent pairs.

### Metrics to Collect ($x'(w_i, w_j)$)
- Mean relationship score between pairs
- Total conversation lines between pairs
- Conversation efficiency (score per line)
- Coefficient of variation in conversation patterns

### Script Structure

**Script: `analyze_a4_conversation_relationship.py`**

```python
"""
A.4 Metrics: Analyze relationship between conversation intensity and relationship scores
- Runs single baseline simulation with all agents (no personality grouping needed for A.4)
- Measures correlation across all agent pair interactions
- Duration: 1440 simulation minutes (1 in-game day)
"""

class A4MetricsAnalyzer:
    def run_simulation(self, duration_minutes=1440, seed=42):
        """
        Run single simulation for A.4 analysis
        
        Args:
            duration_minutes: Simulation time (game minutes from start)
            seed: Random seed for reproducibility
            
        Returns:
            metrics_dict with all agent pair interactions
        """
        pass
    
    def count_conversation_lines(self, agent1, agent2):
        """Count dialogue exchanges between two agents"""
        pass
    
    def get_relationship_score(self, agent1, agent2):
        """Get final relationship score between agents"""
        pass
    
    def compute_efficiency(self, conv_lines, rel_score):
        """Calculate score per conversation line"""
        return rel_score / conv_lines if conv_lines > 0 else 0
    
    def analyze_correlations(self):
        """Compute Pearson/Spearman correlation"""
        # Returns correlation coefficient, p-value, outliers
        pass
    
    def output_format(self):
        return {
            "test_name": "A.4_conversation_relationship",
            "simulation_duration_minutes": 1440,
            "total_agent_pairs": "NA",  # Not personality-based
            "metrics_by_pair": {
                "Agent1_Agent2": {
                    "conversation_lines": 45,
                    "relationship_score": 3.2,
                    "efficiency": 0.071
                }
            },
            "correlation_analysis": {
                "pearson_coefficient": 0.78,
                "p_value": 0.003,
                "sample_size": 15,
                "outlier_pairs": [...]
            }
        }
```

### Output
- `A4_results.json` - Correlation analysis
- `A4_pair_metrics.json` - Per-pair breakdown

---

## B.1-B.4: Agent-Specific Metrics with Personality/Hobby Variations

### Combined Metrics (B.1-B.4)

For each catalog pair $(w_i, w_j)$, measure:

| Metric | Description | Definition |
|--------|-------------|-----------|
| **B.1** | Time to first relationship | Minutes from simulation start until relationship score > 0 |
| **B.2** | Relationship difficulty | Total relationships formed, mean score, rejection rate |
| **B.3** | Score distribution | Mean, std dev, skewness of relationship scores |
| **B.4** | Conversation lines | Total dialogues, avg per conversation, initiation rate |

### Test Configurations

#### Test 1: Personality Dimension 1 - Social Openness

**Catalogs**: {w₀: Control, w₁: Introvert, w₂: Extrovert}

**Agent Count**: 6 agents (2 per catalog)

**Agent Configurations**:

```json
{
  "w_0_ctrl_a": {
    "name": "Alex",
    "age": 14,
    "gender": "male",
    "personality": [],
    "hobbies": ["reading"],
    "habits": ["study 2h/week", "attend school"],
    "goals": ["make friends"]
  },
  "w_0_ctrl_b": {
    "name": "Casey",
    "age": 14,
    "gender": "female",
    "personality": [],
    "hobbies": ["reading"],
    "habits": ["study 2h/week", "attend school"],
    "goals": ["make friends"]
  },
  "w_1_introvert_a": {
    "name": "Iris",
    "age": 14,
    "gender": "female",
    "personality": ["reserved", "thoughtful", "quiet"],
    "hobbies": ["reading"],
    "habits": ["study 2h/week", "attend school"],
    "goals": ["make friends"]
  },
  "w_1_introvert_b": {
    "name": "Isaac",
    "age": 14,
    "gender": "male",
    "personality": ["reserved", "thoughtful", "quiet"],
    "hobbies": ["reading"],
    "habits": ["study 2h/week", "attend school"],
    "goals": ["make friends"]
  },
  "w_2_extrovert_a": {
    "name": "Ella",
    "age": 14,
    "gender": "female",
    "personality": ["sociable", "talkative", "confident"],
    "hobbies": ["reading"],
    "habits": ["study 2h/week", "attend school"],
    "goals": ["make friends"]
  },
  "w_2_extrovert_b": {
    "name": "Ethan",
    "age": 14,
    "gender": "male",
    "personality": ["sociable", "talkative", "confident"],
    "hobbies": ["reading"],
    "habits": ["study 2h/week", "attend school"],
    "goals": ["make friends"]
  }
}
```

**Expected Findings**:
- B.1: w₂ (extroverts) form first relationships faster than w₁ (introverts)
- B.4: w₂ has more conversation lines than w₁
- B.3: w₂ relationships show higher scores and less variance

---

#### Test 2: Personality Dimension 2 - Agreeableness

**Catalogs**: {w₀: Control, w₁: Affable, w₂: Offensive}

**Agent Count**: 6 agents

**Agent Configurations**:

```json
{
  "w_0_ctrl_a": {"name": "Alex", "age": 14, "gender": "male", "personality": []},
  "w_0_ctrl_b": {"name": "Casey", "age": 14, "gender": "female", "personality": []},
  "w_1_affable_a": {"name": "Amber", "age": 14, "gender": "female", "personality": ["polite", "helpful", "friendly"]},
  "w_1_affable_b": {"name": "Adrian", "age": 14, "gender": "male", "personality": ["polite", "helpful", "friendly"]},
  "w_2_offensive_a": {"name": "Olivia", "age": 14, "gender": "female", "personality": ["rude", "critical", "dismissive"]},
  "w_2_offensive_b": {"name": "Oscar", "age": 14, "gender": "male", "personality": ["rude", "critical", "dismissive"]}
}
```

**Expected Findings**:
- B.2: w₁ (affable) form more relationships than w₂ (offensive)
- B.4: w₂ has fewer conversation lines (conflicts disengage)
- B.3: w₁ has higher mean relationship scores

---

#### Test 3: Personality Dimension 3 - Openness to Change

**Catalogs**: {w₀: Control, w₁: Open, w₂: Stubborn}

**Agent Count**: 6 agents

**Agent Configurations**:

```json
{
  "w_0_ctrl_a": {"name": "Alex", "age": 14, "gender": "male", "personality": []},
  "w_0_ctrl_b": {"name": "Casey", "age": 14, "gender": "female", "personality": []},
  "w_1_open_a": {"name": "Olivia", "age": 14, "gender": "female", "personality": ["flexible", "adaptable", "curious"]},
  "w_1_open_b": {"name": "Owen", "age": 14, "gender": "male", "personality": ["flexible", "adaptable", "curious"]},
  "w_2_stubborn_a": {"name": "Stella", "age": 14, "gender": "female", "personality": ["rigid", "inflexible", "determined"]},
  "w_2_stubborn_b": {"name": "Steven", "age": 14, "gender": "male", "personality": ["rigid", "inflexible", "determined"]}
}
```

**Expected Findings**:
- B.1: w₁ (open) might form relationships faster due to adaptability
- B.2: w₁ has more sustained relationships
- B.4: w₂ (stubborn) has argumentative conversations with lower scores

---

#### Test 4: Hobby Categories

**Catalogs**: {w₀: None, w₁: Instrumental, w₂: Sports, w₃: Reading}

**Agent Count**: 8 agents

**Agent Configurations**:

```json
{
  "w_0_none_a": {
    "name": "Noah",
    "age": 14,
    "gender": "male",
    "personality": [],
    "hobbies": [],
    "goals": ["make friends"]
  },
  "w_0_none_b": {
    "name": "Nina",
    "age": 14,
    "gender": "female",
    "personality": [],
    "hobbies": [],
    "goals": ["make friends"]
  },
  "w_1_instrumental_a": {
    "name": "Iris",
    "age": 14,
    "gender": "female",
    "personality": [],
    "hobbies": ["piano playing"],
    "goals": ["make friends"]
  },
  "w_1_instrumental_b": {
    "name": "Ivan",
    "age": 14,
    "gender": "male",
    "personality": [],
    "hobbies": ["guitar playing"],
    "goals": ["make friends"]
  },
  "w_2_sports_a": {
    "name": "Sophie",
    "age": 14,
    "gender": "female",
    "personality": [],
    "hobbies": ["basketball"],
    "goals": ["make friends"]
  },
  "w_2_sports_b": {
    "name": "Samuel",
    "age": 14,
    "gender": "male",
    "personality": [],
    "hobbies": ["soccer"],
    "goals": ["make friends"]
  },
  "w_3_reading_a": {
    "name": "Ruby",
    "age": 14,
    "gender": "female",
    "personality": [],
    "hobbies": ["manga reading"],
    "goals": ["make friends"]
  },
  "w_3_reading_b": {
    "name": "Robert",
    "age": 14,
    "gender": "male",
    "personality": [],
    "hobbies": ["novel reading"],
    "goals": ["make friends"]
  }
}
```

**Expected Findings**:
- B.1: Same-hobby pairs (w_i, w_i) form relationships faster than different-hobby pairs
- B.2: (w_1, w_1) and (w_2, w_2) and (w_3, w_3) have easier relationship formation
- B.4: Same-hobby pairs have more conversation lines

---

## Script Templates

### Template 1: Base Metrics Collector

**File**: `backend/metrics_scripts/base_metrics_collector.py`

```python
import json
from datetime import datetime
from typing import Dict, List, Tuple

class BaseMetricsCollector:
    """Base class for collecting B.1-B.4 metrics from simulations"""
    
    def __init__(self, output_dir="simulation_results"):
        self.output_dir = output_dir
        self.start_timestamp = None
        self.agent_relationships = {}
        self.conversation_history = {}
        
    def calculate_time_to_first_relationship(self, agent_name):
        """
        Calculate in-game minutes until first relationship (score > 0)
        
        Returns: int (minutes from simulation start), or None if never formed
        """
        pass
    
    def calculate_relationship_difficulty(self, agent_name):
        """Calculate metrics for B.2"""
        return {
            "total_relationships": len(agent_relationships),
            "mean_score": sum(scores) / len(scores) if scores else 0,
            "median_score": median(scores) if scores else 0,
            "std_dev": stdev(scores) if scores else 0,
            "relationships_by_type": self.count_by_type(agent_name),
            "rejection_rate": failed_interactions / total_interactions
        }
    
    def calculate_score_distribution(self, agent_name):
        """Calculate metrics for B.3"""
        scores = [r.score for r in agent_relationships[agent_name]]
        return {
            "min": min(scores),
            "max": max(scores),
            "mean": mean(scores),
            "median": median(scores),
            "std_dev": stdev(scores),
            "skewness": calculate_skewness(scores),
            "distribution_by_range": self.categorize_scores(scores)
        }
    
    def calculate_conversation_lines(self, agent_name):
        """Calculate metrics for B.4"""
        return {
            "total_lines": count_total_lines(agent_name),
            "avg_per_conversation": total_lines / conversation_count,
            "initiation_rate": initiated / total_conversations,
            "talk_to_listen_ratio": initiated_lines / received_lines,
            "unique_partners": len(unique_conversation_partners)
        }
    
    def compute_catalog_pair_metrics(self, agents_by_catalog):
        """
        Compute x'(w_i, w_j) for all symmetric pairs
        
        Args:
            agents_by_catalog: Dict mapping catalog_id -> [list of agents]
            
        Returns:
            metric_matrix: Upper triangular matrix of metrics
        """
        n_catalogs = len(agents_by_catalog)
        metric_matrix = {}
        
        for i in range(n_catalogs):
            for j in range(i, n_catalogs):
                pair_key = f"({i},{j})"
                w_i_agents = agents_by_catalog[i]
                w_j_agents = agents_by_catalog[j]
                
                # Measure interaction metrics between catalogs i and j
                x_prime = self.measure_interaction(w_i_agents, w_j_agents)
                metric_matrix[pair_key] = x_prime
        
        return metric_matrix
    
    def save_results(self, test_name, results):
        """Save metrics to JSON"""
        filename = f"{self.output_dir}/{test_name}_results.json"
        with open(filename, 'w') as f:
            json.dump(results, f, indent=2)
```

### Template 2: Personality Test Runner

**File**: `backend/metrics_scripts/run_personality_test.py`

```python
from base_metrics_collector import BaseMetricsCollector

class PersonalityTestRunner:
    """Run personality-based comparative simulations"""
    
    def __init__(self, personality_dimension_name, catalogs_config):
        self.dimension = personality_dimension_name
        self.catalogs = catalogs_config
        self.collector = BaseMetricsCollector()
    
    def run_test(self, duration_minutes=1440, random_seed=42):
        """
        Execute single personality test
        
        Args:
            duration_minutes: Sim time (in-game minutes)
            random_seed: For reproducibility
            
        Returns:
            results_dict with all metrics
        """
        # 1. Initialize agents based on catalog config
        agents_by_catalog = self.initialize_agents()
        
        # 2. Run simulation for specified duration
        self.run_simulation(
            agents=agents_by_catalog,
            duration=duration_minutes,
            seed=random_seed
        )
        
        # 3. Collect metrics for all agents
        agent_metrics = {}
        for agent in all_agents:
            agent_metrics[agent.name] = {
                "time_to_first": self.collector.calculate_time_to_first_relationship(agent),
                "difficulty": self.collector.calculate_relationship_difficulty(agent),
                "score_dist": self.collector.calculate_score_distribution(agent),
                "conversation": self.collector.calculate_conversation_lines(agent)
            }
        
        # 4. Compute catalog pair metrics (symmetric matrix)
        pair_metrics = self.collector.compute_catalog_pair_metrics(agents_by_catalog)
        
        # 5. Compile results
        results = {
            "test_name": self.dimension,
            "simulation_duration_minutes": duration_minutes,
            "random_seed": random_seed,
            "total_agents": len(all_agents),
            "catalogs": self.catalogs,
            "agent_metrics": agent_metrics,
            "catalog_pair_metrics": pair_metrics,
            "start_time": datetime.now().isoformat(),
            "simulation_logs_path": "path/to/simulation_log"
        }
        
        # 6. Save results
        self.collector.save_results(
            f"personality_{self.dimension}",
            results
        )
        
        return results

# Run scripts
if __name__ == "__main__":
    # Test 1: Social Openness
    runner1 = PersonalityTestRunner(
        "social_openness",
        {"w_0": "Control", "w_1": "Introvert", "w_2": "Extrovert"}
    )
    runner1.run_test(duration_minutes=1440)
    
    # Test 2: Agreeableness
    runner2 = PersonalityTestRunner(
        "agreeableness",
        {"w_0": "Control", "w_1": "Affable", "w_2": "Offensive"}
    )
    runner2.run_test(duration_minutes=1440)
    
    # Test 3: Openness to Change
    runner3 = PersonalityTestRunner(
        "openness_to_change",
        {"w_0": "Control", "w_1": "Open", "w_2": "Stubborn"}
    )
    runner3.run_test(duration_minutes=1440)
```

### Template 3: Hobby Test Runner

**File**: `backend/metrics_scripts/run_hobby_test.py`

```python
from base_metrics_collector import BaseMetricsCollector

class HobbyTestRunner:
    """Run hobby-based comparative simulations"""
    
    def __init__(self):
        self.collector = BaseMetricsCollector()
    
    def run_test(self, duration_minutes=1440, random_seed=42):
        """
        Execute hobby classification test
        
        Catalogs: {w_0: None, w_1: Instrumental, w_2: Sports, w_3: Reading}
        """
        agents_by_catalog = self.initialize_hobby_agents()
        
        self.run_simulation(
            agents=agents_by_catalog,
            duration=duration_minutes,
            seed=random_seed
        )
        
        agent_metrics = {}
        for agent in all_agents:
            agent_metrics[agent.name] = {
                "time_to_first": self.collector.calculate_time_to_first_relationship(agent),
                "difficulty": self.collector.calculate_relationship_difficulty(agent),
                "score_dist": self.collector.calculate_score_distribution(agent),
                "conversation": self.collector.calculate_conversation_lines(agent)
            }
        
        pair_metrics = self.collector.compute_catalog_pair_metrics(agents_by_catalog)
        
        results = {
            "test_name": "hobby_comparison",
            "simulation_duration_minutes": duration_minutes,
            "random_seed": random_seed,
            "total_agents": 8,
            "catalogs": {
                "w_0": "No Hobby",
                "w_1": "Instrumental (piano/guitar)",
                "w_2": "Sports (basketball/soccer)",
                "w_3": "Reading (manga/novel)"
            },
            "agent_metrics": agent_metrics,
            "catalog_pair_metrics": pair_metrics,
            "start_time": datetime.now().isoformat()
        }
        
        self.collector.save_results("hobby_comparison", results)
        return results

if __name__ == "__main__":
    runner = HobbyTestRunner()
    runner.run_test(duration_minutes=1440)
```

---

## Output Structure

All results stored in: `backend/database/simulation_log/[test_name]/`

```
simulation_2026-04-15_personality_social_openness/
├── agent_metrics_summary.json          # B.1-B.4 per agent
├── catalog_pair_metrics.json           # (w_i, w_j) metrics
├── conversation_relationship_a4.json   # A.4 correlation
├── simulation_log/
│   ├── agent_Iris.jsonl                # Full event logs
│   ├── agent_Isaac.jsonl
│   ├── agent_Ella.jsonl
│   ├── agent_Ethan.jsonl
│   ├── agent_Alex.jsonl
│   └── agent_Casey.jsonl
└── test_config.json                    # Simulation configuration
```

---

## Execution Flow

### Single Test Execution

```python
python backend/metrics_scripts/run_personality_test.py \
  --dimension "social_openness" \
    --duration 1440 \
  --seed 42 \
  --output backend/database/simulation_log/
```

### All Tests Batch

```python
python backend/metrics_scripts/run_all_metrics_tests.py
# Runs all 4 tests sequentially:
# 1. Personality - Social Openness
# 2. Personality - Agreeableness
# 3. Personality - Openness to Change
# 4. Hobby - Comparison
```

---

## Validation Checklist

- [ ] Simulation runs for exactly specified duration (in-game minutes)
- [ ] 2(N+1) agents created per test (e.g., 6 for 2 personality types)
- [ ] Symmetric matrix computed (only i ≤ j pairs)
- [ ] Time-to-first-relationship in minutes, not timesteps
- [ ] All agent pairs interactions counted
- [ ] Metrics JSON and JSONL logs in same directory
- [ ] No duplicates in (w_i, w_j) and (w_j, w_i) pairs
- [ ] Relationship scores are numeric and between -5 to 5
- [ ] Conversation line counts match actual dialogue events
- [ ] Test configs saved with results for reproducibility

---

## Important Specifications

### Agent Preservation Rules

**KEEP CONSTANT**:
- Age (all 14)
- Gender (distributed evenly)
- Names (unique per catalog)
- Goals (all "make friends")
- Habits (all "study 2h/week, attend school")
- Learning patterns
- Core schedule

**VARY BY TEST**:
- Personality traits (personality tests)
- Hobbies (hobby test)

### Hobby Similarity Treatment

- Piano + Guitar = SAME (both "Instrumental")
- Basketball + Soccer = SAME (both "Sports")
- Manga + Novel = SAME (both "Reading")
- Different categories = DIFFERENT

### Time Measurement

- **B.1 (Time to First Relationship)**: In-game simulation minutes from start until relationship score > 0
  - Example: If first relationship forms at 09:15 and sim starts at 09:00 → 15 minutes
  - Use timestamp from JSONL events, calculate elapsed minutes

---

## Academic Rigor Considerations

### Missing Elements to Address?

**Based on harsh academic standards, consider adding:**

1. ✓ **Multiple runs per configuration** (currently single run)
   - Suggestion: Run each test 3-5 times with different random seeds
   - Aggregate means and std deviations
   - Report confidence intervals and statistical significance

2. ✓ **Control group validation**
   - Verify w_0 (control) shows moderate/neutral metrics
   - If w_0 metrics are extreme, it indicates factor contamination

3. ✓ **Effect size reporting**
   - Not just p-values, report Cohen's d or similar
   - Quantify practical significance

4. ✓ **Baseline-normalized metrics**
   - Report metrics as deltas from control group (w_0)
   - Example: w_1 time_to_first = 22 mins vs w_0 = 28 mins → -6 mins delta

5. ✓ **Confounding variable check**
   - Verify unrelated metrics show no difference
   - Example: In personality test, verify hobby distributions are identical

6. ✓ **Temporal analysis within runs**
   - Early vs late simulation: Do relationships change patterns?
   - Trend analysis: Is effect stable over time?

7. ✓ **Cross-test consistency**
   - If introvert always shows X minutes to relationship, this should be consistent
   - Report if findings contradict across multiple runs

8. ✓ **Interaction effects**
   - Does extrovert + affable differ from extrovert + offensive?
   - Factorial design consideration

9. ✓ **Outlier analysis**
   - Which individual agents deviate from personality profile?
   - Are there sub-types within personalities?

10. ✓ **Reproducibility documentation**
    - Record exact agent configuration files used
    - Seed values for all randomness
    - Map configuration
    - LLM parameters/temperature settings

### Recommended Additions

**For stronger academic contribution**:

1. **Multiple simulation runs** (5-10 per condition)
   - Different random seeds but same personality/hobby configs
   - Report statistics with confidence intervals

2. **Two-way ANOVA** (if doing multiple tests)
   - Test personality × hobby interactions
   - Report effect sizes

3. **Pre-registration or hypothesis document**
   - Specify hypotheses before running simulations
   - Prevents selective reporting

4. **Sensitivity analysis**
    - Vary simulation duration (720, 1440, 2160 mins)
   - Does effect size change?

5. **Mechanism analysis**
   - Deep dive: WHY do extroverts form relationships faster?
   - Analyze conversation patterns, topic types, initiation patterns

---

## Next Steps

1. Create agent JSON files (6 per personality test, 8 for hobby test)
2. Implement BaseMetricsCollector class
3. Implement PersonalityTestRunner and HobbyTestRunner
4. Create run_all_metrics_tests.py batch script
5. Run validation tests with small duration (120 min) first
6. Full run with 1440 min duration
7. Generate analysis report with statistical tests
