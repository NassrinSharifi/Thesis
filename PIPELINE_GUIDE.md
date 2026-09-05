# Exact-Solver Pipeline — Usage Guide

Step-by-step instructions for running the Pyomo/CBC verification and
scaling pipeline. Everything is driven from
`notebooks/01_pyomo_verification.ipynb`; all reusable logic lives in `src/`.

Environment: the `MS_Thesis` conda env (Python 3.11, pyomo, pandas,
openpyxl, matplotlib, tqdm). CBC must be on PATH.
Install any newly listed packages with `pip install -r requirements.txt`
inside that env (never create a new env).

---

## 1. Point the pipeline at a dataset

All datasets (real or dummy) share one Excel schema — two sheets:
`Steel Plates` and `Modules (for a half)` (see `src/data_loader.py`).

In the notebook's **run-configuration cell** (Cell 2b), set:

```python
DATA_PATH = DATA_DIR / 'dummy_structure_data.xlsx'   # any same-schema file
```

That is the only change needed. `DATASET_ID` (used in the logs) is derived
from the filename; every index set (M, P, L, K), every structural parameter,
and T_max are derived from the file — nothing is hardcoded. In particular
the slice set is `K = {1..N_m}` where N_m is read from the
"Total number in structure" column.

To create a new dummy dataset of arbitrary size:

```python
from src.dummy_data import generate_scaled_dummy_dataset
generate_scaled_dummy_dataset(
    'data/dummy_scale_M10_P14_L4.xlsx',
    n_modules=10, n_groups=14, n_levels=4,   # n_m=2 slices by default
    seed=42,
)
```

Feasibility rules (checked with clear errors): `n_groups >= 4`,
`n_groups <= 4*n_modules`, `n_levels <= n_modules`.

## 2. Set / override solver and model parameters

Precedence everywhere: **manual override > derived > default**.

- **Model parameters** — pass a dict in the run-configuration cell:

  ```python
  PARAM_OVERRIDES = {'L_A': 1, 'W_bar': 6, 'T_max': 40}
  ```

  Unknown names raise `KeyError` (typos cannot silently fall back).
  If you override a T_max input (kappa, L_bar, e_fac, W_bar, e_site,
  C_bar, L_A, L_B) without overriding `T_max` itself, T_max is
  re-derived from the overridden inputs automatically.

- **Solver stopping criteria** — session-wide:

  ```python
  SETTINGS = make_solver_settings({'time_limit_s': 120, 'mip_gap': 0.01})
  ```

  Defaults (`src/model_config.py::SolverSettings`): `mip_gap=0.0`
  (proven optimum) and `time_limit_s=600`. `None` disables a criterion.

- **Per run** — any single call can override the session settings:

  ```python
  solve_and_log(gm, objective='F1', ..., time_limit_s=30, mip_gap=0.05)
  ```

- **Formulation variant** — `GridshellMILP` takes a `tighten` flag
  (default `True`, the MOD-11 strengthened formulation):

  ```python
  gm_fast = GridshellMILP(sd, params)                  # strengthened
  gm_base = GridshellMILP(sd, params, tighten=False)   # pre-MOD-11 baseline
  ```

  Both have the same optimum; `tighten=False` exists only so the scaling
  study can measure the strengthening's effect. Use the default for all
  real work — on a 3-module instance the baseline failed to prove F1
  optimality in 300 s while the strengthened model proved it in 11.8 s.

## 2b. Check bound quality before trusting a gap

A solver's gap is measured against *its own* LP bound. If that bound is
weak the gap overstates the distance from optimality, and more time will
not close it. Before concluding "this instance is too hard", run the
bound diagnosis (notebook Cell 9b, or standalone):

```python
from src.bounds import (analytic_lower_bound, root_lp_bound,
                        bound_report, print_bound_report)

alb = analytic_lower_bound('F1', sd, params)      # valid for ANY solution
lp  = root_lp_bound(gm, 'F1', solver='cbc')       # where B&B starts
print_bound_report('F1', bound_report('F1', sd, params,
                   incumbent=sch.f1,
                   solver_bound=rec['obj_lower_bound'], lp_bound=lp))
```

`true gap <= (incumbent - analytic_lb)/incumbent` is an honest ceiling on
suboptimality. The report's `artifact_share` is the fraction of the
solver-reported gap that is relaxation weakness rather than distance from
optimality. A high share means the run was already near-optimal and could
not prove it — a formulation problem, not a hardness result.

## 3. Run one scenario and find its logs

Run the notebook top-to-bottom (Cells 0–2b, 3–5 build; Cell 6 solves F1;
Cell 8 solves F2; Cell 9b diagnoses the bounds; Cell 10 runs the scaling
sweep). Every solver call goes through `src.run_logger.solve_and_log` or
`log_record_from_model`, which **appends one JSON record** to:

```
results/experiment_log.jsonl
```

Each record contains: run id, timestamp, dataset id, scenario tag,
objective mode, solver name, solver status,
termination condition, `proven_optimal` flag, wall-clock time, the time
limit and gap tolerance used, objective bounds and final MIP gap (when the
solver reports them), node count, the `tighten` variant, the analytic
lower bound and `true_gap_vs_analytic`, as-solved model size
(total/binary/integer/continuous variables, variables fixed by the
precedence windows, constraints, active objectives), instance dimensions
(|M|, |P|, |L|, |K|, T_max), objective values (F1, model F2, derived F2),
and the physically-derived stage spans. The file is append-only — runs from
different sessions accumulate and are never overwritten.

Note on solvers: CBC is the only exact solver in this pipeline. GLPK was
removed — it is materially weaker on this model, and a cross-check whose
equality assertion is only valid when *both* runs prove optimality was
not earning its runtime. Correctness is instead established by
`src.verification.verify_all` (26 independent constraint checks
re-derived from raw variable values) plus the analytic bounds in
`src/bounds.py`, which do not depend on any second solver.

## 4. Run a scaling sequence of increasing dimension

Cell 10 does this end-to-end. Edit the configuration block at the top:

```python
SCALING_SCENARIOS    = [{'n_modules': 2, 'n_groups': 4, 'n_levels': 2}, ...]
SCALING_TIME_LIMIT_S = 600     # bounded budget per run
SCALING_MIP_GAP      = 0.0     # demand a proven optimum
SCALING_VARIANTS     = [False, True]   # baseline vs strengthened
```

For each (size, variant, objective) it generates the dataset if absent,
derives parameters, and solves with full logging (tqdm progress bar).
Interrupted sweeps can simply be re-run — the log keeps every completed
record, and `scaling_summary` uses the latest record per
(dataset, solver, objective, tighten).

**Budget design matters.** Use a bounded budget, not a long one. With a
budget so long that every instance above the smallest pins at the limit,
solve time saturates and the curve goes flat exactly where the
interesting behaviour starts. A short budget keeps solve time meaningful
for the instances that finish, and for those that do not, the remaining
gap becomes the response variable. Start the ladder small: the size at
which proven optimality stops being achievable is the result worth
reporting.

## 5. Load logs, tabulate, and plot

Cell 10's last two code cells (also usable standalone):

```python
from src.run_logger import (load_run_log, scaling_summary,
                            plot_scaling, plot_gap_vs_size)

df      = load_run_log('results/experiment_log.jsonl')   # all sessions
summary = scaling_summary(df)                            # one row per combo
sub     = df[df['scenario'].str.startswith('scaling_')]

plot_scaling(sub,     x='n_binary')                      # time vs size
plot_gap_vs_size(sub, x='n_binary')                      # true gap vs size
plot_gap_vs_size(sub, x='n_binary', gap_col='mip_gap_final')   # reported gap
```

One series per (solver, objective, variant); filled markers are proven
optima, hollow markers are runs cut off by time/gap. `plot_scaling` uses
a log-scaled time axis. `plot_gap_vs_size` defaults to the gap against
the analytic bound; plotting it beside `mip_gap_final` shows how much of
the reported gap is a relaxation artifact. The summary table is also
written as a dated CSV snapshot in `results/`.

---

## Caveat for reporting (applies to every logged run)

A large time limit and a loose gap tolerance do **not** guarantee that the
solver reaches a proven optimum within the limit — CBC reports
`optimal` whenever it stops inside the requested gap, and a time-limit hit
returns the best incumbent found so far. Per run, optimality is proven only
when `proven_optimal` is true (termination `optimal` with `mip_gap=0`/None,
or a reported final gap of zero); otherwise treat the objective value as an
incumbent and the solve time as a lower bound on the time a proven optimum
would need. Report `termination_condition`, `mip_gap_final`, and
`proven_optimal` alongside every objective value.

## Why the formulation was strengthened (MOD-11)

Worth knowing before interpreting any older log record. The first
5-hour runs on the smallest dummy instance reported 37.8% (F1) and
80.5% (F2) gaps and looked like evidence that the problem is
intractable. They were not. The incumbents were within 0.51% and 16.1%
of hand-provable bounds; almost the entire reported gap was
LP-relaxation weakness, traced primarily to the aggregated big-M form
of C26, which let the relaxation price roughly one crane-day instead of
the six that precedence forces.

Four optimum-preserving changes followed (`formulation/main.tex`
MOD-11): C26 disaggregated to `x_mkt <= w_t`; inventories declared
continuous (their integrality is implied by the balance equations);
precedence time windows fixing impossible `x_mkt` to zero; and valid
inequalities VI1–VI10. Measured effect on the root LP bound of that
instance: F1 3212.60 → 6750.00, F2 0.00 → 6.50 — both now exactly equal
to the analytic bound.

The methodological lesson for the write-up: time-to-proven-optimality
conflates problem hardness with formulation quality. Report the
strengthened and baseline formulations side by side so the degradation
attributed to problem dimension is measured after formulation quality
has been controlled for.

**Strengthening did not make the problem easy — and that is the useful
result.** Measured on CBC demanding a proven optimum (`mip_gap=0.0`):

| instance | baseline | strengthened |
|---|---|---|
| 3 modules, F1 | not proven in 300 s | **proven in 11.8 s** |
| 3 modules, F2 | proven in 41.1 s | **proven in 20.7 s** |
| 6 modules, F1 | 6784.45 after 5 h, not proven | 6755.92 after 600 s, **still not proven** (within 0.09% of the analytic bound) |
| 6 modules, F2 | 7.75 after 5 h, not proven | 7.75 after 600 s, still not proven |

So the six-module instance yields a better solution in one thirtieth of
the time, but proven optimality still fails. The obstacle has changed
character: it is no longer a bound 52% below the incumbent, it is the
search needed to close the last fraction of a percent over a plateau of
near-cost-equivalent schedules. That is genuine combinatorial
difficulty, visible at six module types against a real structure of 216
— and it is the justification for metaheuristics that survives the
reviewer question "did you tighten your formulation first?".

**Practical consequence — the gap tolerance now actually works.** Under
the baseline formulation a 2% tolerance was unreachable (the reported
gap never fell below 37.8%), so the criterion never fired and the run
consumed its full budget. Same instance, same 2% tolerance, strengthened
formulation:

| | baseline, 2% gap | strengthened, 2% gap |
|---|---|---|
| F1 | 5 h, never terminated | **`optimal` in 10.3 s** (6763.42) |
| F2 | 5 h, never terminated | **`optimal` in 600.6 s** (7.75) |

A gap tolerance is only a meaningful stopping rule once the bound it is
measured against is meaningful. Use `mip_gap=0.0` for the scaling study
(where "solved" must mean solved) and a 1–2% tolerance for everyday runs.

## Bi-objective analysis is out of scope for Phase 2a

The two objectives are solved **separately** in this phase. No
scalarization is performed — no weighted sum, no ε-constraint, no
payoff table, no Pareto front. The exact-solver route to a front was
removed once the scaling study showed that a single objective on an
8-module instance cannot be proven optimal within a practical budget;
enumerating a front out of such solves compounds a cost that is already
not payable.

Approximating the Pareto front belongs to **Phase 2b**, with
metaheuristics (pymoo: NSGA-II and relatives) on the full-scale
instance.

### Sharpening a bound by granularity

`src/bounds.py` provides `f2_granularity()` and `sharpen_bound()`. Every
stage duration is integer-valued at an integer-feasible point, so F2
lies on the lattice generated by the alpha weights — spacing 0.25 under
the defaults. Any valid lower bound may be rounded up to the next
lattice point.

This settles F2 on the dummy instance. The 2% termination certifies
F2 ≥ 0.98 × 7.75 = 7.595, and the only 0.25-lattice point in
[7.595, 7.75] is 7.75. **So F2\* = 7.75 exactly** — the original
five-hour run held the optimum the whole time, and its 80.5% reported
gap was entirely artifact. The 16.1% residual against the analytic bound
is bound looseness, not suboptimality.

`f2_granularity()` returns 0.0 for non-commensurable weights, in which
case `sharpen_bound()` leaves the bound untouched.

## Cost-only (F1) runs and finish times

In a cost-only solve the stage-timing constraint block (C27a–d, C28–C30)
is deactivated (Assumption 9 of `formulation/main.tex`, extended), because
its bookkeeping variables are only pinned when F2 carries weight. Finish
times and durations for such runs are **derived quantities**, computed
post-solve from the physical decisions by
`src.verification.compute_true_spans` and logged as
`f2_derived` / `*_start` / `*_end` / `*_duration`. The model's own F2
expression is reported as NaN in this mode by design. Bi-objective and
F2-only solves keep the full timing block active and are unaffected.
