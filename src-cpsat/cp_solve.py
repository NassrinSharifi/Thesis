"""
Solve protocol: anchors, the front walk, and saving of every result.

Corresponds to "Solution Protocol" in formulation/CP-formulation.tex.
"""

from __future__ import annotations

import csv
import json
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from ortools.sat.python import cp_model as cp

from cp_instance import MICRO_PER_EUR, CPInstance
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


@dataclass(frozen=True)
class SolveSettings:
    """Solver limits for each kind of solve."""

    num_workers: int
    time_f2_s: float
    time_f1_s: float
    time_polish_s: float
    f1_gap: float = 0.005
    max_front_points: int = 40
    total_time_s: float | None = None
    random_seed: int = 42
    log_search: bool = False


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
    built = GridshellCP(inst)
    if fixed is not None:
        built.fix_events(fixed)
    built.add_bound(f1_ub=f1_ub, f2_ub=f2_ub)
    built.minimize(objective)
    if hint is not None:
        built.add_hint(hint)

    solver = cp.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.num_workers = settings.num_workers
    solver.parameters.random_seed = settings.random_seed
    solver.parameters.relative_gap_limit = gap
    solver.parameters.log_search_progress = True
    solver.parameters.log_to_stdout = settings.log_search
    log: list[str] = []
    solver.log_callback = log.append

    start = time.perf_counter()
    status = solver.solve(built.model)
    seconds = time.perf_counter() - start
    name = STATUS_NAMES[status]
    print(f"  [{label}] {name} in {seconds:.1f} s", flush=True)

    if status not in (cp.OPTIMAL, cp.FEASIBLE):
        return SolveOutcome(label, name, None, None, seconds, None, None, log)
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
    )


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
        return outcome

    def out_of_time() -> bool:
        limit = settings.total_time_s
        return limit is not None and time.perf_counter() - clock > limit

    def write_outputs() -> None:
        _save_run(inst, settings, run_dir, outcomes, points)

    warm_start = None
    constructed = greedy_schedule(inst)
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
    fastest = solve("F2", settings, settings.time_f2_s, "min_F2", hint=warm_start)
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
    )


def _save_run(
    inst: CPInstance,
    settings: SolveSettings,
    run_dir: Path,
    outcomes: list[SolveOutcome],
    points: list[FrontPoint],
) -> None:
    """Write the summary, front, schedules, logs and plots of the run so far."""
    summary = {
        "instance": inst.name,
        "parameters": asdict(inst.params),
        "settings": asdict(settings),
        "solves": [
            {
                "label": o.label,
                "status": o.status,
                "objective": o.objective,
                "bound": o.bound,
                "seconds": round(o.seconds, 2),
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
    if points:
        save_all_plots(inst, points, run_dir / "plots")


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
