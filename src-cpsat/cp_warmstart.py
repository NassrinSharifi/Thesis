"""
Constructive first schedule, handed to CP-SAT as a warm start.

Assembly is laid out level by level; every earlier event is then placed as
late as its daily capacity allows, working backwards through the chain. This
only supplies a starting point: CP-SAT checks it against the full model.
"""

from __future__ import annotations

from collections import defaultdict

from cp_instance import MPD_PER_PD, CPInstance
from cp_schedule import Evaluation, Schedule, evaluate_schedule


def greedy_schedule(inst: CPInstance) -> tuple[Schedule, Evaluation] | None:
    """
    Build a schedule from daily dispatch, then from consolidated truckloads.

    Each dispatch variant is tried with batched and with just-in-time cutting.
    Consolidated truckloads are the fallback for instances whose minimum truck
    load rules out sending each day's demand on its own.

    Parameters
    ----------
    inst : CPInstance
        The instance.

    Returns
    -------
    tuple of (Schedule, Evaluation), or None
        The first variant with no violated constraint, or None if no variant
        is feasible.
    """
    for consolidate in (False, True):
        days_f, days_a, days_b, days_s = _module_days(inst, consolidate)
        for cluster_by_slice in (True, False):
            cuts = _cut_days(inst, days_f, cluster_by_slice)
            offset = 1 - min(cuts.values())
            schedule = Schedule(
                cut={key: day + offset for key, day in cuts.items()},
                d_f=[day + offset for day in days_f],
                d_a=[day + offset for day in days_a],
                d_b=[day + offset for day in days_b],
                d_s=[day + offset for day in days_s],
            )
            evaluation = evaluate_schedule(inst, schedule)
            if not evaluation.violations:
                return schedule, evaluation
    return None


def _module_days(
    inst: CPInstance, consolidate: bool
) -> tuple[list[int], list[int], list[int], list[int]]:
    """Return welding, dispatch and assembly days of every instance."""
    p = inst.params
    assembled = _assembly_days(inst)
    volumes = [inst.v_mod_up[m] for m, _ in inst.instances]
    if consolidate:
        dispatch_b = _consolidated_dispatch(inst, assembled)
        dispatch_a = [day - p.L_A for day in dispatch_b]
    else:
        dispatch_b = _place_backwards(
            assembled, -p.L_B, volumes, inst.q_B * p.N_bar_B
        )
        dispatch_a = _place_backwards(
            dispatch_b, -p.L_A, volumes, inst.q_A * p.N_bar_A
        )
    per_day = MPD_PER_PD * p.W_bar // inst.e_fac
    welded = _place_backwards(
        dispatch_a, 0, [1] * len(dispatch_a), per_day
    )
    return welded, dispatch_a, dispatch_b, assembled


def _assembly_days(inst: CPInstance) -> list[int]:
    """Assign assembly days level by level, at full crew capacity."""
    p = inst.params
    per_day = MPD_PER_PD * p.C_bar // inst.e_site
    used: dict[int, int] = defaultdict(int)
    days = [0] * len(inst.instances)
    slice_start = 1
    for k in inst.slices:
        earliest = slice_start if p.sequential_slices else 1
        last = earliest
        for level in inst.levels:
            members = [
                a
                for a, (_, slice_k) in enumerate(inst.instances)
                if slice_k == k and inst.instance_level[a] == level
            ]
            last = earliest
            for a in members:
                day = earliest
                while used[day] >= per_day:
                    day += 1
                used[day] += 1
                days[a] = day
                last = max(last, day)
            earliest = last + p.delta_level
        slice_start = last + p.delta_slice
    return days


def _consolidated_dispatch(inst: CPInstance, assembled: list[int]) -> list[int]:
    """Dispatch full truckloads, each timed for its earliest assembly day."""
    p = inst.params
    trucks_per_day = min(p.N_bar_A, p.N_bar_B)
    used: dict[int, int] = defaultdict(int)
    dispatch = [0] * len(assembled)
    for batch in _truck_batches(inst, assembled):
        day = min(assembled[a] for a in batch) - p.L_B
        while used[day] >= trucks_per_day:
            day -= 1
        used[day] += 1
        for a in batch:
            dispatch[a] = day
    return dispatch


def _truck_batches(inst: CPInstance, assembled: list[int]) -> list[list[int]]:
    """Fill trucks in assembly order; an underweight last load joins the previous."""
    capacity = min(inst.q_A, inst.q_B)
    minimum = max(inst.mu_A, inst.mu_B)
    batches: list[list[int]] = [[]]
    loaded = 0
    for a in sorted(range(len(assembled)), key=lambda i: assembled[i]):
        volume = inst.v_mod_up[inst.instances[a][0]]
        if batches[-1] and loaded + volume > capacity:
            batches.append([])
            loaded = 0
        batches[-1].append(a)
        loaded += volume
    last = sum(inst.v_mod_down[inst.instances[a][0]] for a in batches[-1])
    if last < minimum and len(batches) > 1:
        tail = batches.pop()
        batches[-1].extend(tail)
    return batches


def _place_backwards(
    successors: list[int],
    shift: int,
    weights: list[int],
    daily_limit: int,
) -> list[int]:
    """Place each event as late as its successor and daily limit allow."""
    order = sorted(range(len(successors)), key=lambda a: -successors[a])
    load: dict[int, int] = defaultdict(int)
    days = [0] * len(successors)
    for a in order:
        day = successors[a] + shift
        while load[day] + weights[a] > daily_limit:
            day -= 1
        load[day] += weights[a]
        days[a] = day
    return days


def _cut_days(
    inst: CPInstance, welded: list[int], cluster_by_slice: bool
) -> dict[tuple[int, int], int]:
    """Cut each cluster of plates on the first day any of them is needed."""
    clusters: dict[tuple, list[tuple[int, int]]] = defaultdict(list)
    for a, p in inst.requirements:
        slice_k = inst.instances[a][1]
        key = (p, slice_k) if cluster_by_slice else (p, slice_k, welded[a])
        clusters[key].append((a, p))
    limit = inst.params.kappa * inst.params.L_bar
    load: dict[int, int] = defaultdict(int)
    cuts: dict[tuple[int, int], int] = {}
    ordered = sorted(
        clusters.values(), key=lambda c: -min(welded[a] for a, _ in c)
    )
    for cluster in ordered:
        day = min(welded[a] for a, _ in cluster)
        while load[day] + len(cluster) > limit:
            day -= 1
        load[day] += len(cluster)
        for key in cluster:
            cuts[key] = day
    return cuts
