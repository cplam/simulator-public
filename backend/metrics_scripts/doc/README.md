# Metrics Scripts Documentation Hub

Welcome to the metrics collection system for the Multi-Agent Simulation Personality & Hobby Study. This folder contains all documentation and implementation guides for running controlled experiments that measure personality and hobby effects on agent relationship formation.

---

## 📚 Documentation Overview

### Quick Start
- **New to this system?** Start with [Quick Start Guide](#quick-start-guide) below
- **Running experiments?** Jump to [How to Run Scripts](#how-to-run-scripts)
- **Understanding metrics?** Read [Metrics Planning](#metrics-planning)

### Document Navigation

| Document | Purpose | Best For |
|----------|---------|----------|
| **[METRICS_PLANNING.md](METRICS_PLANNING.md)** | Complete metrics taxonomy and definitions | Understanding what metrics to collect and why |
| **[METRICS_SCRIPTS_DETAILED_PLAN.md](METRICS_SCRIPTS_DETAILED_PLAN.md)** | Script architecture and implementation specs | Technical implementation details |
| **[IMPLEMENTATION_GUIDE.md](IMPLEMENTATION_GUIDE.md)** | Quick reference for implementation | Fast lookup of what to implement |
| **[ACADEMIC_RIGOR_ASSESSMENT.md](ACADEMIC_RIGOR_ASSESSMENT.md)** | Academic standards & recommendations | Thesis/publication quality requirements |

---

## Quick Start Guide

### What is This System Doing?

This system runs **controlled simulations** with varying agent personalities and hobbies to measure their effects on:
- Time to form first relationship (B.1)
- Relationship formation difficulty (B.2)
- Relationship score distribution (B.3)
- Conversation engagement (B.4)
- Relationship vs conversation correlation (A.4)

### Core Concepts

**Catalog System**: Agents are organized into "catalogs" by personality/hobby type
- **w₀** = Control group (no special traits)
- **w₁, w₂, ...** = Different personality/hobby types
- Each catalog has **exactly 2 agents**

**Example**: For social openness test with 3 catalogs (control + introvert + extrovert):
- 6 agents total (2 per catalog)
- Symmetric pair matrix: (w₀,w₀), (w₀,w₁), (w₀,w₂), (w₁,w₁), (w₁,w₂), (w₂,w₂)

**Metrics**: Collected per agent pair interaction across the 1440-minute (1 in-game day) simulation

---

## How to Run Scripts

### Prerequisites

Ensure your environment is set up:

```bash
# From simulator root
cd /userRootPath/simulator

# Activate virtual environment
source .venv/bin/activate

# Install backend dependencies
cd backend
pip install -r requirements.txt
```

### Script Locations

All executable scripts are in: `backend/metrics_scripts/`

```
backend/metrics_scripts/
├── run_experiment.py           # Main entry point - runs any scenario
├── run_all_metrics_tests.py    # Batch runner - runs all 4 tests
├── run_personality_test.py     # Single personality test
├── run_hobby_test.py           # Single hobby test
├── metrics_collector.py        # Core metrics calculation
├── scenario_config.py          # Test configurations
└── validate_metrics_output.py  # Result validation
```

### Execution Methods

#### Method 1: Run Single Scenario (Recommended to Start)

```bash
cd /Users/automatocti/Documents/ust/course/FYP/simulator

python backend/metrics_scripts/run_experiment.py \
  --scenario personality_social_openness \
  --duration 1440 \
  --n-runs 1 \
  --seed 42
```

**Parameters**:
- `--scenario`: Which test to run (see [Available Scenarios](#available-scenarios))
- `--duration`: Simulation time in in-game minutes (default: 1440)
- `--speed`: Optional acceleration override. If omitted, uses backend default runtime speed (same behavior as `python app.py`, usually 60)
- `--n-runs`: Number of independent runs (default: 1, recommended: 5-10)
- `--seed`: Random seed for reproducibility

#### Method 2: Run All Tests Batch

```bash
cd /Users/automatocti/Documents/ust/course/FYP/simulator

python backend/metrics_scripts/run_all_metrics_tests.py \
  --duration 1440 \
  --n-runs 3 \
  --start-run 1
```

This will execute all 4 tests sequentially:
1. Personality - Social Openness (6 agents)
2. Personality - Agreeableness (6 agents)
3. Personality - Openness to Change (6 agents)
4. Hobby Comparison (8 agents)

#### Method 3: Run Quick Validation Test

```bash
# Test system with 120-minute simulation (5 min wall-clock time)
python backend/metrics_scripts/run_experiment.py \
  --scenario personality_social_openness \
  --duration 120 \
  --n-runs 1 \
  --seed 42
```

### Available Scenarios

| Scenario | Agents | Purpose | Expected Duration |
|----------|--------|---------|-------------------|
| `personality_social_openness` | 6 | Extrovert vs Introvert | ~5 min (1440-min sim) |
| `personality_agreeableness` | 6 | Polite vs Rude | ~5 min |
| `personality_openness_to_change` | 6 | Open vs Stubborn | ~5 min |
| `hobby_comparison` | 8 | Shared hobbies effect | ~7 min |
| `a4_correlation` | 6 | Conversation vs relationship | ~5 min |

---

## Output & Results

### Where Results Are Saved

```
backend/database/simulation_log/
└── [scenario_name]_[timestamp]/
  ├── metrics_results.json                           # Full metrics payload (A4, B1-B4, validation)
  ├── metric_matrix.json                             # Raw catalog pair matrix
  ├── metric_matrix_normalized.json                  # Normalized matrix summary
  ├── metric_matrix_heatmap_relationship_score.png   # Heatmap with cell values
  ├── metric_matrix_heatmap_conversation_lines.png   # Heatmap with cell values
  ├── simulation_log/
  │   ├── agent_[NAME].jsonl                         # Raw event logs
  │   └── simulation_metadata.json
  └── test_config.json                               # Agents and settings used
```

### Reading Results

**Agent Metrics Summary** (`agent_metrics_summary.json`):
```json
{
  "agent_name": "Ella",
  "catalog": "w_2_extrovert",
  "B1_time_to_first_relationship_minutes": 27,
  "B2_relationship_difficulty": {
    "total_relationships": 5,
    "mean_score": 2.3
  },
  "B3_score_distribution": {
    "mean": 2.3,
    "std_dev": 1.1,
    "min": 0.5,
    "max": 4.2
  },
  "B4_conversation_analysis": {
    "total_lines": 147,
    "avg_per_conversation": 24.5
  }
}
```

**Catalog Pair Metrics** (`catalog_pair_metrics.json`):
```json
{
  "catalog_pairs": {
    "(0,1)": {
      "catalogs": ["control", "introvert"],
      "agent_pairs": [...],
      "aggregated": {
        "mean_relationship_score": 1.8,
        "mean_conversation_lines": 23.5
      }
    }
  }
}
```

### Validating Results

```bash
python backend/metrics_scripts/validate_metrics_output.py \
  --test-dir backend/database/simulation_log/personality_social_openness_2026-04-15_12-30/
```

Checks:
- ✓ Valid JSON format
- ✓ All metrics present for each agent
- ✓ Symmetric catalog pairs (i ≤ j)
- ✓ Time values in minutes (not timesteps)
- ✓ Relationship scores between -5 and 5

---

## Common Workflows

### Workflow 1: First-Time Setup & Validation (30 minutes)

```bash
# 1. Run quick validation with small duration
python backend/metrics_scripts/run_experiment.py \
  --scenario personality_social_openness \
  --duration 120 \
  --n-runs 1 \
  --seed 42

# 2. Check results saved correctly
ls -la backend/database/simulation_log/personality_social_openness_*/

# 3. Validate output format
python backend/metrics_scripts/validate_metrics_output.py \
  --test-dir backend/database/simulation_log/[latest_dir]/
```

### Workflow 2: Run Single Full Experiment (1-2 hours)

```bash
# Run one test with 5 independent runs
python backend/metrics_scripts/run_experiment.py \
  --scenario personality_social_openness \
  --duration 1440 \
  --n-runs 5 \
  --seed 42
# Each run takes ~5 minutes, so 5 runs ≈ 25 minutes

# Then analyze results
python backend/metrics_scripts/run_experiment.py \
  --scenario personality_social_openness \
  --analyze-only \
  --test-dir backend/database/simulation_log/[results_dir]/
```

### Workflow 3: Full Academic Study (2-3 Days)

This implements all recommendations from [ACADEMIC_RIGOR_ASSESSMENT.md](ACADEMIC_RIGOR_ASSESSMENT.md):

```bash
# Run all 4 tests × 5 runs each (≈ 2 hours total runtime)
python backend/metrics_scripts/run_all_metrics_tests.py \
  --duration 1440 \
  --n-runs 5 \
  --start-run 1

# Generate statistical analysis
python backend/metrics_scripts/run_experiment.py \
  --scenario personality_social_openness \
  --analyze-all \
  --compute-stats
```

---

## Key Metrics Explained

### B.1: Time to First Relationship
- **What**: Minutes elapsed from simulation start until first relationship score > 0
- **Why**: Measures social engagement speed (extroverts should be faster than introverts)
- **Example**: "Ella formed first relationship at 27 minutes"

### B.2: Relationship Difficulty
- **What**: How many relationships formed and their quality distribution
- **Why**: Measures social capacity (affable should form more relationships)
- **Example**: "Adrian formed 5 relationships with mean score 2.3"

### B.3: Score Distribution
- **What**: Statistical properties of relationship strengths (mean, std dev, skewness)
- **Why**: Shows quality consistency (are relationships uniform or polarized?)
- **Example**: "Ella's relationships: mean=2.3, std_dev=1.1, skewness=-0.2"

### B.4: Conversation Lines
- **What**: Total dialogue exchanges and engagement metrics
- **Why**: Measures verbal engagement (extroverts should talk more)
- **Example**: "Ella participated in 147 total lines across 6 conversations"

### A.4: Conversation vs Relationship Correlation
- **What**: Pearson correlation between conversation count and relationship score
- **Why**: Tests if more talking → stronger relationships
- **Example**: "Pearson r = 0.72 (p < 0.05)" - strong effect

---

## Understanding Test Designs

### Personality Tests (3 separate tests)

Each test varies ONE personality dimension while keeping everything else constant:

**Test 1: Social Openness**
- w₀ (Control): No personality
- w₁ (Introvert): Reserved, quiet, prefer solitude
- w₂ (Extrovert): Outgoing, talkative, seek social interaction
- **Agents**: Alex/Casey (control), Iris/Isaac (introvert), Ella/Ethan (extrovert)
- **Hypothesis**: Extroverts form relationships faster

**Test 2: Agreeableness**
- w₀ (Control): No traits
- w₁ (Affable): Polite, helpful, friendly
- w₂ (Offensive): Rude, critical, dismissive
- **Agents**: Alex/Casey, Amber/Adrian, Olivia/Oscar
- **Hypothesis**: Affable form more relationships, offensive form fewer

**Test 3: Openness to Change**
- w₀ (Control): No traits
- w₁ (Open): Flexible, adaptable, curious
- w₂ (Stubborn): Rigid, inflexible, determined
- **Agents**: Alex/Casey, Olivia/Owen, Stella/Steven
- **Hypothesis**: Open agents have more varied relationships

### Hobby Test (1 test, 4 catalogs)

Tests effect of shared hobbies on relationship formation:

- w₀ (None): No structured hobby
- w₁ (Instrumental): Piano/guitar players (Iris/Ivan)
- w₂ (Sports): Basketball/soccer players (Sophie/Samuel)
- w₃ (Reading): Novel/manga readers (Ruby/Robert)
- **Agents**: Noah/Nina (control) + 6 hobbyists
- **Hypothesis**: Same-hobby pairs form relationships faster

---

## Troubleshooting

### Issue: "Agent catalog not found"

**Cause**: Agent JSON files missing

**Fix**:
```bash
# Regenerate agent configs
python backend/metrics_scripts/generate_experiment_agents.py

# Verify files created
ls -la backend/database/agents/
```

### Issue: "No conversations start in experiment runs"

**Cause**: Running with an extreme speed override can starve agent jobs (time advances much faster than LLM/action processing).

**Fix**:
```bash
# Use default runtime speed (recommended for behavior realism)
python backend/metrics_scripts/run_experiment.py \
  --scenario personality_social_openness \
  --duration 1440 \
  --n-runs 1

# Or explicitly match app.py behavior
python backend/metrics_scripts/run_experiment.py \
  --scenario personality_social_openness \
  --duration 1440 \
  --speed 60 \
  --n-runs 1
```

### Issue: "Simulation hung/taking too long"

**Cause**: Speed factor too low or system overloaded

**Fix**:
```bash
# Increase speed moderately (avoid very high values in behavioral studies)
python backend/metrics_scripts/run_experiment.py \
  --scenario personality_social_openness \
  --speed 120 \  # 2x default speed
  --duration 1440
```

### Issue: "Output JSON invalid"

**Cause**: Metrics collection failed partway through

**Fix**:
```bash
# Validate the output
python backend/metrics_scripts/validate_metrics_output.py \
  --test-dir backend/database/simulation_log/[failed_run]/

# Check logs for errors
tail -50 backend/database/simulation_log/[failed_run]/simulation_log/simulation_metadata.json
```

### Issue: "Run index conflicts with existing results"

**Cause**: Run index already exists in results directory

**Fix**:
```bash
# Use new run index
python backend/metrics_scripts/run_experiment.py \
  --scenario personality_social_openness \
  --run-index 10  # Use higher index

# Or remove existing results
rm -rf backend/database/simulation_log/personality_social_openness_*/
```

---

## Academic Rigor Checklist

Before submitting thesis/publication, ensure:

**Data Collection**:
- [ ] Running 5-10 independent runs per scenario (not just 1)
- [ ] Different random seeds for each run
- [ ] Same personality/hobby assignments across seeds
- [ ] Control group (w₀) included in all tests
- [ ] Symmetric pair treatment (i ≤ j only)

**Analysis**:
- [ ] Report mean ± SD with 95% confidence intervals
- [ ] Perform t-tests and report p-values (p < 0.05)
- [ ] Calculate effect sizes (Cohen's d > 0.2)
- [ ] Normalize metrics relative to control group
- [ ] Verify control group shows neutral/moderate values

**Reproducibility**:
- [ ] All agent JSON configurations versioned
- [ ] Random seeds recorded for each run
- [ ] LLM parameters documented (temperature, model)
- [ ] Map configuration specified
- [ ] Git commit hash of simulation engine preserved

**Validation**:
- [ ] Pilot test confirms personality traits affect behavior
- [ ] Validate correlation between personality and measured metrics
- [ ] Check for confounding variables
- [ ] Verify unrelated metrics show no differences
- [ ] Temporal stability: Early vs late game analysis

See [ACADEMIC_RIGOR_ASSESSMENT.md](ACADEMIC_RIGOR_ASSESSMENT.md) for full details.

---

## Related Documentation

- [METRICS_PLANNING.md](METRICS_PLANNING.md) - Complete metrics taxonomy
- [METRICS_SCRIPTS_DETAILED_PLAN.md](METRICS_SCRIPTS_DETAILED_PLAN.md) - Implementation architecture
- [IMPLEMENTATION_GUIDE.md](IMPLEMENTATION_GUIDE.md) - Quick reference guide
- [ACADEMIC_RIGOR_ASSESSMENT.md](ACADEMIC_RIGOR_ASSESSMENT.md) - Thesis quality standards

---

## FAQ

**Q: How long does a full 1440-minute simulation take to run?**
A: ~24 minutes wall-clock at default speed 60. Faster overrides reduce wall-clock time but may reduce interaction realism if set too high.

**Q: Can I run multiple scenarios simultaneously?**
A: Not recommended - each uses significant compute. Run sequentially or use separate machines.

**Q: Do I need to regenerate agent files each run?**
A: No, agents are generated once in `backend/database/agents/` and reused.

**Q: What if I want to test custom personality traits?**
A: Edit `backend/metrics_scripts/scenario_config.py` and add new scenario definition.

**Q: How do I extend to 5 runs if I only ran 1 run initially?**
A: Run with new `--run-index` values (2, 3, 4, 5) - results will aggregate.

**Q: Where should I report bugs or issues?**
A: Check stderr output in terminal or review `backend/database/simulation_log/[test]/simulation_metadata.json`

---

## Next Steps

1. **First time?** Run the [Quick Validation Test](#method-3-run-quick-validation-test)
2. **Ready to collect data?** Follow [Workflow 3: Full Academic Study](#workflow-3-full-academic-study)
3. **Need details?** Consult documentation table at top
4. **Questions on metrics?** See [Key Metrics Explained](#key-metrics-explained)

---

**Last Updated**: 2026-04-15
**Status**: Complete & Production Ready ✓
🚀 METRICS SCRIPTS DOCUMENTATION DIRECTORY
===========================================

## 📁 What's Here?

This directory contains comprehensive documentation for implementing metrics collection (A.4, B.1-B.4) in the multi-agent simulation.

## 🎯 Quick Navigation

| File | Purpose | Read Time | For Whom |
|------|---------|-----------|----------|
| **[00_START_HERE.md](00_START_HERE.md)** | 👈 **BEGIN HERE** - Quick orientation | 5 min | Everyone |
| **[INDEX.md](INDEX.md)** | Complete index & overview | 10 min | Planners, Advisors |
| **[METRICS_PLANNING.md](METRICS_PLANNING.md)** | What metrics are we collecting? | 20 min | All (foundational) |
| **[ACADEMIC_RIGOR_ASSESSMENT.md](ACADEMIC_RIGOR_ASSESSMENT.md)** | ⚠️ CRITICAL - Academic standards | 25 min | Researchers, Thesis writers |
| **[IMPLEMENTATION_GUIDE.md](IMPLEMENTATION_GUIDE.md)** | Implementation checklist | 10 min | Developers (reference) |
| **[METRICS_SCRIPTS_DETAILED_PLAN.md](METRICS_SCRIPTS_DETAILED_PLAN.md)** | Detailed design & code templates | 30 min | Developers (implementation) |

---

## ⚡ Reading Path by Role

### Project Manager / Thesis Advisor
1. Read: [00_START_HERE.md](00_START_HERE.md) (5 min)
2. Read: [METRICS_PLANNING.md](METRICS_PLANNING.md) (20 min)
3. Read: [ACADEMIC_RIGOR_ASSESSMENT.md](ACADEMIC_RIGOR_ASSESSMENT.md) (25 min)

**Total**: 50 minutes

### Developer / Implementer
1. Read: [00_START_HERE.md](00_START_HERE.md) (5 min)
2. Read: [METRICS_PLANNING.md](METRICS_PLANNING.md) (20 min)
3. Skim: [ACADEMIC_RIGOR_ASSESSMENT.md](ACADEMIC_RIGOR_ASSESSMENT.md) (quality standards)
4. Reference: [IMPLEMENTATION_GUIDE.md](IMPLEMENTATION_GUIDE.md) (while coding)
5. Deep-dive: [METRICS_SCRIPTS_DETAILED_PLAN.md](METRICS_SCRIPTS_DETAILED_PLAN.md) (for code)

**Total**: 60+ minutes study + implementation

### Quality Assurance / Validator
1. Read: [ACADEMIC_RIGOR_ASSESSMENT.md](ACADEMIC_RIGOR_ASSESSMENT.md) (validation standards)
2. Use: [IMPLEMENTATION_GUIDE.md](IMPLEMENTATION_GUIDE.md) (validation checklist)
3. Reference: [METRICS_SCRIPTS_DETAILED_PLAN.md](METRICS_SCRIPTS_DETAILED_PLAN.md) (expected outputs)

**Total**: 30 minutes + testing

### Academic Writing / Thesis
1. Read: [METRICS_PLANNING.md](METRICS_PLANNING.md) (methodology)
2. Reference: [METRICS_SCRIPTS_DETAILED_PLAN.md](METRICS_SCRIPTS_DETAILED_PLAN.md) (experimental design)
3. Follow: [ACADEMIC_RIGOR_ASSESSMENT.md](ACADEMIC_RIGOR_ASSESSMENT.md) (ensure rigor)

**Total**: Research + write

---

## 🚨 Critical Findings Summary

| Issue | Impact | Fix |
|-------|--------|-----|
| Single run per condition | ❌ NO statistical significance | Run 5-10 seeds per config |
| No statistical testing | ❌ Cannot distinguish real from noise | Add t-tests, p-values, effect sizes |
| Missing baseline comparison | ⚠️ Hard to interpret results | Normalize metrics vs w₀ |
| No personality validation | ❌ Traits might not affect behavior | Pilot test with 2 agents |

👉 **Read [ACADEMIC_RIGOR_ASSESSMENT.md](ACADEMIC_RIGOR_ASSESSMENT.md) FIRST** - Do not skip this.

---

## 🎯 What Will You Build?

### Tests
- **3 Personality dimension tests** (6 agents each)
  - Test 1: Social Openness (Introvert vs Extrovert vs Control)
  - Test 2: Agreeableness (Affable vs Offensive vs Control)
  - Test 3: Openness to Change (Open vs Stubborn vs Control)

- **1 Hobby test** (8 agents)
  - Instrumental, Sports, Reading, None (Control)

### Metrics Collected
- **B.1**: Time to first relationship (minutes)
- **B.2**: Relationship difficulty (count, scores)
- **B.3**: Score distribution (mean, std, skewness)
- **B.4**: Conversation lines (total, per partner)
- **A.4**: Correlation between conversation & relationship

### Output
- JSON files with metrics for each test
- Catalog pair comparisons (symmetric matrix: i ≤ j only)
- Statistical analysis results
- Expected: ~200+ simulations for rigor

---

## 📊 Quick Facts

| Metric | Value |
|--------|-------|
| Documents | 6 MD files (INDEX + 5 core docs) |
| Total Content | ~75 KB |
| Tests | 4 (3 personality + 1 hobby) |
| Agents per test | 6-8 agents |
| Simulation Duration | 1440 in-game minutes per run |
| **Required Runs** | 5-10 per configuration |
| **Total Simulations** | ~200+ |
| Implementation Time | 3-4 weeks |
| Read Time | 40-60 minutes |

---

## ✅ Before You Start

- [ ] Read [00_START_HERE.md](00_START_HERE.md)
- [ ] Read [METRICS_PLANNING.md](METRICS_PLANNING.md)
- [ ] Read [ACADEMIC_RIGOR_ASSESSMENT.md](ACADEMIC_RIGOR_ASSESSMENT.md) ⚠️ CRITICAL
- [ ] Understand multi-run requirement (5-10 runs)
- [ ] Confirm compute resources available (~3-5 hours per run)
- [ ] Prepare LLM parameter documentation template
- [ ] Review agent JSON template examples in [METRICS_SCRIPTS_DETAILED_PLAN.md](METRICS_SCRIPTS_DETAILED_PLAN.md)

---

## 🔗 Parent Directory

`/backend/metrics_scripts/` contains:
- `doc/` ← **You are here**
- `run_experiment.py` - Main execution script
- `scenario_config.py` - Test configurations
- `metrics_collector.py` - Core metrics logic
- `validate_metrics_output.py` - Validation tools

---

## 📝 Document Versions

- **00_START_HERE.md**: v1.0 (2026-04-15) - Quick orientation
- **INDEX.md**: v1.0 (2026-04-15) - Complete index
- **METRICS_PLANNING.md**: Complete with all sections
- **ACADEMIC_RIGOR_ASSESSMENT.md**: Complete with Tier system
- **IMPLEMENTATION_GUIDE.md**: Complete with all checklists
- **METRICS_SCRIPTS_DETAILED_PLAN.md**: Complete with Python templates

**Last Updated**: 2026-04-15  
**Status**: ✅ Ready for implementation  
**Next Step**: [Start with 00_START_HERE.md](00_START_HERE.md)

---

## 🎓 For Thesis/Academic Submission

Follow this checklist from [ACADEMIC_RIGOR_ASSESSMENT.md](ACADEMIC_RIGOR_ASSESSMENT.md):

- [ ] Pilot tested that personality traits affect behavior as expected
- [ ] Running 5-10 seeds per condition (not 1 per condition)
- [ ] Report mean ± SD with 95% CI
- [ ] Report p-values and effect sizes
- [ ] Normalized metrics vs. control group
- [ ] Verified no confounding in unrelated metrics
- [ ] Documented all parameters, seeds, LLM settings
- [ ] Agent JSON files versioned in git
- [ ] Temporal breakdown (early/mid/late game)
- [ ] Results reproducible by someone else with documentation
- [ ] Acknowledged limitations explicitly

---

**Location**: `/backend/metrics_scripts/doc/`  
**Begin Here**: [00_START_HERE.md](00_START_HERE.md) →
