# Graph Report - Thesis  (2026-08-17)

## Corpus Check
- 49 files · ~88,447 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 722 nodes · 934 edges · 60 communities (50 shown, 10 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 58 edges (avg confidence: 0.61)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `8382e27a`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- [[_COMMUNITY_Thesis Project & DES Concepts|Thesis Project & DES Concepts]]
- [[_COMMUNITY_Research Workflow & Rules|Research Workflow & Rules]]
- [[_COMMUNITY_Resource Monitoring Layer|Resource Monitoring Layer]]
- [[_COMMUNITY_SimPy Container & Environment|SimPy Container & Environment]]
- [[_COMMUNITY_SimPy Simulation Template|SimPy Simulation Template]]
- [[_COMMUNITY_pymoo Problem Definition|pymoo Problem Definition]]
- [[_COMMUNITY_Graphify Pipeline & Extraction|Graphify Pipeline & Extraction]]
- [[_COMMUNITY_Multi-Criteria Decision Making|Multi-Criteria Decision Making]]
- [[_COMMUNITY_Many-Objective Optimization|Many-Objective Optimization]]
- [[_COMMUNITY_Multi-Objective Optimization|Multi-Objective Optimization]]
- [[_COMMUNITY_Single-Objective Baseline|Single-Objective Baseline]]
- [[_COMMUNITY_Graphify Incremental Update|Graphify Incremental Update]]
- [[_COMMUNITY_Graphify Video Transcription|Graphify Video Transcription]]
- [[_COMMUNITY_Community 13|Community 13]]
- [[_COMMUNITY_Community 14|Community 14]]
- [[_COMMUNITY_Community 15|Community 15]]
- [[_COMMUNITY_Community 16|Community 16]]
- [[_COMMUNITY_Community 17|Community 17]]
- [[_COMMUNITY_Community 18|Community 18]]
- [[_COMMUNITY_Community 19|Community 19]]
- [[_COMMUNITY_Community 20|Community 20]]
- [[_COMMUNITY_Community 21|Community 21]]
- [[_COMMUNITY_Community 22|Community 22]]
- [[_COMMUNITY_Community 23|Community 23]]
- [[_COMMUNITY_Community 24|Community 24]]
- [[_COMMUNITY_Community 25|Community 25]]
- [[_COMMUNITY_Community 26|Community 26]]
- [[_COMMUNITY_Community 27|Community 27]]
- [[_COMMUNITY_Community 28|Community 28]]
- [[_COMMUNITY_Community 29|Community 29]]
- [[_COMMUNITY_Community 30|Community 30]]
- [[_COMMUNITY_Community 31|Community 31]]
- [[_COMMUNITY_Community 32|Community 32]]
- [[_COMMUNITY_Community 33|Community 33]]
- [[_COMMUNITY_Community 34|Community 34]]
- [[_COMMUNITY_Community 35|Community 35]]
- [[_COMMUNITY_Community 36|Community 36]]
- [[_COMMUNITY_Community 37|Community 37]]
- [[_COMMUNITY_Community 38|Community 38]]
- [[_COMMUNITY_Community 39|Community 39]]
- [[_COMMUNITY_Community 40|Community 40]]
- [[_COMMUNITY_Community 41|Community 41]]
- [[_COMMUNITY_Community 42|Community 42]]
- [[_COMMUNITY_Community 43|Community 43]]
- [[_COMMUNITY_Community 44|Community 44]]
- [[_COMMUNITY_Community 45|Community 45]]
- [[_COMMUNITY_Community 46|Community 46]]
- [[_COMMUNITY_Community 47|Community 47]]
- [[_COMMUNITY_Community 48|Community 48]]
- [[_COMMUNITY_Community 49|Community 49]]
- [[_COMMUNITY_Community 50|Community 50]]
- [[_COMMUNITY_Community 51|Community 51]]
- [[_COMMUNITY_Community 55|Community 55]]
- [[_COMMUNITY_Community 57|Community 57]]
- [[_COMMUNITY_Community 59|Community 59]]

## God Nodes (most connected - your core abstractions)
1. `GridshellMILP` - 34 edges
2. `ModelParameters` - 26 edges
3. `StructureData` - 25 edges
4. `pareto_front()` - 15 edges
5. `log_record_from_model()` - 15 edges
6. `Pyomo - Mathematical Optimization Modeling` - 15 edges
7. `PayoffTable` - 14 edges
8. `extract_schedule()` - 14 edges
9. `solve_and_log()` - 12 edges
10. `Pymoo - Multi-Objective Optimization in Python` - 12 edges

## Surprising Connections (you probably didn't know these)
- `Constraint Handling Techniques` --semantically_similar_to--> `Inventory Volume Caps and Holding Costs`  [INFERRED] [semantically similar]
  .claude/skills/pymoo/references/constraints_mcdm.md → CLAUDE.md
- `Thesis Project CLAUDE.md` --references--> `Mathematical Formulation PDF`  [EXTRACTED]
  CLAUDE.md → formulation/main.pdf
- `SimPy Process Interaction Patterns` --semantically_similar_to--> `Site Assembly Precedence Constraints`  [INFERRED] [semantically similar]
  .claude/skills/simpy/references/process-interaction.md → CLAUDE.md
- `Parallel Coordinate Plot (PCP)` --conceptually_related_to--> `Three Objectives: Cost, Time, CO2`  [INFERRED]
  .claude/skills/pymoo/references/visualization.md → CLAUDE.md
- `Formulate Model Command` --references--> `Formulation Protocol`  [INFERRED]
  .claude/commands/formulate-model.md → .claude/rules/02-formulation.md

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Formulation-to-Code Consistency Pipeline** — rules_02_formulation_formulation_protocol, rules_04_python_standards_formulation_linkage, rules_05_latex_standards_latex_output_standards [INFERRED 0.85]
- **Graphify Skill Reference Suite** — skills_graphify_skill_graphify_skill, references_extraction_spec_extraction_subagent_prompt, references_query_query_path_explain, references_exports_extra_exports, references_hooks_commit_hook, references_github_and_merge_github_clone_merge, references_add_watch_add_url_ingest [EXTRACTED 1.00]
- **Simulation-Based Optimization Core Triad** — rules_01_indentity_simulation_based_moo, rules_01_indentity_des, rules_03_project_and_structure_integration_principle [INFERRED 0.85]
- **Simulation-Based Optimization Integration: pymoo + SimPy + Thesis Problem** — pymoo_skill, simpy_skill, concept_sbo_integration, concept_three_objectives, concept_elementwise_problem [INFERRED 0.95]
- **Supply Chain Pipeline Mapped to SimPy Constructs** — concept_supply_chain_pipeline, concept_des_process, concept_des_resource, concept_des_event, concept_des_monitoring [INFERRED 0.85]
- **Pareto Analysis Workflow: NSGA-II → Pareto Front → MCDM → PCP** — concept_nsga2, concept_pareto_front, concept_mcdm, concept_pcp_visualization [INFERRED 0.85]

## Communities (60 total, 10 thin omitted)

### Community 0 - "Thesis Project & DES Concepts"
Cohesion: 0.22
Nodes (9): Thesis Project CLAUDE.md, SimPy Event System, SimPy Process (Generator), SimPy Process Interaction Patterns, Site Assembly Precedence Constraints, Steel Gridshell Supply Chain Pipeline, Mathematical Formulation PDF, SimPy Events Reference (+1 more)

### Community 1 - "Research Workflow & Rules"
Cohesion: 0.20
Nodes (10): Compare Optimization Methods Command, Optimize Command, Write Simulation Command, Citation Policy, Discrete-Event Simulation (DES), Identity and Core Behavior, Mixed-Integer Linear Programming (MILP), MOEA/D (+2 more)

### Community 2 - "Resource Monitoring Layer"
Cohesion: 0.12
Nodes (28): augmecon_rho(), build_payoff_table(), _clear_epsilon_block(), epsilon_grid(), pareto_filter(), pareto_front(), PayoffTable, Any (+20 more)

### Community 3 - "SimPy Container & Environment"
Cohesion: 0.06
Nodes (47): load_structure_data(), Path, Load and parse a gridshell structure data file into sets and parameters required, Parse a gridshell structure .xlsx file and return a StructureData object.      P, Check all structural invariants stated in formulation/main.tex Section 1.7     (, Parsed structural data for one gridshell project.      Every field maps to a set, StructureData, _validate() (+39 more)

### Community 4 - "SimPy Simulation Template"
Cohesion: 0.12
Nodes (27): analytic_lower_bound(), analytic_lower_bound_f1(), analytic_lower_bound_f2(), bound_report(), f2_granularity(), min_assembly_days(), n_instances(), print_bound_report() (+19 more)

### Community 5 - "pymoo Problem Definition"
Cohesion: 0.15
Nodes (12): ElementwiseProblem, ConstrainedProblem, MyBiObjectiveProblem, Custom problem definition example using pymoo.  This script demonstrates how t, Solve custom constrained problem., Custom bi-objective optimization problem.      Minimize:         f1(x) = x1^2, Evaluate objectives for a single solution., Custom constrained bi-objective problem.      Minimize:         f1(x) = x1 (+4 more)

### Community 6 - "Graphify Pipeline & Extraction"
Cohesion: 0.14
Nodes (14): Graphify Knowledge Graph Integration, Add URL and Watch Folder, Extra Exports (Wiki, Neo4j, SVG, GraphML, MCP), Confidence Score Rubric, Extraction Subagent Prompt Specification, Node ID Format Convention, GitHub Clone and Cross-Repo Merge, Git Commit Hook and CLAUDE.md Integration (+6 more)

### Community 7 - "Multi-Criteria Decision Making"
Cohesion: 0.20
Nodes (13): apply_pseudo_weights(), compare_different_preferences(), find_extreme_solutions(), main(), Multi-criteria decision making example using pymoo.  This script demonstrates, Find extreme solutions (best in each objective)., Main execution function., Run optimization to obtain Pareto front. (+5 more)

### Community 8 - "Many-Objective Optimization"
Cohesion: 0.50
Nodes (3): Many-objective optimization example using pymoo.  This script demonstrates man, Run many-objective optimization example., run_many_objective_optimization()

### Community 9 - "Multi-Objective Optimization"
Cohesion: 0.50
Nodes (3): Multi-objective optimization example using pymoo.  This script demonstrates mu, Run multi-objective optimization example., run_multi_objective_optimization()

### Community 10 - "Single-Objective Baseline"
Cohesion: 0.50
Nodes (3): Single-objective optimization example using pymoo.  This script demonstrates b, Run single-objective optimization example., run_single_objective_optimization()

### Community 11 - "Graphify Incremental Update"
Cohesion: 1.00
Nodes (3): build_merge() Graph Merge Function, Graphify Incremental Graph Update, Graphify Incremental Update Reference

### Community 13 - "Community 13"
Cohesion: 0.04
Nodes (47): Genetic Operators (SBX, PM, OX), Binary GA:, Bitflip Mutation, Bounce Back Repair, Crossover Operators, Custom Mutation, Custom Repair, Custom Sampling (+39 more)

### Community 14 - "Community 14"
Cohesion: 0.05
Nodes (42): DTLZ Benchmark Suite, ZDT Benchmark Suite, Ackley Function, BNH (Binh and Korn), Constrained Multi-Objective Problems, Custom Problem Definition, DAS-CMOP, DF Test Suite (+34 more)

### Community 15 - "Community 15"
Cohesion: 0.06
Nodes (35): Additional Notes, Algorithm Selection Guide, Benchmark Problems, Best practices:, Common issues and solutions:, Constrained Problems, Core Concepts, Genetic Operator Customization (+27 more)

### Community 16 - "Community 16"
Cohesion: 0.08
Nodes (19): Objective, SolverFactory, GridshellMILP, SolverResults, Activate one objective, deactivate the other, and solve.          Constraint a, Earliest and latest feasible assembly day for instance (m, k).          Derive, Fix x[m,k,t] = 0 outside each instance's precedence time window.          Opti, Add redundant-but-valid cuts that hand the LP relaxation the         combinator (+11 more)

### Community 17 - "Community 17"
Cohesion: 0.06
Nodes (33): 1. Diet Problem (Classic Linear Programming), 2. Blending Problem (Chemical/Process Engineering), Anti-Patterns (NEVER), Basic Pattern - Simple Linear Model (Concrete), Best Practices, Common Pitfalls and Solutions, Components, Concrete vs. Abstract Models (+25 more)

### Community 18 - "Community 18"
Cohesion: 0.18
Nodes (19): _finish(), load_run_log(), _plot_by_series(), plot_gap_vs_size(), plot_pareto_front(), plot_scaling(), DataFrame, Path (+11 more)

### Community 19 - "Community 19"
Cohesion: 0.14
Nodes (21): append_run_record(), extract_gap(), extract_node_count(), _finite_or_none(), log_record_from_model(), model_size_metrics(), Any, ConcreteModel (+13 more)

### Community 20 - "Community 20"
Cohesion: 0.08
Nodes (25): For /graphify add and --watch, For /graphify query, For the commit hook and native CLAUDE.md integration, For --update and --cluster-only, /graphify, Honesty Rules, Interpreter guard for subcommands, Part A - Structural extraction for code files (+17 more)

### Community 21 - "Community 21"
Cohesion: 0.10
Nodes (19): 1. Pseudo-Weights, 2. Compromise Programming, 3. Interactive Decision Making, Advanced MCDM Techniques, Constraint Handling, Constraint-Handling Algorithms, Constraint Handling Guidelines, Decision Making Context (+11 more)

### Community 22 - "Community 22"
Cohesion: 0.08
Nodes (24): Parallel Coordinate Plot (PCP), 1. Algorithm Comparison, 1. Scatter Plots, 2. Many-objective Analysis, 2. Parallel Coordinate Plots (PCP), 3. Decision Making, 3. Heatmap, 4. Convergence Visualization (+16 more)

### Community 23 - "Community 23"
Cohesion: 0.20
Nodes (9): After writing, Citation policy (inherited, non-negotiable), Citing code — three mechanisms, in this order, Content standard, Formatting, Location — the vault is NOT the repo, Obsidian Vault — Note Writing Rules, Required frontmatter (+1 more)

### Community 24 - "Community 24"
Cohesion: 0.22
Nodes (9): SimPy Resource Types, Inventory Volume Caps and Holding Costs, 1. Feasibility First (Default), 2. Penalty Methods, 3. Constraint as Objective, 4. Epsilon-Constraint Handling, 5. Repair Operators, Constraint Handling Techniques (+1 more)

### Community 27 - "Community 27"
Cohesion: 0.24
Nodes (14): ndarray, _build_incidence(), generate_dummy_dataset(), generate_scaled_dummy_dataset(), DataFrame, Path, Generate and validate a synthetic dummy dataset for Phase 2a model verification., Build a binary (n_mod × n_grp) incidence matrix where:       - Each row sums to (+6 more)

### Community 29 - "Community 29"
Cohesion: 0.19
Nodes (12): Fonts and Symbol Types, Formulation Protocol, Index Conventions for This Project, Innovation and Novelty Tagging, Mathematical Formulation Rules, Mathematical Notation Standards, Model Quality Checklist, Scope (+4 more)

### Community 30 - "Community 30"
Cohesion: 0.18
Nodes (11): MOEA/D Algorithm, NSGA-II Algorithm, NSGA-III Algorithm, Algorithm Selection Guidelines, Constrained Optimization, D-NSGA-II, Dynamic Multi-Objective Algorithms, ISRES (Improved SRES) (+3 more)

### Community 31 - "Community 31"
Cohesion: 0.17
Nodes (11): Simulation-Based Multi-Objective Optimization (SB-MOO), Data Folder, Directory Layout, Integration Principle, Jupyter notebooks → notebooks/, Project Root, Project Structure and Organization, Python files → src/ (+3 more)

### Community 32 - "Community 32"
Cohesion: 0.20
Nodes (10): AGE-MOEA, MOEA/D (Multi-Objective Evolutionary Algorithm based on Decomposition), Multi-Objective Optimization Algorithms, NSGA-II (Non-dominated Sorting Genetic Algorithm II), NSGA-III, R-NSGA-II (Reference Point Based NSGA-II), RVEA (Reference Vector guided Evolutionary Algorithm), SMS-EMOA (+2 more)

### Community 33 - "Community 33"
Cohesion: 0.20
Nodes (9): Class Structure, Docstrings, Environment Rule, General Rules, Imports, Naming Conventions, NumPy Docstring Style, Python Code Standards (+1 more)

### Community 34 - "Community 34"
Cohesion: 0.22
Nodes (8): Current Phase, Current To-Do, Decisions Locked In, Do Not Do, Known Issues and Open Questions, Project Overview, Session Log, Thesis Project — Active State

### Community 35 - "Community 35"
Cohesion: 0.15
Nodes (12): 1. Point the pipeline at a dataset, 2. Set / override solver and model parameters, 2b. Check bound quality before trusting a gap, 3. Run one scenario and find its logs, 4. Run a scaling sequence of increasing dimension, 5. Load logs, tabulate, and plot, Bi-objective: use ε-constraint, not weighted sum, Caveat for reporting (applies to every logged run) (+4 more)

### Community 36 - "Community 36"
Cohesion: 0.22
Nodes (9): CMA-ES, Differential Evolution (DE), Genetic Algorithm (GA), MixedVariableGA, Nelder-Mead, Optuna (Mixed-Variable SOO), Particle Swarm Optimization (PSO), Pattern Search (+1 more)

### Community 37 - "Community 37"
Cohesion: 0.25
Nodes (7): Formulate Model Command, Equation Style, File Location, LaTeX Output Standards, main.tex Structure, Package and Command Rules, Table Style

### Community 38 - "Community 38"
Cohesion: 0.24
Nodes (8): ElementwiseProblem Interface, Parallel Evaluation (StarmapParallelization), Simulation-Based Optimization Integration, Joblib Interface, Notes, Pymoo Parallelization Reference, Starmap Interface (Threads or Processes), When to Use

### Community 39 - "Community 39"
Cohesion: 0.25
Nodes (7): graphify reference: extra exports and benchmark, Step 6b - Wiki (only if --wiki flag), Step 7 - Neo4j export (only if --neo4j or --neo4j-push flag), Step 7b - SVG export (only if --svg flag), Step 7c - GraphML export (only if --graphml flag), Step 7d - MCP server (only if --mcp flag), Step 8 - Token reduction benchmark (only if total_words > 5000)

### Community 40 - "Community 40"
Cohesion: 0.25
Nodes (8): Before Any Formulation or Implementation, Behavioral Protocol, Communication Style and Intellectual Honesty, During Formulation, Explanations, Innovation Requirement, Precision and Rigor, Novelty Tagging Labels (STANDARD/NOVEL CANDIDATE/ASSUMPTION/OPEN QUESTION)

### Community 41 - "Community 41"
Cohesion: 0.33
Nodes (6): SimPy Monitoring Patterns, Multi-Criteria Decision Making, Pareto Front, Three Objectives: Cost, Time, CO2, Pymoo Constraints and MCDM Reference, SimPy Monitoring Reference

### Community 42 - "Community 42"
Cohesion: 0.40
Nodes (4): Hook-Based Usage, Installation Verification, Meta Commands (always use rtk directly), RTK - Rust Token Killer

### Community 43 - "Community 43"
Cohesion: 0.50
Nodes (4): Algorithms and Solvers, Application Domain, Domain Expertise, Optimization

### Community 44 - "Community 44"
Cohesion: 0.50
Nodes (3): graphify, graphify, My Core Instructions

### Community 45 - "Community 45"
Cohesion: 0.50
Nodes (3): For /graphify add, For --watch, graphify reference: add a URL and watch a folder

### Community 46 - "Community 46"
Cohesion: 0.50
Nodes (3): For git commit hook, For native CLAUDE.md integration, graphify reference: commit hook and native CLAUDE.md integration

### Community 47 - "Community 47"
Cohesion: 0.50
Nodes (3): For /graphify explain, For /graphify path, graphify reference: query, path, explain

### Community 48 - "Community 48"
Cohesion: 0.50
Nodes (3): For --cluster-only, For --update (incremental re-extraction), graphify reference: incremental update and cluster-only

## Knowledge Gaps
- **309 isolated node(s):** `Path`, `ConcreteModel`, `My Core Instructions`, `graphify`, `Meta Commands (always use rtk directly)` (+304 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **10 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Pymoo Genetic Operators Reference` connect `Community 13` to `Community 38`?**
  _High betweenness centrality (0.038) - this node is a cross-community bridge._
- **Why does `Pymoo Test Problems Reference` connect `Community 14` to `Community 38`?**
  _High betweenness centrality (0.034) - this node is a cross-community bridge._
- **Why does `Pymoo - Multi-Objective Optimization in Python` connect `Community 15` to `Community 38`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **Are the 7 inferred relationships involving `GridshellMILP` (e.g. with `PayoffTable` and `Any`) actually correct?**
  _`GridshellMILP` has 7 INFERRED edges - model-reasoned connections that need verification._
- **Are the 18 inferred relationships involving `ModelParameters` (e.g. with `Objective` and `SolverFactory`) actually correct?**
  _`ModelParameters` has 18 INFERRED edges - model-reasoned connections that need verification._
- **Are the 18 inferred relationships involving `StructureData` (e.g. with `Objective` and `SolverFactory`) actually correct?**
  _`StructureData` has 18 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Custom problem definition example using pymoo.  This script demonstrates how t`, `Custom bi-objective optimization problem.      Minimize:         f1(x) = x1^2`, `Evaluate objectives for a single solution.` to the rest of the system?**
  _423 weakly-connected nodes found - possible documentation gaps or missing edges._