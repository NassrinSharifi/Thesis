# Graph Report - .  (2026-06-20)

## Corpus Check
- Corpus is ~32,392 words - fits in a single context window. You may not need a graph.

## Summary
- 190 nodes · 232 edges · 13 communities (12 shown, 1 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 18 edges (avg confidence: 0.87)
- Token cost: 0 input · 0 output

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

## God Nodes (most connected - your core abstractions)
1. `ResourceMonitor` - 11 edges
2. `SimulationStats` - 10 edges
3. `Graphify Skill` - 10 edges
4. `Pymoo Skill` - 9 edges
5. `customer_process()` - 8 edges
6. `SimPy Skill` - 8 edges
7. `Identity and Core Behavior` - 7 edges
8. `Thesis Project CLAUDE.md` - 7 edges
9. `MyBiObjectiveProblem` - 6 edges
10. `ConstrainedProblem` - 6 edges

## Surprising Connections (you probably didn't know these)
- `Thesis Project CLAUDE.md` --references--> `Mathematical Formulation PDF`  [EXTRACTED]
  CLAUDE.md → formulation/main.pdf
- `Constraint Handling Techniques` --semantically_similar_to--> `Inventory Volume Caps and Holding Costs`  [INFERRED] [semantically similar]
  .claude/skills/pymoo/references/constraints_mcdm.md → CLAUDE.md
- `SimPy Process Interaction Patterns` --semantically_similar_to--> `Site Assembly Precedence Constraints`  [INFERRED] [semantically similar]
  .claude/skills/simpy/references/process-interaction.md → CLAUDE.md
- `Simulation-Based Optimization Integration` --conceptually_related_to--> `Pymoo Skill`  [INFERRED]
  CLAUDE.md → .claude/skills/pymoo/SKILL.md
- `Simulation-Based Optimization Integration` --conceptually_related_to--> `SimPy Skill`  [INFERRED]
  CLAUDE.md → .claude/skills/simpy/SKILL.md

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Formulation-to-Code Consistency Pipeline** — rules_02_formulation_formulation_protocol, rules_04_python_standards_formulation_linkage, rules_05_latex_standards_latex_output_standards [INFERRED 0.85]
- **Graphify Skill Reference Suite** — skills_graphify_skill_graphify_skill, references_extraction_spec_extraction_subagent_prompt, references_query_query_path_explain, references_exports_extra_exports, references_hooks_commit_hook, references_github_and_merge_github_clone_merge, references_add_watch_add_url_ingest [EXTRACTED 1.00]
- **Simulation-Based Optimization Core Triad** — rules_01_indentity_simulation_based_moo, rules_01_indentity_des, rules_03_project_and_structure_integration_principle [INFERRED 0.85]
- **Simulation-Based Optimization Integration: pymoo + SimPy + Thesis Problem** — pymoo_skill, simpy_skill, concept_sbo_integration, concept_three_objectives, concept_elementwise_problem [INFERRED 0.95]
- **Supply Chain Pipeline Mapped to SimPy Constructs** — concept_supply_chain_pipeline, concept_des_process, concept_des_resource, concept_des_event, concept_des_monitoring [INFERRED 0.85]
- **Pareto Analysis Workflow: NSGA-II → Pareto Front → MCDM → PCP** — concept_nsga2, concept_pareto_front, concept_mcdm, concept_pcp_visualization [INFERRED 0.85]

## Communities (13 total, 1 thin omitted)

### Community 0 - "Thesis Project & DES Concepts"
Cohesion: 0.07
Nodes (38): Thesis Project CLAUDE.md, Constraint Handling Techniques, SimPy Environment, SimPy Event System, SimPy Monitoring Patterns, SimPy Process (Generator), SimPy Process Interaction Patterns, SimPy Resource Types (+30 more)

### Community 1 - "Research Workflow & Rules"
Cohesion: 0.09
Nodes (25): Compare Optimization Methods Command, Formulate Model Command, Optimize Command, Write Simulation Command, Citation Policy, Discrete-Event Simulation (DES), Identity and Core Behavior, Innovation and Novelty Tagging Requirement (+17 more)

### Community 2 - "Resource Monitoring Layer"
Cohesion: 0.12
Nodes (13): Resource, Calculate time-weighted average queue length., Calculate time-weighted average utilization., Calculate average wait time for requests., Get maximum queue length observed., Print detailed statistics report., Monitor resource usage with detailed statistics tracking.      Tracks:     -, Export monitoring data to CSV file.          Args:             filename: Outp (+5 more)

### Community 3 - "SimPy Container & Environment"
Cohesion: 0.11
Nodes (14): Container, Environment, ContainerMonitor, example_process(), MultiResourceMonitor, Monitor multiple resources simultaneously., Initialize multi-resource monitor.          Args:             env: SimPy envi, Generate reports for all monitored resources. (+6 more)

### Community 4 - "SimPy Simulation Template"
Cohesion: 0.15
Nodes (12): customer_generator(), customer_process(), main(), Generate customers arriving at random intervals.      Args:         env: SimP, Run the simulation with given configuration.      Args:         config: Simul, Configuration parameters for the simulation., Main function to run the simulation., Collect and report simulation statistics. (+4 more)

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

## Knowledge Gaps
- **26 isolated node(s):** `Container`, `Graphify Knowledge Graph Integration`, `Compare Optimization Methods Command`, `Write Simulation Command`, `Mixed-Integer Linear Programming (MILP)` (+21 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **1 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `ResourceMonitor` connect `Resource Monitoring Layer` to `SimPy Container & Environment`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
- **What connects `Custom problem definition example using pymoo.  This script demonstrates how t`, `Custom bi-objective optimization problem.      Minimize:         f1(x) = x1^2`, `Evaluate objectives for a single solution.` to the rest of the system?**
  _74 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Thesis Project & DES Concepts` be split into smaller, more focused modules?**
  _Cohesion score 0.07254623044096728 - nodes in this community are weakly interconnected._
- **Should `Research Workflow & Rules` be split into smaller, more focused modules?**
  _Cohesion score 0.09333333333333334 - nodes in this community are weakly interconnected._
- **Should `Resource Monitoring Layer` be split into smaller, more focused modules?**
  _Cohesion score 0.11857707509881422 - nodes in this community are weakly interconnected._
- **Should `SimPy Container & Environment` be split into smaller, more focused modules?**
  _Cohesion score 0.11428571428571428 - nodes in this community are weakly interconnected._
- **Should `SimPy Simulation Template` be split into smaller, more focused modules?**
  _Cohesion score 0.14761904761904762 - nodes in this community are weakly interconnected._