# Thesis Project — Active State

## Project Overview
Bi-objective optimization of the construction
process of prefabricated steel gridshells.

Supply chain pipeline:
Factory production lines (steel plate cutting)
→ Factory inventory (cut steel plates)
→ Module assembly (same factory)
→ Truck transport module from factory to warehouse
→ Truck transport module from warehouse to construction site
→ On-site assembly of gridshell structure modules

Structure: 2 symmetrical half-slices (k ∈ {1,2}), 216 module types
(M0–M215), 4 edges per module (A,B,C,D), plate group types p-0 to
p-237 for manufacturing classification.

Objectives: minimize total cost (C), total weighted duration (T),

Nature: deterministic in current phase. Stochastic extensions
planned later — do not introduce probability distributions yet.

## Current Phase
Phase 2a — Mathematical Model Verification via Pyomo + Exact Solvers

The mathematical formulation (Phase 1) is complete and available at:
formulation/main.tex

Before scaling to the full-size instance, the
formulation must be verified using:
- A synthetic dummy dataset with the same structural shape as
  the real data but small enough for exact solvers to handle
- Pyomo as the modeling language
- CBC as the exact solver (GLPK removed: materially weaker on this
  model and not earning its runtime)
- All objectives solved separately as single-objective problems.
  No scalarization in this phase — the Pareto front belongs to
  Phase 2b, via metaheuristics.

Phase 2b (scaling to the real 216-module structure, using pymoo
metaheuristics or other solution methods from the MILP literature)
begins only after the Pyomo model is verified and results are
physically meaningful. This project is a pure mathematical
programming study — no simulation layer is planned at any phase.

## Decisions Locked In

**Structure & indexing**
- k ∈ {1,2}; (m,k) tracked explicitly for site assembly/precedence;
  factory production and inventories aggregated by type m only
- Production decision variable indexed by group type p, not raw
  plate instance

**Resource/effort modeling**
- Regime: work-conserving resource-day effort pool (both welding
  and on-site assembly)
- Effort parameters are person-day equivalents of true hour-level
  work; working-day length is an explicit parameter (not hardcoded)
- Optimization model stays at daily resolution — no hour-level
  modeling inside the MILP
- Plates withdrawn from inventory at module completion time
  [ASSUMPTION]
- No precedence among modules at the factory; only site has
  precedence

**Inventories**
- Holding cost: per m³ per day, all three inventories (factory,
  warehouse, site)
- All inventories start at zero; hard volume caps on end-of-day
  inventory; evaluated on end-of-day basis

**Transportation**
- L_A = L_B = 0 (same-day availability), both kept as adjustable
  parameters, not hardcoded
- Aggregate-volume (divisible) truck loading; minimum load per
  truck required
- Separate truck fleets per path; no direct factory→site shipping

**Site & precedence**
- Site start day is an endogenous decision variable
- Slice 2 cannot start until slice 1 fully completes (current
  assumption — flagged for future relaxation)
- Intra-slice precedence via generic predecessor relation parameter
  (not hardcoded index logic)
- Daily module demand is endogenous — no separate exogenous demand
  parameter
- Crane: cost driver only, no throughput cap

**Objectives**
- Objective 2 (time): weighted sum of factory duration + warehouse
  duration + on-site duration (largest weight on on-site), inclusive
  day counting; weights are explicit parameters
- Both objectives stay separate for Pareto analysis in Phase 2b

**Scope**
- Glass panels: explicitly out of scope
- T_max: conservative upper bound, computed and exposed as a
  parameter; no hard contractual deadline
- All durations, capacities, and precedence relations kept as
  parameters, not hardcoded

## Current To-Do
Phase 2a is complete. All of the following are done and evidenced in
results/experiment_log.jsonl (47 runs) and report/phase2a_report.tex:
- Synthetic dummy datasets generated at nine sizes (M2 to M14)
- Full Pyomo model implemented from formulation/main.tex and verified
  by 26 independent constraint checks (src/verification.py)
- Each objective solved independently; results physically meaningful
- Formulation strengthened (MOD-11) and measured against the baseline
- Scaling study established the exactness frontier and the case for
  metaheuristics

Next: begin Phase 2b — scaling to the real 216-module structure with
pymoo metaheuristics, including Pareto-front approximation.

## Do Not Do
- Do not use real project data yet — dummy data only in this phase
- Do not build any simulation layer — this is a pure MILP study.
  No DES, no SimPy, at any phase
- Do not use pymoo or any metaheuristic in this phase — exact
  solver only (CBC). Metaheuristics belong to Phase 2b
- Do not model glass panels
- Do not hardcode L_A, L_B, working-day length, T_max, or objective
  weights — all must remain parameters
- Do not silently skip a constraint from main.tex — if something is
  difficult to implement in Pyomo, flag it explicitly

## Known Issues and Open Questions
- Future: relax slice-sequential constraint to allow concurrent
  slice assembly
- Future: stochastic durations and dynamic resource allocation
- Future: glass panel facade process (out of scope now)

## Session Log
2026-06-20: Completed Phase 1 (mathematical formulation). Resolved
all blocking clarifying questions. Finalized data structure. LaTeX
model saved to formulation/main.tex.
2026-06-29: Starting Phase 2a. Pyomo + exact solver verification on
dummy data before scaling to the full-size instance.
Added pyomo skill to project.
2026-08-17: Scope narrowed to pure mathematical programming. All
simulation/DES/SimPy material removed from the project (simpy skill,
write-simulation command, main.tex simulation-consistency subsection
and its DES-dependent novelty claim, simulation clauses in the rules).
Phase 2b redefined as scaling to the real 216-module structure with
pymoo or other MILP solution methods. pymoo retained.
2026-08-23: Phase 2a closed. Budget-sensitivity runs (600 s vs 1200 s)
and a precedence-depth test completed; 47 runs logged. Key result: on
the 8-module instance the tightened model's LP bound equals the
analytic bound exactly, yet optimality cannot be proven, and doubling
the budget changes the outcome by nothing — the case for metaheuristics.
All Pareto/scalarization material (weighted sum and AUGMECON) removed
from code, results, formulation and documentation: src/epsilon_constraint.py
deleted, GridshellMILP.weighted_sum_solve and run_logger.plot_pareto_front
removed, 26 log records stripped (backup in scratchpad), main.tex
"Bi-Objective Solution Method" section removed. Front approximation is
now a Phase 2b task only.