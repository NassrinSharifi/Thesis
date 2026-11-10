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
Phase 3 — Constraint Programming with OR-Tools CP-SAT

Goal: solve the real 216-module case study to a usable schedule in
practical time using ortools.sat.python.cp_model. This is NOT a
benchmark of the MILP — it is a candidate solution method in its own
right. If it succeeds at full scale, Phase 2b (pymoo metaheuristics)
becomes unnecessary.

- Formulation: formulation/CP-formulation.tex + .pdf (12 pages),
  revision 2, 2026-11-09. ONE model only: tight per-day effort, no solve
  modes or switches other than the sequential-slice parameter.
- Status: D1-D12 resolved by the user. Implemented and running at full
  scale. Case-study capacities in data/cp_parameters.json are still
  PLACEHOLDERS until the user supplies real values.
- Code location: src-cpsat/, kept separate from src/. Run from
  notebooks/02_cpsat_case_study.ipynb. ortools 9.15 is installed in
  MS_Thesis. Results go to results/cpsat/.
- Survey of the OR-Tools option space (interfaces, CP-SAT API facts,
  risks) lives in the vault: "20 Model/CP (OR-Tools)/OR-Tools.md".

### Phase 2a (complete) — Model Verification via Pyomo + Exact Solvers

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

## Phase 3 Decisions Locked In (CP model only)

These govern formulation/CP-formulation.tex. They do NOT apply to
main.tex or src/.

**Representation**
- Per-instance integer event days. Time in each store is a
  variable-length interval between two events, which also states the
  precedence. No per-day or per-type inventory variables exist
- Storage capacity and worker/line capacity are add_cumulative. Per-day
  hiring uses a fixed one-day pseudo-task consuming unhired capacity
- Day booleans exist only for trucks (minimum load needs them)
- Plates: one cut day per requirement (a, p), plus cutting campaigns
  per group (at most D_p). Replaces q, z, sigma and I^pl. A setup is an
  idle-to-active transition, as in main.tex CS1-CS3

**Effort and costs**
- Tight per-day effort only; the banking pool is removed. CP results
  are therefore not comparable with Phase 2a
- Welders paid only for days with module welding; each module is welded
  within one day [ASSUMPTION]
- Crane charged on the whole site duration (no crane-day indicator)
- Factory finished-module buffer has capacity Q_fm and no holding cost

**Precedence**
- Level-complete only: the data has no module support relation
- delta_level (between levels) and delta_slice (between slices) are
  separate parameters. sequential_slices switches concurrent assembly

**Numerics**
- micro-EUR, cm^3, milli-person-days, weights in 1/100
- Item volumes rounded up for capacities and holding, down for minimum
  truck loads; capacities down, minimum loads up. The integer model is
  a restriction, so every returned schedule is genuinely feasible

**Removed at the user's request**
- Redundant globals, time windows TW-a/TW-b, the generic predecessor
  relation, the verification plan, derivation of T_max and capacities

**Solving**
- Anchor: earliest cut on day 1. Separate solves, then a front walk in
  F2 steps of gcd(alpha). F1 runs to a relative gap (default 0.5%), F2
  to its own gap (default 0, a proof)
- A constructive schedule (cp_warmstart.py) is required at full scale:
  CP-SAT alone found no first schedule in 300 s. Presolve takes about
  40 s at full scale, so per-solve limits must allow for it

## Current To-Do
Phase 3: user to replace the case_study placeholders in
data/cp_parameters.json with real values, then rerun. Open weakness: at
full scale F2 and the F1 lower bound are far from closed (see Session Log).

Phase 2a is complete. All of the following are done and evidenced in
results/experiment_log.jsonl (110 runs) and report/phase2a_report.tex:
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
- Do not build any simulation layer — this is a pure mathematical
  programming study. No DES, no SimPy, at any phase
- Do not model glass panels
- Do not hardcode L_A, L_B, working-day length, T_max, delta, the
  effort regime, or objective weights — all must remain parameters
- Do not silently skip a constraint — if something is hard to express,
  flag it explicitly

**Phase 3 (CP) specifically**
- Do not modify src/, formulation/main.tex, or the Phase 2a results.
  CP code goes in src-cpsat/ only
- Do not import from src/ into src-cpsat/ except read-only data
  loading and the verification/bounds helpers
- Do not present CP results as comparable to Phase 2a: the effort
  regime differs
- Do not report case_study results as real until placeholders are
  replaced
- Do not call CpSolver.status_name() (raises TypeError in 9.15), and
  always set num_workers explicitly (default 0 uses every core, while
  the Phase 2a CBC runs were serial)

**Phase 2a (closed, historical)**
- Phase 2a used dummy data only, CBC only, no metaheuristics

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
2026-11-02: Phase 3 opened — constraint programming with OR-Tools
CP-SAT, aimed directly at the 216-module case study rather than at
benchmarking. Eight structural decisions taken with the user (hybrid
chain+channelling representation, tight effort regime by default with
a pool switch, aggregate plate layer, aggregate truck volume, generic
precedence relation, separate solves plus a lattice-exact
epsilon-constraint front, fixed-precision integer arithmetic in
micro-EUR/cm^3/milli-person-days, time anchoring and slice labelling as
the only symmetry breaks). Wrote formulation/CP-formulation.tex (21 pp,
compiled) with 12 open decisions for review. Findings worth recording:
(a) F1 is ~99.9% structurally fixed on the dummy data, so CBC's
"plateau" was a nearly flat objective rather than a hard landscape;
(b) main.tex Assumption 3's effort pool is not mild at real scale —
27 vs 48 minimum site days — and changes the optimum even on dummy
data; (c) derive_t_max() returns an infeasible horizon under the tight
regime; (d) all six stage endpoints become exact min/max equalities in
CP, which removes Assumption 9 and the MOD-10 zeta machinery and is
why a single CP model replaces the MILP's solve modes. No code written.
2026-11-09: User reviewed the CP formulation and resolved D1-D12.
Rewrote it (12 pp): tight effort only, interval-based inventories,
campaign-based setups, no redundant globals or time windows. Installed
ortools 9.15 (user permission). Implemented src-cpsat/. Up to 6 module
types both objectives are proven in about a minute; at 14 types F2 is
proven and F1 stops at a 7% gap after 60 s. M3 optimum 4605.20 vs CBC 4105.20; the 500
difference is exactly the crew-day change (4 tight vs 2 pool). First
full-scale run (216 modules, placeholder capacities, 8 workers, about
15 min): cost 167,733 EUR against a solver lower bound of 125,675
(25% gap); weighted duration 73.0 days against a solver bound of 25.5.
No optimality proofs at full scale.
