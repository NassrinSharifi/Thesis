"""
Structured, appendable experiment logging for exact-solver runs.

Every solver run is captured as one JSON object appended to a JSON Lines
file (one record per line). JSONL is append-safe across sessions —
records from many runs accumulate and are never overwritten — and loads
directly into a pandas DataFrame for tabulation and for the solve-time
vs problem-size scaling plot that motivates the Phase 2b move to
metaheuristics.

Logged per run (Task-5 contract):
    dataset/scenario id, timestamp, wall-clock solve time, solver name,
    solver status + termination condition, final MIP gap (when the
    solver reports bounds), the time limit and gap tolerance used,
    as-solved model size (variables split by domain, constraints,
    active objectives), objective values (model and derived), stage
    spans, and the structural dimensions of the instance.

Model size is counted over *active* components only, so a cost-only
solve (timing block deactivated, see
GridshellMILP._apply_objective_mode) reports the size of the model the
solver actually saw — required for an honest scaling study.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Standard library
# ---------------------------------------------------------------------------
import json
import math
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Third-party
# ---------------------------------------------------------------------------
import pandas as pd
import pyomo.environ as pyo
try:
    from pyomo.core.expr.visitor import identify_variables
except ImportError:   # layout differs across Pyomo 6.x minor versions
    from pyomo.core.expr import identify_variables

# ---------------------------------------------------------------------------
# Local
# ---------------------------------------------------------------------------
from src.model_config import DEFAULT_SOLVER_SETTINGS
from src.bounds import analytic_lower_bound, relative_gap
from src.verification import (
    extract_schedule,
    compute_true_spans,
    weighted_duration,
)


# ---------------------------------------------------------------------------
# Model size metrics
# ---------------------------------------------------------------------------

def model_size_metrics(model: pyo.ConcreteModel) -> dict[str, int]:
    """
    Count the as-solved model size over *active* components only.

    Variables are collected from the expressions of active constraints
    and active objectives, so declared-but-unreferenced variables (e.g.
    the deactivated timing block in a cost-only solve) are excluded —
    matching what the LP/MPS writer sends to the solver. Variables
    fixed by preprocessing (the MOD-11 precedence time windows) are
    counted separately under ``n_fixed`` and excluded from the free
    counts, since the writer substitutes their value rather than
    branching on them.

    Parameters
    ----------
    model : pyo.ConcreteModel
        The model in the activation state it was solved in.

    Returns
    -------
    dict of str -> int
        n_variables, n_binary, n_integer, n_continuous, n_fixed,
        n_constraints, n_objectives_active.
    """
    seen: dict[int, Any] = {}
    n_constraints = 0
    for con in model.component_data_objects(pyo.Constraint, active=True):
        n_constraints += 1
        for v in identify_variables(con.body, include_fixed=True):
            seen[id(v)] = v

    n_objectives = 0
    for obj in model.component_data_objects(pyo.Objective, active=True):
        n_objectives += 1
        for v in identify_variables(obj.expr, include_fixed=True):
            seen[id(v)] = v

    n_bin = n_int = n_cont = n_fixed = 0
    for v in seen.values():
        if v.fixed:
            n_fixed += 1
        elif v.is_binary():
            n_bin += 1
        elif v.is_integer():
            n_int += 1
        else:
            n_cont += 1

    return {
        "n_variables": n_bin + n_int + n_cont,
        "n_binary": n_bin,
        "n_integer": n_int,
        "n_continuous": n_cont,
        "n_fixed": n_fixed,
        "n_constraints": n_constraints,
        "n_objectives_active": n_objectives,
    }


# ---------------------------------------------------------------------------
# Solver-result introspection
# ---------------------------------------------------------------------------

def _finite_or_none(value: Any) -> float | None:
    """Return float(value) if it is a finite number, else None."""
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def extract_gap(results: pyo.SolverResults) -> dict[str, float | None]:
    """
    Extract objective bounds and the relative MIP gap at termination.

    CBC populates problem.lower_bound / problem.upper_bound. A solver
    that does not report them yields None for every entry, which is
    logged as missing rather than fabricated — a bound that was never
    reported must never be inferred from the status alone.

    Parameters
    ----------
    results : pyo.SolverResults
        Result object returned by the solve call.

    Returns
    -------
    dict
        {"lower_bound", "upper_bound", "mip_gap_final"} — floats or
        None when unavailable. Gap is relative to |upper_bound|.
    """
    lb = ub = None
    try:
        prob = results.problem[0]
        lb = _finite_or_none(getattr(prob, "lower_bound", None))
        ub = _finite_or_none(getattr(prob, "upper_bound", None))
    except Exception:
        pass

    gap = None
    if lb is not None and ub is not None and abs(ub) > 1e-12:
        gap = abs(ub - lb) / abs(ub)

    return {"lower_bound": lb, "upper_bound": ub, "mip_gap_final": gap}


def _int_or_none(value: Any) -> int | None:
    """Return int(value) when it is a real number, else None."""
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def extract_node_count(results: pyo.SolverResults) -> int | None:
    """
    Branch-and-bound node count, when the solver reports one.

    Nodes explored is a machine-independent measure of search effort
    and complements wall-clock time in the scaling study: it is where
    the combinatorial explosion actually lives, whereas wall time
    multiplies that count by a per-node LP cost that also grows with
    model size. Reporting both separates the two factors.

    CBC reports the tree size through Pyomo as
    ``solver.statistics.branch_and_bound.number_of_bounded_subproblems``
    (parsed from the log's "Enumerated nodes"), **not** as a top-level
    ``solver.number_of_nodes`` attribute. Probing only the flat
    attribute names silently returned None for every CBC run in this
    project's log up to 2026-08-24. The flat names are retained as a
    fallback for interfaces that do set them.

    Parameters
    ----------
    results : pyo.SolverResults
        Result object returned by the solve call.

    Returns
    -------
    int or None
        Nodes explored, or None if the solver did not report it.
    """
    try:
        bb = results.solver.statistics.branch_and_bound
    except (AttributeError, KeyError):
        bb = None
    if bb is not None:
        for attr in ("number_of_bounded_subproblems",
                     "number_of_created_subproblems"):
            nodes = _int_or_none(getattr(bb, attr, None))
            if nodes is not None:
                return nodes

    for attr in ("number_of_nodes", "nodes"):
        nodes = _int_or_none(getattr(results.solver, attr, None))
        if nodes is not None:
            return nodes
    return None


def extract_iteration_count(results: pyo.SolverResults) -> int | None:
    """
    Simplex iteration count, when the solver reports one.

    The per-node cost factor of the (nodes x cost-per-node) product
    that makes up total solve time. Logged alongside the node count so
    that a rise in wall time can be attributed to a larger search tree
    or to more expensive LP relaxations rather than left ambiguous.

    Parameters
    ----------
    results : pyo.SolverResults
        Result object returned by the solve call.

    Returns
    -------
    int or None
        Simplex iterations, or None if the solver did not report it.
    """
    try:
        bx = results.solver.statistics.black_box
    except (AttributeError, KeyError):
        return None
    if bx is None:
        return None
    return _int_or_none(getattr(bx, "number_of_iterations", None))


# ---------------------------------------------------------------------------
# JSONL persistence
# ---------------------------------------------------------------------------

def _sanitize(obj: Any) -> Any:
    """Replace NaN/inf floats with None recursively (strict-JSON safe)."""
    if isinstance(obj, float) and not math.isfinite(obj):
        return None
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize(v) for v in obj]
    return obj


def append_run_record(record: dict[str, Any], log_path: str | Path) -> Path:
    """
    Append one run record to a JSON Lines log file.

    The file is opened in append mode: existing records are never
    overwritten, so results from many sessions accumulate (Task-5
    requirement; consistent with the project's never-overwrite results
    rule — each record carries its own timestamp).

    Parameters
    ----------
    record : dict
        One run record (see solve_and_log).
    log_path : str or Path
        Path to the .jsonl log file; created (with parents) if absent.

    Returns
    -------
    Path
        Absolute path to the log file.
    """
    log_path = Path(log_path).resolve()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(log_path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(_sanitize(record), ensure_ascii=False,
                            allow_nan=False) + "\n")
    return log_path


def load_run_log(log_path: str | Path) -> pd.DataFrame:
    """
    Load an accumulated JSONL run log into a DataFrame.

    Parameters
    ----------
    log_path : str or Path
        Path to the .jsonl file written by append_run_record().

    Returns
    -------
    pd.DataFrame
        One row per solver run; empty DataFrame if the file is absent.
    """
    log_path = Path(log_path)
    if not log_path.exists():
        return pd.DataFrame()
    records = []
    with open(log_path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return pd.DataFrame(records)


# ---------------------------------------------------------------------------
# Solve-and-log orchestration
# ---------------------------------------------------------------------------

def solve_and_log(
    gm,
    objective: str,
    dataset_id: str,
    log_path: str | Path,
    scenario: str | None = None,
    solver: str = "cbc",
    time_limit_s: float | None = DEFAULT_SOLVER_SETTINGS.time_limit_s,
    mip_gap: float | None = DEFAULT_SOLVER_SETTINGS.mip_gap,
    tee: bool = False,
    extra: dict[str, Any] | None = None,
) -> tuple[pyo.SolverResults, dict[str, Any]]:
    """
    Solve a GridshellMILP instance and persist a full run record.

    Wraps GridshellMILP.solve(), measures wall-clock time, captures
    solver status, bounds and final gap, counts the as-solved model
    size, derives stage spans from the physical decisions (valid in
    every solve mode), and appends everything as one JSONL record.

    Parameters
    ----------
    gm : GridshellMILP
        Built model wrapper (src.gridshell_model).
    objective : {"F1", "F2"}
        Solve mode.
    dataset_id : str
        Dataset/scenario identifier (e.g. the data file stem).
    log_path : str or Path
        JSONL log file to append to.
    scenario : str or None, optional
        Free-text run label (e.g. "F1_single", "scaling_F1_tight").
        Defaults to the objective string.
    solver : str, optional
        Pyomo solver name (default "cbc").
    time_limit_s, mip_gap : float or None, optional
        Stopping criteria actually used for this run (logged verbatim).
        Default: model_config.DEFAULT_SOLVER_SETTINGS.
    tee : bool, optional
        Stream solver output (default False).
    extra : dict or None, optional
        Additional fields merged into the record (e.g. sweep metadata).

    Returns
    -------
    (pyo.SolverResults, dict)
        The Pyomo results object and the record that was written.

    Raises
    ------
    ValueError
        If objective is not one of "F1", "F2".
    """
    if objective not in ("F1", "F2"):
        raise ValueError(f"objective must be 'F1' or 'F2', got {objective!r}")

    t0 = time.perf_counter()
    results = gm.solve(objective, solver=solver, tee=tee,
                       time_limit_s=time_limit_s, mip_gap=mip_gap)
    wall = time.perf_counter() - t0

    _, record = log_record_from_model(
        gm, results, wall_time_s=wall,
        dataset_id=dataset_id, scenario=scenario or objective,
        objective_mode=objective, solver=solver,
        time_limit_s=time_limit_s, mip_gap=mip_gap,
        log_path=log_path,
        extra=extra or {},
        _return_pair=True,
    )
    return results, record


def log_record_from_model(
    gm,
    results,
    wall_time_s: float,
    dataset_id: str,
    scenario: str,
    objective_mode: str,
    solver: str,
    time_limit_s: float | None,
    mip_gap: float | None,
    log_path,
    extra: dict[str, Any] | None = None,
    _return_pair: bool = False,
):
    """
    Build and persist a run record for an already-solved model.

    Split out of solve_and_log() so that any solve mode it does not own
    produces records with exactly the same schema and lands in the same
    log.

    The honest-gap accounting adapts to the mode: for a solve whose
    minimised objective is not F1 or F2 alone, the analytic bound is
    taken against F1, since that is what such modes actually minimise.

    Parameters
    ----------
    gm : GridshellMILP
        The solved model wrapper.
    results : pyo.SolverResults
        Result object from the solve.
    wall_time_s : float
        Measured wall-clock solve time.
    dataset_id, scenario : str
        Log identifiers.
    objective_mode : str
        e.g. "F1", "F2".
    solver : str
        Solver name.
    time_limit_s, mip_gap : float or None
        Stopping criteria actually used (logged verbatim).
    log_path : str or Path
        JSONL log file to append to.
    extra : dict or None, optional
        Additional fields merged into the record.
    _return_pair : bool, optional
        Internal: return (None, record) instead of record.

    Returns
    -------
    dict
        The record written (or a (None, record) pair when
        *_return_pair* is set).
    """
    sizes  = model_size_metrics(gm.model)
    bounds = extract_gap(results)

    sch   = extract_schedule(gm.model, gm.sd, gm.params)
    spans = compute_true_spans(sch, gm.sd, gm.params)
    f2_der = weighted_duration(spans, gm.params)

    # Honest gap accounting: the solver's own gap is measured against
    # its LP-based bound, which on a weak formulation can sit far below
    # any bound provable by hand. The analytic bound gives an upper
    # limit on the TRUE distance from optimality.
    bound_obj   = "F2" if objective_mode == "F2" else "F1"
    analytic_lb = analytic_lower_bound(bound_obj, gm.sd, gm.params)
    incumbent   = sch.f2 if bound_obj == "F2" else sch.f1
    true_gap    = relative_gap(incumbent, analytic_lb)

    term = str(results.solver.termination_condition)
    # A run only counts as a proven optimum if the solver reports
    # optimality AND either no gap tolerance was in force or the final
    # gap is numerically zero. "optimal" under a nonzero gap tolerance
    # means optimal-within-gap, not proven.
    proven = (
        term == "optimal"
        and (
            mip_gap in (None, 0.0)
            or (bounds["mip_gap_final"] is not None
                and bounds["mip_gap_final"] <= 1e-9)
        )
    )

    record: dict[str, Any] = {
        "run_id": f"{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:8]}",
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "dataset_id": dataset_id,
        "scenario": scenario,
        "objective_mode": objective_mode,
        "solver": solver,
        "solver_status": str(results.solver.status),
        "termination_condition": term,
        "proven_optimal": proven,
        "wall_time_s": round(wall_time_s, 4),
        "time_limit_s": time_limit_s,
        "mip_gap_target": mip_gap,
        "mip_gap_final": bounds["mip_gap_final"],
        "obj_lower_bound": bounds["lower_bound"],
        "obj_upper_bound": bounds["upper_bound"],
        "nodes": extract_node_count(results),
        "simplex_iterations": extract_iteration_count(results),
        # Honest gap accounting against a hand-provable bound
        "tighten": bool(getattr(gm, "tighten", True)),
        "analytic_lb": analytic_lb,
        "analytic_lb_objective": bound_obj,
        "true_gap_vs_analytic": true_gap,
        # As-solved model size (active components only)
        **sizes,
        "n_x_fixed_by_windows": int(getattr(gm, "n_x_fixed", 0)),
        # Structural dimensions of the instance
        "n_module_types": len(gm.sd.module_ids),
        "n_groups": len(gm.sd.group_ids),
        "n_levels": len(gm.sd.levels),
        "n_slices": gm.sd.n_m,
        "T_max": gm.params.T_max,
        # Objective values
        "f1": sch.f1,
        "f2_model": sch.f2,
        "f2_derived": f2_der,
        # Physically-derived stage spans
        "fac_start": spans["factory"]["start"],
        "fac_end": spans["factory"]["end"],
        "fac_duration": spans["factory"]["duration"],
        "wh_start": spans["warehouse"]["start"],
        "wh_end": spans["warehouse"]["end"],
        "wh_duration": spans["warehouse"]["duration"],
        "site_start": spans["site"]["start"],
        "site_end": spans["site"]["end"],
        "site_duration": spans["site"]["duration"],
    }
    if extra:
        record.update(extra)

    append_run_record(record, log_path)

    gap_txt = ("n/a" if true_gap is None or not math.isfinite(true_gap)
               else f"{100 * true_gap:.2f}%")
    f2_txt = "nan" if f2_der is None or not math.isfinite(f2_der) else f"{f2_der:.2f}"
    print(f"[run_logger] {record['dataset_id']} | {record['scenario']} | "
          f"tighten={record['tighten']} | {solver} | {term} | "
          f"{wall_time_s:.1f}s | "
          f"vars={sizes['n_variables']} (bin={sizes['n_binary']}) | "
          f"cons={sizes['n_constraints']} | nodes={record['nodes']} | "
          f"true_gap≤{gap_txt} | "
          f"F1={record['f1']} | F2_derived={f2_txt}")

    return (None, record) if _return_pair else record


# ---------------------------------------------------------------------------
# Analysis helpers for the scaling study
# ---------------------------------------------------------------------------

def scaling_summary(df: pd.DataFrame) -> pd.DataFrame:
    """
    One row per (dataset, solver, objective mode, tighten): latest run.

    Grouping includes the ``tighten`` flag so baseline and strengthened
    runs on the same instance appear as separate rows — that pairing is
    what the before/after comparison reads.

    Parameters
    ----------
    df : pd.DataFrame
        Output of load_run_log().

    Returns
    -------
    pd.DataFrame
        Compact table for reporting, sorted by model size.
    """
    if df.empty:
        return df

    # Records written before MOD-11 carry no `tighten` field at all —
    # either the column is missing entirely (all-old log) or present
    # with NaN (mixed log). Both mean "baseline", so normalise to a
    # real boolean column before grouping; otherwise old and new runs
    # on the same instance would collapse into one row.
    df = df.copy()
    if "tighten" not in df.columns:
        df["tighten"] = False
    else:
        df["tighten"] = df["tighten"].fillna(False).astype(bool)
    keys = ["dataset_id", "solver", "objective_mode", "tighten"]

    latest = (df.sort_values("timestamp")
                .groupby(keys, as_index=False)
                .tail(1))
    cols = [
        "dataset_id", "solver", "objective_mode", "tighten",
        "n_module_types", "n_groups", "n_levels", "n_slices", "T_max",
        "n_variables", "n_binary", "n_integer", "n_fixed", "n_constraints",
        "wall_time_s", "nodes", "termination_condition", "proven_optimal",
        "mip_gap_final", "analytic_lb", "true_gap_vs_analytic",
        "f1", "f2_model", "f2_derived",
    ]
    latest = latest[[c for c in cols if c in latest.columns]]
    return latest.sort_values(["n_variables", "dataset_id",
                               "solver", "objective_mode"])


# Categorical series colors and markers for the scaling plot.
# Fixed assignment order (never cycled); first four slots of the
# validated reference palette — all-pairs CVD-safe for scatter forms.
# Markers double as secondary (shape) encoding so series identity never
# rests on color alone.
_SERIES_COLORS  = ["#2a78d6", "#008300", "#e87ba4", "#eda100"]
_SERIES_MARKERS = ["o", "s", "^", "D"]


def _series_groups(data: pd.DataFrame) -> list[tuple[str, pd.DataFrame]]:
    """
    Split a summary frame into plot series, one per configuration.

    A series is a (solver, objective mode, tighten) combination — the
    ``tighten`` split is what puts the baseline and strengthened curves
    side by side on the same axes.

    Parameters
    ----------
    data : pd.DataFrame
        Output of scaling_summary().

    Returns
    -------
    list of (str, pd.DataFrame)
        (label, subframe) pairs in a stable order.
    """
    has_tighten = "tighten" in data.columns
    keys = ["solver", "objective_mode"] + (["tighten"] if has_tighten else [])

    out: list[tuple[str, pd.DataFrame]] = []
    for key, sub in data.groupby(keys, sort=True):
        key = key if isinstance(key, tuple) else (key,)
        label = f"{key[0]} / {key[1]}"
        if has_tighten:
            label += " / strengthened" if key[2] else " / baseline"
        out.append((label, sub))
    return out


def _plot_by_series(
    ax,
    data: pd.DataFrame,
    x: str,
    y: str,
    proven_col: str = "proven_optimal",
):
    """
    Draw one series per configuration with proof status encoded.

    Filled markers are proven optima; hollow markers are runs cut off
    by the time limit or gap tolerance. Marker shape doubles as a
    secondary encoding so series identity never rests on colour alone.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Target axes.
    data : pd.DataFrame
        Output of scaling_summary().
    x, y : str
        Column names for the axes.
    proven_col : str, optional
        Boolean column marking proven optimality.
    """
    groups = _series_groups(data)
    if len(groups) > len(_SERIES_COLORS):
        print(f"[run_logger] WARNING: {len(groups)} series exceed the "
              f"{len(_SERIES_COLORS)}-colour palette; filter the "
              "DataFrame (e.g. one solver at a time) for a readable plot.")

    for gi, (label, sub) in enumerate(groups):
        sub = sub.sort_values(x)
        if y not in sub.columns:
            continue
        color  = _SERIES_COLORS[gi % len(_SERIES_COLORS)]
        marker = _SERIES_MARKERS[gi % len(_SERIES_MARKERS)]
        ax.plot(sub[x], sub[y], color=color, linewidth=1.8,
                alpha=0.85, zorder=2)
        if proven_col in sub.columns:
            proven = sub[sub[proven_col] == True]        # noqa: E712
            capped = sub[sub[proven_col] != True]        # noqa: E712
        else:
            proven, capped = sub, sub.iloc[0:0]
        ax.scatter(proven[x], proven[y], s=55, color=color, marker=marker,
                   edgecolors="white", linewidths=0.8, zorder=3, label=label)
        if not capped.empty:
            ax.scatter(capped[x], capped[y], s=55, facecolors="none",
                       edgecolors=color, marker=marker, linewidths=1.6,
                       zorder=3, label=f"{label} (not proven)")


def _finish(fig, ax, save_path: str | Path | None):
    """Apply common styling, optionally save, and return the figure."""
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    if save_path is not None:
        save_path = Path(save_path)
        save_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(save_path, dpi=120)
        print(f"[run_logger] Plot saved: {save_path}")
    return fig, ax


def plot_scaling(
    df: pd.DataFrame,
    x: str = "n_binary",
    save_path: str | Path | None = None,
):
    """
    Plot wall-clock solve time vs problem size.

    Log-scaled time axis: exponential growth of exact-solver time with
    problem dimension appears as a straight-ish upward trend — the
    empirical justification for moving to metaheuristics in Phase 2b.
    Filled markers are proven optima; hollow markers are runs cut off
    by the time limit or gap tolerance, whose times understate the true
    cost of a proven optimum.

    Parameters
    ----------
    df : pd.DataFrame
        Output of load_run_log() (or a filtered subset).
    x : str, optional
        Size metric for the x-axis (default "n_binary"; "n_variables"
        and "n_constraints" also work).
    save_path : str, Path or None, optional
        If given, the figure is saved there. Use a dated filename —
        results files are never overwritten.

    Returns
    -------
    (matplotlib.figure.Figure, matplotlib.axes.Axes)
    """
    import matplotlib.pyplot as plt

    if df.empty:
        raise ValueError("Run log is empty — nothing to plot.")

    data = scaling_summary(df)
    fig, ax = plt.subplots(figsize=(8, 5))
    _plot_by_series(ax, data, x, "wall_time_s")

    ax.set_yscale("log")
    ax.set_xlabel(f"Problem size — {x} (as solved)")
    ax.set_ylabel("Wall-clock solve time [s]  (log scale)")
    ax.set_title("Exact-solver time vs problem dimension")
    return _finish(fig, ax, save_path)


def plot_gap_vs_size(
    df: pd.DataFrame,
    x: str = "n_binary",
    gap_col: str = "true_gap_vs_analytic",
    save_path: str | Path | None = None,
):
    """
    Plot remaining optimality gap vs problem size at a fixed budget.

    The companion to plot_scaling(). When every run above a certain
    size hits the same time cap, solve time saturates and stops being
    informative; the gap still left at that cap keeps degrading and is
    the honest measure of where exactness breaks down.

    Default ``gap_col`` is the gap against the hand-provable analytic
    bound (src.bounds), not the solver's own gap. The solver's gap is
    inflated by LP-relaxation weakness and overstates the distance from
    optimality; pass ``gap_col="mip_gap_final"`` to plot the reported
    gap instead, and plotting both is the clearest way to show how much
    of the reported gap is an artifact.

    Parameters
    ----------
    df : pd.DataFrame
        Output of load_run_log() (or a filtered subset).
    x : str, optional
        Size metric for the x-axis (default "n_binary").
    gap_col : str, optional
        Gap column to plot (default "true_gap_vs_analytic").
    save_path : str, Path or None, optional
        If given, the figure is saved there. Use a dated filename.

    Returns
    -------
    (matplotlib.figure.Figure, matplotlib.axes.Axes)
    """
    import matplotlib.pyplot as plt

    if df.empty:
        raise ValueError("Run log is empty — nothing to plot.")

    data = scaling_summary(df).copy()
    if gap_col not in data.columns:
        raise ValueError(
            f"Column {gap_col!r} not in the run log. Available gap "
            f"columns: {[c for c in data.columns if 'gap' in c]}"
        )
    data[gap_col] = 100.0 * data[gap_col]   # report as percentage

    fig, ax = plt.subplots(figsize=(8, 5))
    _plot_by_series(ax, data, x, gap_col)

    nice = ("true gap vs analytic bound"
            if gap_col == "true_gap_vs_analytic" else gap_col)
    ax.set_xlabel(f"Problem size — {x} (as solved)")
    ax.set_ylabel(f"Remaining gap [%] — {nice}")
    ax.set_title("Optimality gap remaining at the time budget")
    ax.axhline(0.0, color="#52514e", linewidth=1.0, alpha=0.6, zorder=1)
    return _finish(fig, ax, save_path)


# ---------------------------------------------------------------------------
# Time-to-optimality growth (single-factor scaling families)
# ---------------------------------------------------------------------------

def _latest_per_instance(df: pd.DataFrame) -> pd.DataFrame:
    """
    Keep the most recent record per (dataset, objective mode).

    A sweep that was interrupted and resumed writes more than one
    record for the same instance; plotting both would draw a vertical
    pair of points at one x value.

    Parameters
    ----------
    df : pd.DataFrame
        Output of load_run_log(), already filtered to one sweep.

    Returns
    -------
    pd.DataFrame
    """
    if df.empty or "timestamp" not in df.columns:
        return df
    return (df.sort_values("timestamp")
              .groupby(["dataset_id", "objective_mode"], as_index=False)
              .tail(1))


def _loglinear_fit(xs, ys) -> tuple[float, float, float] | None:
    """
    Least-squares fit of log10(y) on x.

    Returns
    -------
    (slope, intercept, r_squared) or None
        None when fewer than three usable points are supplied, since a
        two-point "fit" carries no evidence of a functional form.
    """
    import numpy as np

    xs = np.asarray(xs, dtype=float)
    ys = np.asarray(ys, dtype=float)
    ok = np.isfinite(xs) & np.isfinite(ys) & (ys > 0)
    xs, ys = xs[ok], ys[ok]
    if xs.size < 3 or np.ptp(xs) == 0:
        return None

    logy = np.log10(ys)
    slope, intercept = np.polyfit(xs, logy, 1)
    resid = logy - (slope * xs + intercept)
    ss_res = float(np.sum(resid ** 2))
    ss_tot = float(np.sum((logy - logy.mean()) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    return float(slope), float(intercept), r2


def plot_time_growth(
    df: pd.DataFrame,
    x: str = "n_binary",
    y: str = "wall_time_s",
    converged_col: str = "converged_at_gap",
    fit: bool = True,
    save_path: str | Path | None = None,
):
    """
    Plot solver effort against instance dimension, log-linear.

    The axis pairing is the whole point of this figure and is not
    interchangeable with plot_scaling()'s:

    - **x is linear in the branching dimension.** Branch-and-bound
      explores a tree bounded by 2**|B| in the number of binaries, so
      an exponential in |B| is what "exponential growth" means here.
      Default ``n_binary``; ``n_module_types`` is the interpretable
      alternative within a single-factor family. Do **not** pass a
      composite such as n_variables * n_constraints: in this instance
      family that product equals ~9.6 * n_binary**2 (Spearman rho = 1.0
      against n_binary), so it reparameterises the axis quadratically
      and renders an exponential as the concave curve exp(c*sqrt(x)) —
      which reads as sub-exponential.
    - **y is log-scaled.** With a linear x, T ~ exp(c*x) plots as a
      straight line, so the exponential claim becomes a straight-edge
      test rather than an assertion about a curve that merely looks
      steep.

    Censoring is drawn, not dropped. A run cut off at the time cap is
    a lower bound on its true time, plotted as an upward triangle; the
    fit is computed on converged runs only. Because censoring removes
    precisely the slowest instances, **the fitted slope is a lower
    bound on the true growth rate** — state that alongside any figure
    produced here.

    Parameters
    ----------
    df : pd.DataFrame
        Output of load_run_log(), filtered to one sweep.
    x : str, optional
        Dimension for the x-axis (default "n_binary").
    y : str, optional
        Effort measure (default "wall_time_s"; "nodes" gives the
        machine-independent version, "simplex_iterations" the per-node
        cost factor).
    converged_col : str, optional
        Boolean column marking runs that met the gap tolerance. Derived
        from termination_condition when absent.
    fit : bool, optional
        Overlay the log-linear fit and report its rate (default True).
    save_path : str, Path or None, optional
        If given, the figure is saved there. Use a dated filename —
        results files are never overwritten.

    Returns
    -------
    (matplotlib.figure.Figure, matplotlib.axes.Axes)

    Raises
    ------
    ValueError
        If the frame is empty or lacks the requested columns.
    """
    import matplotlib.pyplot as plt
    import numpy as np

    if df.empty:
        raise ValueError("Run log is empty — nothing to plot.")

    data = _latest_per_instance(df).copy()
    for col in (x, y):
        if col not in data.columns:
            candidates = sorted(c for c in data.columns
                                if c.startswith("n_") or "time" in c)
            raise ValueError(
                f"Column {col!r} not in the run log. Available: {candidates}"
            )

    if converged_col not in data.columns:
        data[converged_col] = data["termination_condition"] == "optimal"
    data[converged_col] = data[converged_col].fillna(False).astype(bool)
    data = data[data[y].notna()]
    if data.empty:
        raise ValueError(f"No records carry a value for {y!r}.")

    fig, ax = plt.subplots(figsize=(8, 5))
    fit_lines: list[str] = []

    for gi, (obj, sub) in enumerate(data.groupby("objective_mode", sort=True)):
        sub = sub.sort_values(x)
        color  = _SERIES_COLORS[gi % len(_SERIES_COLORS)]
        marker = _SERIES_MARKERS[gi % len(_SERIES_MARKERS)]

        done = sub[sub[converged_col]]
        cens = sub[~sub[converged_col]]

        ax.scatter(done[x], done[y], s=60, color=color, marker=marker,
                   edgecolors="white", linewidths=0.8, zorder=3,
                   label=f"{obj} — reached tolerance")

        # With several random instances per size, the per-size central
        # tendency is the readable curve and the scatter around it is
        # the instance-to-instance variance. Geometric mean, because
        # solve times are log-distributed and span orders of magnitude
        # — an arithmetic mean would be dragged to the slowest draw.
        # Computed over converged runs only: a censored value is a
        # lower bound and averaging it with measurements is invalid.
        if not done.empty:
            sizes = done.groupby(x)[y].size()
            if (sizes > 1).any():
                geo = done.groupby(x)[y].apply(
                    lambda s: float(np.exp(np.log(s[s > 0]).mean())))
                ax.plot(geo.index, geo.values, color=color, linewidth=1.8,
                        alpha=0.85, zorder=2,
                        label=f"{obj} — geometric mean per size")

        if not cens.empty:
            # Censored: the true value lies somewhere above this point.
            ax.scatter(cens[x], cens[y], s=70, facecolors="none",
                       edgecolors=color, marker="^", linewidths=1.6,
                       zorder=3, label=f"{obj} — censored (lower bound)")

        if fit:
            res = _loglinear_fit(done[x], done[y])
            if res is None:
                fit_lines.append(f"{obj}: too few converged runs to fit")
                continue
            slope, intercept, r2 = res
            # Span the fitted (converged) points only. Extending the
            # line across the censored range would extrapolate the fit
            # several decades past any observation and visually assert
            # a prediction the data does not support.
            xs_line = np.linspace(done[x].min(), done[x].max(), 100)
            ax.plot(xs_line, 10 ** (slope * xs_line + intercept),
                    color=color, linestyle="--", linewidth=1.4,
                    alpha=0.75, zorder=2)
            if slope > 0:
                per_decade = 1.0 / slope
                fit_lines.append(
                    f"{obj}: x10 per +{per_decade:.0f} {x} "
                    f"(R²={r2:.2f}, n={len(done)})")
            else:
                fit_lines.append(
                    f"{obj}: no positive growth fitted (R²={r2:.2f})")

    ax.set_yscale("log")
    _YLAB = {
        "wall_time_s": "Wall-clock solve time [s]",
        "nodes": "Branch-and-bound nodes explored",
        "simplex_iterations": "Simplex iterations",
    }
    ax.set_xlabel(f"Branching dimension — {x} (linear scale)")
    ax.set_ylabel(f"{_YLAB.get(y, y)}  (log scale)")
    ax.set_title("Exact-solver effort vs instance dimension\n"
                 "straight line on these axes = exponential growth",
                 fontsize=11)

    if fit_lines:
        ax.text(0.02, 0.98, "\n".join(fit_lines), transform=ax.transAxes,
                va="top", ha="left", fontsize=8,
                bbox={"boxstyle": "round,pad=0.4", "facecolor": "white",
                      "edgecolor": "#c8c6c0", "alpha": 0.9})

    n_cens = int((~data[converged_col]).sum())
    if n_cens:
        fig.text(0.01, 0.005,
                 f"{n_cens} censored run(s) shown as open triangles: true "
                 f"value lies above. Fit uses converged runs only, so the "
                 f"rate is a LOWER bound on true growth.",
                 fontsize=7, color="#52514e")

    return _finish(fig, ax, save_path)
