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

Before building the full simulation-based optimization, the
formulation must be verified using:
- A synthetic dummy dataset with the same structural shape as
  the real data but small enough for exact solvers to handle
- Pyomo as the modeling language
- Exact solvers (CBC or GLPK first)
- All objectives solved separately as single-objective problems
  first, then as a weighted-sum to inspect trade-offs.

Phase 2b (SimPy discrete-event simulation + pymoo metaheuristics
on real data) begins only after the Pyomo model is verified and
results are physically meaningful.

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
- Generate synthetic dummy dataset with same structural shape as
  real data (small: ~10 module types, ~20-30 group types, T_max ~50 days)
- Implement full Pyomo model from formulation/main.tex: sets,
  parameters, decision variables, all constraints, both objectives
- Solve each objective independently as single-objective first
- Verify results are physically meaningful (no constraint violations,
  precedence respected, inventory balances correct)
- Run weighted-sum multi-objective and inspect trade-off behavior
- Document any gap found between the LaTeX formulation and the
  Pyomo implementation

## Do Not Do
- Do not use real project data yet — dummy data only in this phase
- Do not build SimPy simulation yet — that is Phase 2b
- Do not use pymoo or any metaheuristic in this phase — exact
  solvers only (CBC, GLPK)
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
dummy data before proceeding to full simulation and metaheuristics.
Added pyomo skill to project.