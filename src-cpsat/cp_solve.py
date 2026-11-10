"""
Solve protocol: anchors, the front walk, and saving of every result.

Corresponds to "Solution Protocol" in formulation/CP-formulation.tex.
"""

from __future__ import annotations

import csv
import json
import math
import os
import platform
import re
import threading
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

import ortools
from ortools.sat.python import cp_model as cp
from tqdm.auto import tqdm

from cp_instance import MICRO_PER_EUR, WEIGHT_SCALE, CPInstance
from cp_plots import save_all_plots
from cp_schedule import Evaluation, Schedule, evaluate_schedule
from cp_warmstart import greedy_schedule
from gridshell_cp import GridshellCP

STATUS_NAMES = {
    cp.OPTIMAL: "OPTIMAL",
    cp.FEASIBLE: "FEASIBLE",
    cp.INFEASIBLE: "INFEASIBLE",
    cp.MODEL_INVALID: "MODEL_INVALID",
    cp.UNKNOWN: "UNKNOWN",
}
"""Mapped by hand: CpSolver.status_name() raises TypeError in 9.15."""

OBJECTIVE_DISPLAY = {"F1": (MICRO_PER_EUR, "Toman"), "F2": (WEIGHT_SCALE, "days")}
"""Divisor from model units to display units, and the display unit."""

SEARCH_START = re.compile(r"Starting search at ([0-9.]+)s")
"""Solver log line that marks the end of presolve."""

TIMING_COLUMNS = [
    "label",
    "phase",
    "status",
    "gap_limit",
    "warm_started",
    "build_s",
    "presolve_s",
    "solve_s",
    "first_solution_s",
    "best_solution_s",
    "time_to_gap_s",
    "time_to_optimal_s",
]
"""Columns of timings.csv."""

PROGRESS_REFRESH_S = 1.0
PROGRESS_FORMAT = "{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt} s{postfix}"


@dataclass(frozen=True)
class SolveSettings:
    """Solver limits for each kind of solve."""

    num_workers: int
    time_f2_s: float
    time_f1_s: float
    time_polish_s: float
    f1_gap: float = 0.005
    f2_gap: float = 0.0
    max_front_points: int = 40
    total_time_s: float | None = None
    random_seed: int = 42
    log_search: bool = False


@dataclass(frozen=True)
class SolveTiming:
    """
    Wall-clock times of one solve, in seconds on the machine that ran it.

    Every time except ``build_s`` is measured from the start of the solver
    call, so none of them contains model building or the warm-start
    construction. Presolve is part of the solver call and is also reported
    alone. ``time_to_gap_s`` is set when a positive gap limit was reached,
    ``time_to_optimal_s`` when a gap limit of 0 was proven.
    """

    phase: str
    gap_limit: float
    warm_started: bool
    build_s: float
    presolve_s: float | None
    solve_s: float
    first_solution_s: float | None
    best_solution_s: float | None
    time_to_gap_s: float | None
    time_to_optimal_s: float | None


@dataclass
class SolveOutcome:
    """Result of one solve; ``schedule`` is None when none was found."""

    label: str
    status: str
    objective: int | None
    bound: float | None
    seconds: float
    schedule: Schedule | None
    values: list[int] | None
    log: list[str] = field(default_factory=list)
    variable_names: list[str] | None = None
    timing: SolveTiming | None = None


@dataclass
class FrontPoint:
    """One point of the front, with its evaluated objectives."""

    name: str
    f1_eur: float
    f2_days: float
    f1_status: str
    f2_status: str
    f1_bound_eur: float | None
    certified: bool
    evaluation: Evaluation
    schedule: Schedule
    variables: dict[str, int]


class _SolveProgress(cp.CpSolverSolutionCallback):
    """
    Time bar of one solve, annotated with the incumbent, bound and gap.

    The bar measures elapsed time against the limit, because the solver cannot
    say how much search remains. Solver callbacks only store numbers; one
    background thread does all the drawing, so it never runs inside the search.
    """

    def __init__(
        self, label: str, objective: str, time_limit: float, disable: bool
    ) -> None:
        super().__init__()
        self._divisor, self._unit = OBJECTIVE_DISPLAY[objective]
        self._best: float | None = None
        self._bound: float | None = None
        self.first_solution_s: float | None = None
        self.best_solution_s: float | None = None
        self._done = threading.Event()
        self._start = time.perf_counter()
        self._bar = tqdm(
            total=math.ceil(time_limit),
            desc=label,
            bar_format=PROGRESS_FORMAT,
            disable=disable,
        )
        self._ticker = threading.Thread(target=self._run, daemon=True)
        if not disable:
            self._ticker.start()

    def on_solution_callback(self) -> None:
        """Store the objective of a new incumbent and when it was found."""
        self._best = self.objective_value
        self.best_solution_s = self.wall_time
        if self.first_solution_s is None:
            self.first_solution_s = self.best_solution_s

    def on_bound(self, bound: float) -> None:
        """Store an improved objective bound."""
        self._bound = bound

    def finish(self, status: str) -> None:
        """Stop the ticker and close the bar, showing the final status."""
        self._done.set()
        if self._ticker.is_alive():
            self._ticker.join()
        if not self._bar.disable:
            self._bar.n = self._bar.total
            self._bar.set_postfix_str(f"{status}, {self._summary()}", refresh=False)
        self._bar.close()

    def _run(self) -> None:
        """Redraw the bar periodically until the solve ends."""
        while not self._done.wait(PROGRESS_REFRESH_S):
            elapsed = time.perf_counter() - self._start
            self._bar.n = min(int(elapsed), self._bar.total)
            self._bar.set_postfix_str(self._summary())

    def _summary(self) -> str:
        """Format the incumbent, bound and relative gap in display units."""
        if self._best is None:
            return "no schedule yet"
        best = f"best={self._best / self._divisor:,.2f} {self._unit}"
        if self._bound is None:
            return best
        gap = abs(self._best - self._bound) / max(abs(self._best), 1.0)
        return f"{best}, bound={self._bound / self._divisor:,.2f}, gap={gap:.1%}"


def solve_once(
    inst: CPInstance,
    objective: str,
    settings: SolveSettings,
    time_limit: float,
    label: str,
    gap: float = 0.0,
    f1_ub: int | None = None,
    f2_ub: int | None = None,
    hint: list[int] | None = None,
    fixed: Schedule | None = None,
) -> SolveOutcome:
    """
    Build the model and minimise one objective under optional bounds.

    Parameters
    ----------
    inst : CPInstance
        The instance.
    objective : {"F1", "F2"}
        Objective to minimise.
    settings : SolveSettings
        Worker count, seed and logging.
    time_limit : float
        Wall-clock limit in seconds.
    label : str
        Name stored with the outcome.
    gap : float, optional
        Relative gap limit; 0 demands a proof.
    f1_ub, f2_ub : int or None, optional
        Epsilon-constraint bounds.
    hint : list of int or None, optional
        Values of a previous solution.
    fixed : Schedule or None, optional
        If given, every event day is fixed to this schedule.

    Returns
    -------
    SolveOutcome
        Status, objective, bound, schedule and log.
    """
    build_start = time.perf_counter()
    built = GridshellCP(inst)
    if fixed is not None:
        built.fix_events(fixed)
    built.add_bound(f1_ub=f1_ub, f2_ub=f2_ub)
    built.minimize(objective)
    if hint is not None:
        built.add_hint(hint)
    build_seconds = time.perf_counter() - build_start

    solver = cp.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.num_workers = settings.num_workers
    solver.parameters.random_seed = settings.random_seed
    solver.parameters.relative_gap_limit = gap
    solver.parameters.log_search_progress = True
    solver.parameters.log_to_stdout = settings.log_search
    log: list[str] = []
    solver.log_callback = log.append

    progress = _SolveProgress(label, objective, time_limit, settings.log_search)
    solver.best_bound_callback = progress.on_bound
    start = time.perf_counter()
    name = "INTERRUPTED"
    try:
        status = solver.solve(built.model, progress)
        name = STATUS_NAMES[status]
        if status in (cp.OPTIMAL, cp.FEASIBLE):
            progress.on_bound(solver.best_objective_bound)
    finally:
        progress.finish(name)
    seconds = time.perf_counter() - start
    reached = solver.wall_time if status == cp.OPTIMAL else None
    timing = SolveTiming(
        phase="warm_start" if fixed is not None else "optimisation",
        gap_limit=gap,
        warm_started=hint is not None or fixed is not None,
        build_s=build_seconds,
        presolve_s=_presolve_seconds(log),
        solve_s=solver.wall_time,
        first_solution_s=progress.first_solution_s,
        best_solution_s=progress.best_solution_s,
        time_to_gap_s=reached if gap > 0 else None,
        time_to_optimal_s=reached if gap == 0 else None,
    )
    print(f"  [{label}] {name} in {seconds:.1f} s", flush=True)

    if status not in (cp.OPTIMAL, cp.FEASIBLE):
        return SolveOutcome(
            label, name, None, None, seconds, None, None, log, timing=timing
        )
    schedule = Schedule(
        cut={key: solver.value(var) for key, var in built.cut.items()},
        d_f=[solver.value(v) for v in built.d_f],
        d_a=[solver.value(v) for v in built.d_a],
        d_b=[solver.value(v) for v in built.d_b],
        d_s=[solver.value(v) for v in built.d_s],
    )
    return SolveOutcome(
        label,
        name,
        round(solver.objective_value),
        solver.best_objective_bound,
        seconds,
        schedule,
        [solver.value(v) for v in built.variables],
        log,
        [v.name for v in built.variables],
        timing,
    )


def _presolve_seconds(log: list[str]) -> float | None:
    """Read when the search started from the solver log, if it started at all."""
    for line in log:
        match = SEARCH_START.search(line)
        if match:
            return float(match.group(1))
    return None


def run_front(
    inst: CPInstance,
    settings: SolveSettings,
    results_root: str | Path,
    descriptor: str = "",
) -> Path:
    """
    Run the full protocol and write all outputs to a new dated folder.

    Parameters
    ----------
    inst : CPInstance
        The instance.
    settings : SolveSettings
        Solver settings.
    results_root : str or Path
        Parent folder of the run folder.
    descriptor : str, optional
        Text added to the folder name.

    Returns
    -------
    Path
        The run folder.
    """
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    suffix = f"_{descriptor}" if descriptor else ""
    run_dir = Path(results_root) / f"{stamp}_{inst.name}{suffix}"
    run_dir.mkdir(parents=True, exist_ok=False)
    clock = time.perf_counter()
    outcomes: list[SolveOutcome] = []
    points: list[FrontPoint] = []

    def solve(*args, **kwargs) -> SolveOutcome:
        outcome = solve_once(inst, *args, **kwargs)
        outcomes.append(outcome)
        if outcome.schedule is not None:
            solved = _point(inst, outcome.label, outcome, outcome, settings)
            _write_schedule(inst, solved, run_dir)
            _write_variables(solved, run_dir)
        write_outputs()
        return outcome

    def out_of_time() -> bool:
        limit = settings.total_time_s
        return limit is not None and time.perf_counter() - clock > limit

    def write_outputs() -> None:
        total_seconds = time.perf_counter() - clock
        _save_run(
            inst,
            settings,
            run_dir,
            outcomes,
            points,
            construct_seconds,
            total_seconds,
        )

    warm_start = None
    construct_start = time.perf_counter()
    constructed = greedy_schedule(inst)
    construct_seconds = time.perf_counter() - construct_start
    if constructed is None:
        print("  Constructive schedule violates the capacities; none used.")
    else:
        first = solve(
            "F1",
            settings,
            settings.time_polish_s,
            "complete_warm_start",
            fixed=constructed[0],
        )
        warm_start = first.values
    fastest = solve(
        "F2",
        settings,
        settings.time_f2_s,
        "min_F2",
        gap=settings.f2_gap,
        hint=warm_start,
    )
    if fastest.schedule is None:
        write_outputs()
        print(f"No schedule found ({fastest.status}). Saved to {run_dir}")
        return run_dir
    f2_floor = fastest.objective
    fast_cost = solve(
        "F1",
        settings,
        settings.time_f1_s,
        "min_F1_at_min_F2",
        gap=settings.f1_gap,
        f2_ub=f2_floor,
        hint=fastest.values,
    )
    best_fast = fast_cost if fast_cost.schedule is not None else fastest
    fastest_proved = fastest.status == "OPTIMAL"

    cheapest = solve(
        "F1",
        settings,
        settings.time_f1_s,
        "min_F1",
        gap=settings.f1_gap,
        hint=best_fast.values,
    )
    if cheapest.schedule is not None:
        tightened = solve(
            "F2",
            settings,
            settings.time_polish_s,
            "min_F2_at_min_F1",
            gap=settings.f2_gap,
            f1_ub=cheapest.objective,
            hint=cheapest.values,
        )
        end = tightened if tightened.schedule is not None else cheapest
        points.append(_point(inst, "min_cost", cheapest, end, settings))
        write_outputs()

        previous_values = end.values
        index = 0
        epsilon = points[-1].evaluation.f2_hundredths - inst.weight_gcd
        while (
            epsilon >= f2_floor
            and len(points) + 1 < settings.max_front_points
            and not out_of_time()
        ):
            index += 1
            walk = solve(
                "F1",
                settings,
                settings.time_f1_s,
                f"walk_{index}_F1",
                gap=settings.f1_gap,
                f2_ub=epsilon,
                hint=previous_values,
            )
            if walk.schedule is None:
                break
            finish = solve(
                "F2",
                settings,
                settings.time_polish_s,
                f"walk_{index}_F2",
                gap=settings.f2_gap,
                f1_ub=walk.objective,
                hint=walk.values,
            )
            end = finish if finish.schedule is not None else walk
            points.append(_point(inst, f"front_{index}", walk, end, settings))
            write_outputs()
            previous_values = end.values
            epsilon = points[-1].evaluation.f2_hundredths - inst.weight_gcd

    point = _point(inst, "min_duration", best_fast, best_fast, settings)
    point.f2_status = fastest.status
    point.certified = (
        fastest_proved
        and fast_cost.status == "OPTIMAL"
        and settings.f1_gap == 0.0
        and settings.f2_gap == 0.0
    )
    points.append(point)
    write_outputs()
    print(f"Finished: {len(points)} points. Saved to {run_dir}")
    return run_dir


def _point(
    inst: CPInstance,
    name: str,
    f1_outcome: SolveOutcome,
    last: SolveOutcome,
    settings: SolveSettings,
) -> FrontPoint:
    """Evaluate a solution independently and build a front point."""
    evaluation = evaluate_schedule(inst, last.schedule)
    bound = None
    if f1_outcome.bound is not None:
        bound = f1_outcome.bound / MICRO_PER_EUR
    certified = (
        f1_outcome.status == "OPTIMAL"
        and settings.f1_gap == 0.0
        and settings.f2_gap == 0.0
        and last is not f1_outcome
        and last.status == "OPTIMAL"
    )
    return FrontPoint(
        name=name,
        f1_eur=evaluation.f1_eur,
        f2_days=evaluation.f2_days,
        f1_status=f1_outcome.status,
        f2_status=last.status,
        f1_bound_eur=bound,
        certified=certified,
        evaluation=evaluation,
        schedule=last.schedule,
        variables=dict(zip(last.variable_names, last.values, strict=True)),
    )


def _save_run(
    inst: CPInstance,
    settings: SolveSettings,
    run_dir: Path,
    outcomes: list[SolveOutcome],
    points: list[FrontPoint],
    construct_seconds: float,
    total_seconds: float,
) -> None:
    """Write the summary, front, schedules, logs and plots of the run so far."""
    summary = {
        "instance": inst.name,
        "parameters": asdict(inst.params),
        "settings": asdict(settings),
        "machine": {
            "host": platform.node(),
            "processor": platform.processor(),
            "logical_cores": os.cpu_count(),
            "system": platform.platform(),
            "python": platform.python_version(),
            "ortools": ortools.__version__,
        },
        "run_timing": {
            "load_instance_s": round(inst.load_seconds, 3),
            "warm_start_construction_s": round(construct_seconds, 3),
            "total_run_s": round(total_seconds, 3),
        },
        "solves": [
            {
                "label": o.label,
                "status": o.status,
                "objective": o.objective,
                "bound": o.bound,
                "seconds": round(o.seconds, 2),
                "timing": asdict(o.timing),
            }
            for o in outcomes
        ],
        "points": [
            {
                "name": p.name,
                "cost_eur": p.f1_eur,
                "weighted_duration_days": p.f2_days,
                "cost_lower_bound_eur": p.f1_bound_eur,
                "certified": p.certified,
                "f1_status": p.f1_status,
                "f2_status": p.f2_status,
                "durations": p.evaluation.durations,
                "spans": p.evaluation.spans,
                "setups": p.evaluation.setups,
                "costs_eur": p.evaluation.costs,
                "violations": p.evaluation.violations,
            }
            for p in points
        ],
    }
    (run_dir / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    _write_timings(inst, run_dir, outcomes, construct_seconds, total_seconds)
    with (run_dir / "solver_log.txt").open("w", encoding="utf-8") as handle:
        for outcome in outcomes:
            handle.write(f"\n===== {outcome.label} =====\n")
            handle.write("\n".join(outcome.log))
    with (run_dir / "front.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["point", "cost_eur", "weighted_duration_days", "certified", "violations"]
        )
        for p in points:
            writer.writerow(
                [p.name, p.f1_eur, p.f2_days, p.certified, len(p.evaluation.violations)]
            )
    for p in points:
        _write_schedule(inst, p, run_dir)
        _write_variables(p, run_dir)
    if points:
        save_all_plots(inst, points, run_dir / "plots")


def _write_timings(
    inst: CPInstance,
    run_dir: Path,
    outcomes: list[SolveOutcome],
    construct_seconds: float,
    total_seconds: float,
) -> None:
    """Write one row per solve, plus the load, construction and total times."""
    with (run_dir / "timings.csv").open(
        "w", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=TIMING_COLUMNS, restval="")
        writer.writeheader()
        writer.writerow(
            {"label": "load_instance", "phase": "setup",
             "solve_s": inst.load_seconds}
        )
        writer.writerow(
            {"label": "warm_start_construction", "phase": "warm_start",
             "solve_s": construct_seconds}
        )
        for outcome in outcomes:
            row = {"label": outcome.label, "status": outcome.status}
            row.update(asdict(outcome.timing))
            writer.writerow(row)
        writer.writerow(
            {"label": "total_run", "phase": "total", "solve_s": total_seconds}
        )


def _write_variables(point: FrontPoint, run_dir: Path) -> None:
    """Write the final value of every CP-SAT variable of one front point."""
    folder = run_dir / "variables"
    folder.mkdir(exist_ok=True)
    with (folder / f"{point.name}.csv").open(
        "w", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.writer(handle)
        writer.writerow(["variable", "value"])
        writer.writerows(point.variables.items())


def _write_schedule(inst: CPInstance, point: FrontPoint, run_dir: Path) -> None:
    """Write one point's event days and daily profiles as CSV files."""
    s, e = point.schedule, point.evaluation
    folder = run_dir / "schedules"
    folder.mkdir(exist_ok=True)
    with (folder / f"{point.name}_modules.csv").open(
        "w", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["module", "slice", "level", "welded", "dispatch_A", "dispatch_B", "assembled"]
        )
        for a, (m, k) in enumerate(inst.instances):
            writer.writerow(
                [inst.module_ids[m], k, inst.instance_level[a],
                 s.d_f[a], s.d_a[a], s.d_b[a], s.d_s[a]]
            )
    with (folder / f"{point.name}_plates.csv").open(
        "w", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.writer(handle)
        writer.writerow(["module", "slice", "plate_group", "cut_day"])
        for (a, g), day in s.cut.items():
            m, k = inst.instances[a]
            writer.writerow([inst.module_ids[m], k, inst.group_ids[g], day])
    columns = {
        "day": e.days,
        "plates_cut": e.plates_cut,
        "lines": e.lines,
        "modules_welded": e.modules_welded,
        "welders": e.welders,
        "volume_A_m3": e.volume_a,
        "trucks_A": e.trucks_a,
        "volume_B_m3": e.volume_b,
        "trucks_B": e.trucks_b,
        "modules_assembled": e.modules_assembled,
        "crew": e.crew,
        "plate_store_m3": e.level_plate,
        "factory_buffer_m3": e.level_buffer,
        "warehouse_m3": e.level_warehouse,
        "site_store_m3": e.level_site,
    }
    with (folder / f"{point.name}_daily.csv").open(
        "w", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        writer.writerows(zip(*columns.values()))
