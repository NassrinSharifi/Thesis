# Graph Report - Thesis  (2026-11-09)

## Corpus Check
- 59 files · ~315,643 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 848 nodes · 1138 edges · 56 communities (52 shown, 4 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 66 edges (avg confidence: 0.6)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `ac943abf`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Thesis Project CLAUDE.md
- cp_solve.py
- log_record_from_model
- ModelParameters
- StructureData
- .minimize
- Graphify Skill
- evaluate_schedule
- GridshellCP
- Pyomo - Mathematical Optimization Modeling
- cp_plots.py
- build_merge() Graph Merge Function
- Graphify Video Transcription via Whisper
- Pymoo Genetic Operators Reference
- Pymoo Test Problems Reference
- Pymoo - Multi-Objective Optimization in Python
- GridshellMILP
- Find Skills
- _SolveProgress
- run_logger.py
- /graphify
- Multi-Criteria Decision Making (MCDM)
- Core Visualization Types
- data_loader.py
- Constraint Handling Techniques
- model_config.py
- Obsidian Vault — Note Writing Rules
- dummy_data.py
- VerificationReport
- Identity and Core Behavior
- Pymoo Algorithms Reference
- Project Structure and Organization
- Multi-Objective Optimization Algorithms
- cp_instance.py
- Thesis Project — Active State
- Exact-Solver Pipeline — Usage Guide
- Single-Objective Optimization Algorithms
- LaTeX Output Standards
- pymoo/SKILL.md
- graphify reference: extra exports and benchmark
- CPInstance
- Pareto Front
- RTK - Rust Token Killer
- .claude/CLAUDE.md
- graphify reference: add a URL and watch a folder
- graphify reference: commit hook and native CLAUDE.md integration
- graphify reference: query, path, explain
- graphify reference: incremental update and cluster-only
- graphify reference: GitHub clone and cross-repo merge
- graphify reference: transcribe video and audio
- extraction-spec.md

## God Nodes (most connected - your core abstractions)
1. `CPInstance` - 32 edges
2. `GridshellCP` - 26 edges
3. `GridshellMILP` - 26 edges
4. `StructureData` - 20 edges
5. `ModelParameters` - 19 edges
6. `Pyomo - Mathematical Optimization Modeling` - 15 edges
7. `log_record_from_model()` - 14 edges
8. `Pymoo - Multi-Objective Optimization in Python` - 12 edges
9. `save_all_plots()` - 11 edges
10. `Schedule` - 11 edges

## Surprising Connections (you probably didn't know these)
- `Constraint Handling Techniques` --semantically_similar_to--> `Inventory Volume Caps and Holding Costs`  [INFERRED] [semantically similar]
  .claude/skills/pymoo/references/constraints_mcdm.md → CLAUDE.md
- `Thesis Project CLAUDE.md` --references--> `Mathematical Formulation PDF`  [EXTRACTED]
  CLAUDE.md → formulation/main.pdf
- `_scale()` --uses--> `StructureData`  [INFERRED]
  src-cpsat/cp_instance.py → src/data_loader.py
- `compare_stage_vars_to_derived()` --calls--> `_check()`  [INFERRED]
  src/verification.py → src-cpsat/cp_instance.py
- `Parallel Coordinate Plot (PCP)` --conceptually_related_to--> `Three Objectives: Cost, Time, CO2`  [INFERRED]
  .claude/skills/pymoo/references/visualization.md → CLAUDE.md

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Graphify Skill Reference Suite** — skills_graphify_skill_graphify_skill, claude_skills_graphify_references_extraction_spec_extraction_subagent_prompt, claude_skills_graphify_references_query_query_path_explain, claude_skills_graphify_references_exports_extra_exports, claude_skills_graphify_references_hooks_commit_hook, claude_skills_graphify_references_github_and_merge_github_clone_merge, claude_skills_graphify_references_add_watch_add_url_ingest [EXTRACTED 1.00]
- **Pareto Analysis Workflow: NSGA-II → Pareto Front → MCDM → PCP** — concept_nsga2, concept_pareto_front, concept_mcdm, concept_pcp_visualization [INFERRED 0.85]
- **Simulation-Based Optimization Core Triad** — claude_rules_01_indentity_simulation_based_moo, claude_rules_01_indentity_des, rules_03_project_and_structure_integration_principle [INFERRED 0.85]

## Communities (56 total, 4 thin omitted)

### Community 0 - "Thesis Project CLAUDE.md"
Cohesion: 0.40
Nodes (5): Thesis Project CLAUDE.md, Inventory Volume Caps and Holding Costs, Site Assembly Precedence Constraints, Steel Gridshell Supply Chain Pipeline, Mathematical Formulation PDF

### Community 1 - "cp_solve.py"
Cohesion: 0.13
Nodes (28): Event days of one solution; instance and requirement order as CPInstance., Schedule, FrontPoint, _point(), _presolve_seconds(), Path, Solve protocol: anchors, the front walk, and saving of every result.…, Result of one solve; ``schedule`` is None when none was found. (+20 more)

### Community 2 - "log_record_from_model"
Cohesion: 0.12
Nodes (23): Any, append_run_record(), extract_gap(), extract_iteration_count(), extract_node_count(), _finite_or_none(), _int_or_none(), log_record_from_model() (+15 more)

### Community 3 - "ModelParameters"
Cohesion: 0.13
Nodes (22): f2_granularity(), Smallest possible spacing between distinct F2 values. Every stage duration is…, ModelParameters, All operational and economic parameters for the gridshell MILP. Each field name…, compare_stage_vars_to_derived(), compute_true_spans(), extract_schedule(), _int_val() (+14 more)

### Community 4 - "StructureData"
Cohesion: 0.12
Nodes (25): analytic_lower_bound(), analytic_lower_bound_f1(), analytic_lower_bound_f2(), bound_report(), min_assembly_days(), n_instances(), print_bound_report(), Analytic lower bounds and LP-relaxation diagnostics for GridshellMILP.… (+17 more)

### Community 5 - ".minimize"
Cohesion: 0.05
Nodes (35): ConstrainedProblem, MyBiObjectiveProblem, Custom problem definition example using pymoo. This script demonstrates how to…, Solve custom constrained problem., Custom bi-objective optimization problem. Minimize: f1(x) = x1^2 + x2^2 f2(x) =…, Evaluate objectives for a single solution., Custom constrained bi-objective problem. Minimize: f1(x) = x1 f2(x) = (1 + x2)…, Evaluate objectives and constraints. (+27 more)

### Community 6 - "Graphify Skill"
Cohesion: 0.14
Nodes (14): Graphify Knowledge Graph Integration, Add URL and Watch Folder, Extra Exports (Wiki, Neo4j, SVG, GraphML, MCP), Confidence Score Rubric, Extraction Subagent Prompt Specification, Node ID Format Convention, GitHub Clone and Cross-Repo Merge, Git Commit Hook and CLAUDE.md Integration (+6 more)

### Community 7 - "evaluate_schedule"
Cohesion: 0.18
Nodes (11): _check_precedence(), _count_setups(), evaluate_schedule(), Evaluation, Re-evaluate a schedule from its event days alone, without the solver. Every…, Append a violation for each broken level or slice precedence., Count runs of consecutive cutting days, summed over the plate groups., Daily profiles (index 0 is day 1), costs in EUR and durations in days. (+3 more)

### Community 8 - "GridshellCP"
Cohesion: 0.08
Nodes (23): IntervalVar, IntVar, GridshellCP, Hint a previous solution of an identically built model. Parameters ----------…, Create and register an integer variable., Create and register a boolean variable., Create a day variable with domain [1, T_max]., Create the event days c, d^F, d^A, d^B and d^S. (+15 more)

### Community 9 - "Pyomo - Mathematical Optimization Modeling"
Cohesion: 0.06
Nodes (33): 1. Diet Problem (Classic Linear Programming), 2. Blending Problem (Chemical/Process Engineering), Anti-Patterns (NEVER), Basic Pattern - Simple Linear Model (Concrete), Best Practices, Common Pitfalls and Solutions, Components, Concrete vs. Abstract Models (+25 more)

### Community 10 - "cp_plots.py"
Cohesion: 0.20
Nodes (19): Figure, _costs(), _gantt(), _inventory(), _pareto(), _project_horizon(), Path, Result figures for a CP-SAT run. Produces, for the cheapest and fastest… (+11 more)

### Community 11 - "build_merge() Graph Merge Function"
Cohesion: 1.00
Nodes (3): build_merge() Graph Merge Function, Graphify Incremental Graph Update, Graphify Incremental Update Reference

### Community 13 - "Pymoo Genetic Operators Reference"
Cohesion: 0.04
Nodes (47): Genetic Operators (SBX, PM, OX), Binary GA:, Bitflip Mutation, Bounce Back Repair, Crossover Operators, Custom Mutation, Custom Repair, Custom Sampling (+39 more)

### Community 14 - "Pymoo Test Problems Reference"
Cohesion: 0.05
Nodes (42): DTLZ Benchmark Suite, ZDT Benchmark Suite, Ackley Function, BNH (Binh and Korn), Constrained Multi-Objective Problems, Custom Problem Definition, DAS-CMOP, DF Test Suite (+34 more)

### Community 15 - "Pymoo - Multi-Objective Optimization in Python"
Cohesion: 0.06
Nodes (35): Additional Notes, Algorithm Selection Guide, Benchmark Problems, Best practices:, Common issues and solutions:, Constrained Problems, Core Concepts, Genetic Operator Customization (+27 more)

### Community 16 - "GridshellMILP"
Cohesion: 0.08
Nodes (18): Objective, SolverFactory, GridshellMILP, SolverResults, Activate one objective, deactivate the other, and solve. Constraint activation…, Earliest and latest feasible assembly day for instance (m, k). Derived by…, Fix x[m,k,t] = 0 outside each instance's precedence time window. Optimum-…, Add redundant-but-valid cuts that hand the LP relaxation the combinatorial… (+10 more)

### Community 17 - "Find Skills"
Cohesion: 0.14
Nodes (13): Common Skill Categories, Find Skills, How to Help Users Find Skills, Step 1: Understand What They Need, Step 2: Check the Leaderboard First, Step 3: Search for Skills, Step 4: Verify Quality Before Recommending, Step 5: Present Options to the User (+5 more)

### Community 18 - "_SolveProgress"
Cohesion: 0.18
Nodes (7): Time bar of one solve, annotated with the incumbent, bound and gap. The bar…, Store the objective of a new incumbent and when it was found., Store an improved objective bound., Stop the ticker and close the bar, showing the final status., Redraw the bar periodically until the solve ends., Format the incumbent, bound and relative gap in display units., _SolveProgress

### Community 19 - "run_logger.py"
Cohesion: 0.16
Nodes (23): _finish(), _latest_per_instance(), load_run_log(), _loglinear_fit(), _plot_by_series(), plot_gap_vs_size(), plot_scaling(), plot_time_growth() (+15 more)

### Community 20 - "/graphify"
Cohesion: 0.08
Nodes (25): For /graphify add and --watch, For /graphify query, For the commit hook and native CLAUDE.md integration, For --update and --cluster-only, /graphify, Honesty Rules, Interpreter guard for subcommands, Part A - Structural extraction for code files (+17 more)

### Community 21 - "Multi-Criteria Decision Making (MCDM)"
Cohesion: 0.10
Nodes (19): 1. Pseudo-Weights, 2. Compromise Programming, 3. Interactive Decision Making, Advanced MCDM Techniques, Constraint Handling, Constraint-Handling Algorithms, Constraint Handling Guidelines, Decision Making Context (+11 more)

### Community 22 - "Core Visualization Types"
Cohesion: 0.08
Nodes (24): Parallel Coordinate Plot (PCP), 1. Algorithm Comparison, 1. Scatter Plots, 2. Many-objective Analysis, 2. Parallel Coordinate Plots (PCP), 3. Decision Making, 3. Heatmap, 4. Convergence Visualization (+16 more)

### Community 23 - "data_loader.py"
Cohesion: 0.22
Nodes (8): load_structure_data(), Path, Load and parse a gridshell structure data file into sets and parameters…, Parse a gridshell structure .xlsx file and return a StructureData object.…, Check all structural invariants stated in formulation/main.tex Section 1.7…, _validate(), Pyomo MILP model for bi-objective optimization of prefabricated steel gridshell…, # NOTE: C30a uses dispatch day (no +L_B), unlike C29a (+L_A). This is

### Community 24 - "Constraint Handling Techniques"
Cohesion: 0.33
Nodes (6): 1. Feasibility First (Default), 2. Penalty Methods, 3. Constraint as Objective, 4. Epsilon-Constraint Handling, 5. Repair Operators, Constraint Handling Techniques

### Community 25 - "model_config.py"
Cohesion: 0.25
Nodes (10): default_parameters(), derive_t_max(), make_parameters(), make_solver_settings(), Compute a conservative upper bound T_max for the planning horizon. The bound…, Build a ModelParameters instance with default values calibrated to the given…, Build ModelParameters with explicit per-run override support. Precedence order…, Stopping criteria for the exact solver (CBC). Defaults are calibrated for… (+2 more)

### Community 26 - "Obsidian Vault — Note Writing Rules"
Cohesion: 0.20
Nodes (9): After writing, Citation policy (inherited, non-negotiable), Citing code — three mechanisms, in this order, Content standard, Formatting, Location — the vault is NOT the repo, Obsidian Vault — Note Writing Rules, Required frontmatter (+1 more)

### Community 27 - "dummy_data.py"
Cohesion: 0.22
Nodes (14): ndarray, _build_incidence(), generate_dummy_dataset(), generate_scaled_dummy_dataset(), DataFrame, Path, Generate and validate a synthetic dummy dataset for Phase 2a model…, Build a binary (n_mod × n_grp) incidence matrix where: - Each row sums to… (+6 more)

### Community 28 - "VerificationReport"
Cohesion: 0.25
Nodes (5): Collected PASS/FAIL results for all constraint checks., Record a single check result. Parameters ---------- name : str Constraint or…, True if every recorded check passed., One-line summary string., VerificationReport

### Community 29 - "Identity and Core Behavior"
Cohesion: 0.05
Nodes (43): Compare Optimization Methods Command, Formulate Model Command, Optimize Command, Discrete-Event Simulation (DES), Mixed-Integer Linear Programming (MILP), MOEA/D, NSGA-II, Novelty Tagging Labels (STANDARD/NOVEL CANDIDATE/ASSUMPTION/OPEN QUESTION) (+35 more)

### Community 30 - "Pymoo Algorithms Reference"
Cohesion: 0.18
Nodes (11): MOEA/D Algorithm, NSGA-II Algorithm, NSGA-III Algorithm, Algorithm Selection Guidelines, Constrained Optimization, D-NSGA-II, Dynamic Multi-Objective Algorithms, ISRES (Improved SRES) (+3 more)

### Community 31 - "Project Structure and Organization"
Cohesion: 0.17
Nodes (11): Simulation-Based Multi-Objective Optimization (SB-MOO), Python Files vs Jupyter Notebooks Rule, Data Folder, Directory Layout, Integration Principle, Jupyter notebooks → notebooks/, Project Root, Project Structure and Organization (+3 more)

### Community 32 - "Multi-Objective Optimization Algorithms"
Cohesion: 0.20
Nodes (10): AGE-MOEA, MOEA/D (Multi-Objective Evolutionary Algorithm based on Decomposition), Multi-Objective Optimization Algorithms, NSGA-II (Non-dominated Sorting Genetic Algorithm II), NSGA-III, R-NSGA-II (Reference Point Based NSGA-II), RVEA (Reference Vector guided Evolutionary Algorithm), SMS-EMOA (+2 more)

### Community 33 - "cp_instance.py"
Cohesion: 0.14
Nodes (19): build_instance(), _check(), CPParameters, _down(), _exact(), load_parameters(), Path, Manual parameters and the integer-scaled instance for the CP-SAT model.… (+11 more)

### Community 34 - "Thesis Project — Active State"
Cohesion: 0.22
Nodes (8): Current Phase, Current To-Do, Decisions Locked In, Do Not Do, Known Issues and Open Questions, Project Overview, Session Log, Thesis Project — Active State

### Community 35 - "Exact-Solver Pipeline — Usage Guide"
Cohesion: 0.15
Nodes (12): 1. Point the pipeline at a dataset, 2. Set / override solver and model parameters, 2b. Check bound quality before trusting a gap, 3. Run one scenario and find its logs, 4. Run a scaling sequence of increasing dimension, 5. Load logs, tabulate, and plot, Bi-objective analysis is out of scope for Phase 2a, Caveat for reporting (applies to every logged run) (+4 more)

### Community 36 - "Single-Objective Optimization Algorithms"
Cohesion: 0.22
Nodes (9): CMA-ES, Differential Evolution (DE), Genetic Algorithm (GA), MixedVariableGA, Nelder-Mead, Optuna (Mixed-Variable SOO), Particle Swarm Optimization (PSO), Pattern Search (+1 more)

### Community 37 - "LaTeX Output Standards"
Cohesion: 0.29
Nodes (6): Equation Style, File Location, LaTeX Output Standards, main.tex Structure, Package and Command Rules, Table Style

### Community 38 - "pymoo/SKILL.md"
Cohesion: 0.24
Nodes (8): ElementwiseProblem Interface, Parallel Evaluation (StarmapParallelization), Simulation-Based Optimization Integration, Joblib Interface, Notes, Pymoo Parallelization Reference, Starmap Interface (Threads or Processes), When to Use

### Community 39 - "graphify reference: extra exports and benchmark"
Cohesion: 0.25
Nodes (7): graphify reference: extra exports and benchmark, Step 6b - Wiki (only if --wiki flag), Step 7 - Neo4j export (only if --neo4j or --neo4j-push flag), Step 7b - SVG export (only if --svg flag), Step 7c - GraphML export (only if --graphml flag), Step 7d - MCP server (only if --mcp flag), Step 8 - Token reduction benchmark (only if total_words > 5000)

### Community 40 - "CPInstance"
Cohesion: 0.16
Nodes (18): CPInstance, Return the spacing of the F2 lattice, in hundredths of a day., Integer data consumed by the model builder. Volumes are in cm3, money in micro-…, _assembly_days(), _consolidated_dispatch(), _cut_days(), greedy_schedule(), _module_days() (+10 more)

### Community 41 - "Pareto Front"
Cohesion: 0.50
Nodes (4): Multi-Criteria Decision Making, Pareto Front, Three Objectives: Cost, Time, CO2, Pymoo Constraints and MCDM Reference

### Community 42 - "RTK - Rust Token Killer"
Cohesion: 0.40
Nodes (4): Hook-Based Usage, Installation Verification, Meta Commands (always use rtk directly), RTK - Rust Token Killer

### Community 44 - ".claude/CLAUDE.md"
Cohesion: 0.50
Nodes (3): graphify, graphify, My Core Instructions

### Community 45 - "graphify reference: add a URL and watch a folder"
Cohesion: 0.50
Nodes (3): For /graphify add, For --watch, graphify reference: add a URL and watch a folder

### Community 46 - "graphify reference: commit hook and native CLAUDE.md integration"
Cohesion: 0.50
Nodes (3): For git commit hook, For native CLAUDE.md integration, graphify reference: commit hook and native CLAUDE.md integration

### Community 47 - "graphify reference: query, path, explain"
Cohesion: 0.50
Nodes (3): For /graphify explain, For /graphify path, graphify reference: query, path, explain

### Community 48 - "graphify reference: incremental update and cluster-only"
Cohesion: 0.50
Nodes (3): For --cluster-only, For --update (incremental re-extraction), graphify reference: incremental update and cluster-only

## Knowledge Gaps
- **313 isolated node(s):** `Meta Commands (always use rtk directly)`, `Installation Verification`, `Hook-Based Usage`, `File Location`, `main.tex Structure` (+308 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **4 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `GridshellCP` connect `GridshellCP` to `CPInstance`, `cp_solve.py`, `.minimize`, `cp_instance.py`?**
  _High betweenness centrality (0.070) - this node is a cross-community bridge._
- **Why does `StructureData` connect `StructureData` to `GridshellMILP`, `cp_instance.py`, `ModelParameters`, `data_loader.py`?**
  _High betweenness centrality (0.067) - this node is a cross-community bridge._
- **Why does `CPInstance` connect `CPInstance` to `cp_instance.py`, `cp_solve.py`, `evaluate_schedule`, `GridshellCP`, `cp_plots.py`?**
  _High betweenness centrality (0.056) - this node is a cross-community bridge._
- **Are the 20 inferred relationships involving `CPInstance` (e.g. with `_gantt()` and `_inventory()`) actually correct?**
  _`CPInstance` has 20 INFERRED edges - model-reasoned connections that need verification._
- **Are the 2 inferred relationships involving `GridshellMILP` (e.g. with `StructureData` and `ModelParameters`) actually correct?**
  _`GridshellMILP` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Are the 12 inferred relationships involving `StructureData` (e.g. with `analytic_lower_bound()` and `analytic_lower_bound_f1()`) actually correct?**
  _`StructureData` has 12 INFERRED edges - model-reasoned connections that need verification._
- **Are the 11 inferred relationships involving `ModelParameters` (e.g. with `analytic_lower_bound()` and `analytic_lower_bound_f1()`) actually correct?**
  _`ModelParameters` has 11 INFERRED edges - model-reasoned connections that need verification._