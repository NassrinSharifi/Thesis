"""
Re-evaluate a schedule from its event days alone, without the solver.

Every daily profile and cost is recomputed from first principles, so a
modelling or extraction error shows up as a violation or a cost mismatch.
Corresponds to the objectives and constraints of CP-formulation.tex.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from cp_instance import MICRO_PER_EUR, MPD_PER_PD, UM3_PER_M3, WEIGHT_SCALE, CPInstance


@dataclass
class Schedule:
    """Event days of one solution; instance and requirement order as CPInstance."""

    cut: dict[tuple[int, int], int]
    d_f: list[int]
    d_a: list[int]
    d_b: list[int]
    d_s: list[int]


@dataclass
class Evaluation:
    """Daily profiles (index 0 is day 1), costs in EUR and durations in days."""

    days: np.ndarray
    plates_cut: np.ndarray
    modules_welded: np.ndarray
    modules_assembled: np.ndarray
    volume_a: np.ndarray
    volume_b: np.ndarray
    lines: np.ndarray
    welders: np.ndarray
    crew: np.ndarray
    trucks_a: np.ndarray
    trucks_b: np.ndarray
    level_plate: np.ndarray
    level_buffer: np.ndarray
    level_warehouse: np.ndarray
    level_site: np.ndarray
    setups: int
    durations: dict[str, int]
    spans: dict[str, tuple[int, int]]
    costs: dict[str, float]
    f1_micro: int
    f2_hundredths: int
    violations: list[str]

    @property
    def f1_eur(self) -> float:
        """Return total cost in EUR."""
        return self.f1_micro / MICRO_PER_EUR

    @property
    def f2_days(self) -> float:
        """Return the weighted duration in days."""
        return self.f2_hundredths / WEIGHT_SCALE


def evaluate_schedule(inst: CPInstance, schedule: Schedule) -> Evaluation:
    """
    Recompute all profiles, costs and constraint checks.

    Resources are set to the minimum the event days need, which is what any
    cost-minimising solution uses.

    Parameters
    ----------
    inst : CPInstance
        The scaled instance.
    schedule : Schedule
        Event days to evaluate.

    Returns
    -------
    Evaluation
        Profiles, costs, objectives and any violated constraints.
    """
    p = inst.params
    horizon = p.T_max
    volumes = [inst.v_mod_up[m] for m, _ in inst.instances]
    lows = [inst.v_mod_down[m] for m, _ in inst.instances]
    violations: list[str] = []

    def count(days: list[int], weights: list[int] | None = None) -> np.ndarray:
        profile = np.zeros(horizon + 2, dtype=np.int64)
        for i, day in enumerate(days):
            if not 1 <= day <= horizon:
                violations.append(f"event outside the horizon: day {day}")
                continue
            profile[day] += 1 if weights is None else weights[i]
        return profile[1 : horizon + 1]

    def level(stays: list[tuple[int, int, int]], label: str, cap: int) -> np.ndarray:
        difference = np.zeros(horizon + 3, dtype=np.int64)
        for start, end, weight in stays:
            if end < start:
                violations.append(f"{label}: departure {end} before arrival {start}")
                continue
            difference[start] += weight
            difference[end] -= weight
        profile = np.cumsum(difference)[1 : horizon + 1]
        if profile.max(initial=0) > cap:
            violations.append(f"{label}: level {profile.max()} exceeds {cap}")
        return profile

    cut_pairs = list(schedule.cut.items())
    plates_cut = count([day for _, day in cut_pairs])
    welded = count(schedule.d_f)
    assembled = count(schedule.d_s)
    volume_a = count(schedule.d_a, volumes)
    volume_b = count(schedule.d_b, volumes)
    low_a = count(schedule.d_a, lows)
    low_b = count(schedule.d_b, lows)

    def ceil_div(values: np.ndarray, divisor: int) -> np.ndarray:
        return (values + divisor - 1) // divisor

    lines = ceil_div(plates_cut, p.kappa)
    welders = ceil_div(welded * inst.e_fac, MPD_PER_PD)
    crew = ceil_div(assembled * inst.e_site, MPD_PER_PD)
    trucks_a = ceil_div(volume_a, inst.q_A)
    trucks_b = ceil_div(volume_b, inst.q_B)

    for label, profile, limit in (
        ("lines", lines, p.L_bar),
        ("welders", welders, p.W_bar),
        ("crew", crew, p.C_bar),
        ("trucks A", trucks_a, p.N_bar_A),
        ("trucks B", trucks_b, p.N_bar_B),
    ):
        if profile.max(initial=0) > limit:
            violations.append(f"{label}: {profile.max()} exceeds {limit}")
    if np.any(low_a < inst.mu_A * trucks_a):
        violations.append("Path A: minimum load violated")
    if np.any(low_b < inst.mu_B * trucks_b):
        violations.append("Path B: minimum load violated")

    level_plate = level(
        [(d, schedule.d_f[a], inst.v_pl_up[g]) for (a, g), d in cut_pairs],
        "plate store",
        inst.Q_fac,
    )
    count_a = range(len(inst.instances))
    level_buffer = level(
        [(schedule.d_f[a], schedule.d_a[a], volumes[a]) for a in count_a],
        "factory buffer",
        inst.Q_fm,
    )
    level_warehouse = level(
        [(schedule.d_a[a] + p.L_A, schedule.d_b[a], volumes[a]) for a in count_a],
        "warehouse",
        inst.Q_wh,
    )
    level_site = level(
        [(schedule.d_b[a] + p.L_B, schedule.d_s[a], volumes[a]) for a in count_a],
        "site store",
        inst.Q_st,
    )

    _check_precedence(inst, schedule, violations)
    setups = _count_setups(inst, schedule)

    start_fac = min(day for _, day in cut_pairs)
    if start_fac != 1:
        violations.append(f"first cut on day {start_fac}, expected 1")
    spans = {
        "fac": (start_fac, max(schedule.d_a)),
        "wh": (min(schedule.d_a) + p.L_A, max(schedule.d_b)),
        "site": (min(schedule.d_b) + p.L_B, max(schedule.d_s)),
    }
    durations = {key: end - start + 1 for key, (start, end) in spans.items()}

    hold_plate = sum(
        inst.v_pl_up[g] * (schedule.d_f[a] - d) for (a, g), d in cut_pairs
    )
    hold_wh = sum(
        volumes[a] * (schedule.d_b[a] - schedule.d_a[a] - p.L_A) for a in count_a
    )
    hold_st = sum(
        volumes[a] * (schedule.d_s[a] - schedule.d_b[a] - p.L_B) for a in count_a
    )
    micro = {
        "Production lines": inst.c_L * int(lines.sum()),
        "Welders": inst.c_W * int(welders.sum()),
        "Trucks, path A": inst.c_A * int(trucks_a.sum()),
        "Trucks, path B": inst.c_B * int(trucks_b.sum()),
        "Assembly crew": inst.c_C * int(crew.sum()),
        "Crane": inst.c_cr * durations["site"],
        "Holding, plates": inst.h_pl * hold_plate,
        "Holding, warehouse": inst.h_wh * hold_wh,
        "Holding, site": inst.h_st * hold_st,
        "Setups": inst.c_su * setups,
    }
    f2 = (
        inst.alpha_fac * durations["fac"]
        + inst.alpha_wh * durations["wh"]
        + inst.alpha_site * durations["site"]
    )
    return Evaluation(
        days=np.arange(1, horizon + 1),
        plates_cut=plates_cut,
        modules_welded=welded,
        modules_assembled=assembled,
        volume_a=volume_a / UM3_PER_M3,
        volume_b=volume_b / UM3_PER_M3,
        lines=lines,
        welders=welders,
        crew=crew,
        trucks_a=trucks_a,
        trucks_b=trucks_b,
        level_plate=level_plate / UM3_PER_M3,
        level_buffer=level_buffer / UM3_PER_M3,
        level_warehouse=level_warehouse / UM3_PER_M3,
        level_site=level_site / UM3_PER_M3,
        setups=setups,
        durations=durations,
        spans=spans,
        costs={k: v / MICRO_PER_EUR for k, v in micro.items()},
        f1_micro=sum(micro.values()),
        f2_hundredths=f2,
        violations=violations,
    )


def _check_precedence(
    inst: CPInstance, schedule: Schedule, violations: list[str]
) -> None:
    """Append a violation for each broken level or slice precedence."""
    p = inst.params
    last: dict[tuple[int, int], int] = {}
    first: dict[tuple[int, int], int] = {}
    for a, (_, k) in enumerate(inst.instances):
        key = (k, inst.instance_level[a])
        last[key] = max(last.get(key, 0), schedule.d_s[a])
        first[key] = min(first.get(key, math.inf), schedule.d_s[a])
    for k in inst.slices:
        for lower, upper in zip(inst.levels, inst.levels[1:]):
            if first[k, upper] < last[k, lower] + p.delta_level:
                violations.append(f"slice {k}: level {upper} starts too early")
    if p.sequential_slices:
        top, bottom = inst.levels[-1], inst.levels[0]
        for earlier, later in zip(inst.slices, inst.slices[1:]):
            if first[later, bottom] < last[earlier, top] + p.delta_slice:
                violations.append(f"slice {later} starts too early")


def _count_setups(inst: CPInstance, schedule: Schedule) -> int:
    """Count runs of consecutive cutting days, summed over the plate groups."""
    days_of_group: dict[int, set[int]] = {}
    for (_, group), day in schedule.cut.items():
        days_of_group.setdefault(group, set()).add(day)
    return sum(
        sum(1 for day in days if day - 1 not in days)
        for days in days_of_group.values()
    )
