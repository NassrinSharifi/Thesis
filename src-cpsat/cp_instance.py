"""
Manual parameters and the integer-scaled instance for the CP-SAT model.

Corresponds to "Unit System and Integer Arithmetic", "Sets and Indices" and
"Parameters" in formulation/CP-formulation.tex.
"""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass, fields, replace
from pathlib import Path

from src.data_loader import StructureData, load_structure_data

UM3_PER_M3 = 1_000_000
"""Cubic centimetres per cubic metre."""

MICRO_PER_EUR = 1_000_000
"""Micro-EUR per EUR."""

MPD_PER_PD = 1_000
"""Milli-person-days per person-day."""

WEIGHT_SCALE = 100
"""Objective-2 weights are stored in hundredths."""

_TOLERANCE = 1e-6
"""Absorbs floating-point noise when testing or rounding a scaled value."""


@dataclass(frozen=True)
class CPParameters:
    """
    Manually set parameters, in source units (m3, EUR, person-days).

    Corresponds to the Parameters table of CP-formulation.tex.
    """

    kappa: int
    L_bar: int
    Q_fac: float
    Q_fm: float
    e_fac: float
    W_bar: int
    q_A: float
    mu_A: float
    N_bar_A: int
    L_A: int
    q_B: float
    mu_B: float
    N_bar_B: int
    L_B: int
    Q_wh: float
    Q_st: float
    e_site: float
    C_bar: int
    delta_level: int
    delta_slice: int
    sequential_slices: bool
    c_L: float
    c_W: float
    c_A: float
    c_B: float
    c_C: float
    c_cr: float
    c_su: float
    h_pl: float
    h_wh: float
    h_st: float
    alpha_fac: float
    alpha_wh: float
    alpha_site: float
    T_max: int


@dataclass(frozen=True)
class CPInstance:
    """
    Integer data consumed by the model builder.

    Volumes are in cm3, money in micro-EUR, effort in milli-person-days and
    weights in hundredths. Instance ``a`` of the formulation is an index into
    ``instances``; requirement ``(a, p)`` is an element of set U.
    """

    name: str
    params: CPParameters
    module_ids: list[str]
    group_ids: list[str]
    slices: list[int]
    instances: list[tuple[int, int]]
    levels: list[int]
    instance_level: list[int]
    v_mod_up: list[int]
    v_mod_down: list[int]
    v_pl_up: list[int]
    requirements: list[tuple[int, int]]
    consumers: list[list[int]]
    Q_fac: int
    Q_fm: int
    Q_wh: int
    Q_st: int
    q_A: int
    q_B: int
    mu_A: int
    mu_B: int
    e_fac: int
    e_site: int
    c_L: int
    c_W: int
    c_A: int
    c_B: int
    c_C: int
    c_cr: int
    c_su: int
    h_pl: int
    h_wh: int
    h_st: int
    alpha_fac: int
    alpha_wh: int
    alpha_site: int
    load_seconds: float = 0.0

    @property
    def weight_gcd(self) -> int:
        """Return the spacing of the F2 lattice, in hundredths of a day."""
        return math.gcd(self.alpha_fac, self.alpha_wh, self.alpha_site)


def load_parameters(path: str | Path, scenario: str) -> CPParameters:
    """
    Read one named scenario from the manual parameter file.

    Parameters
    ----------
    path : str or Path
        JSON file holding the scenarios (data/cp_parameters.json).
    scenario : str
        Scenario key, e.g. ``"dummy"`` or ``"case_study"``.

    Returns
    -------
    CPParameters
        The parameters exactly as written in the file.

    Raises
    ------
    KeyError
        If the scenario is missing, or has absent or unknown fields.
    """
    table = json.loads(Path(path).read_text(encoding="utf-8"))
    if scenario not in table:
        raise KeyError(f"Scenario '{scenario}' not found in {path}")
    entry = table[scenario]
    expected = {f.name for f in fields(CPParameters)}
    if set(entry) != expected:
        raise KeyError(
            f"Scenario '{scenario}': missing {sorted(expected - set(entry))}, "
            f"unknown {sorted(set(entry) - expected)}"
        )
    return CPParameters(**entry)


def build_instance(
    data_path: str | Path,
    params: CPParameters,
    theta_mm: float = 7.5,
) -> CPInstance:
    """
    Load a structure file and convert everything to integers.

    Rounding directions make the integer model a restriction of the exact one
    (CP-formulation.tex, "Rounding").

    Parameters
    ----------
    data_path : str or Path
        Structure workbook (dummy or real).
    params : CPParameters
        Manual parameters.
    theta_mm : float, optional
        Plate thickness in mm.

    Returns
    -------
    CPInstance
        The scaled instance.

    Raises
    ------
    ValueError
        If a parameter is not integral in its unit, or the instance is
        infeasible by inspection.
    """
    start = time.perf_counter()
    sd = load_structure_data(data_path, theta_mm=theta_mm)
    instance = _scale(Path(data_path).stem, sd, params)
    return replace(instance, load_seconds=time.perf_counter() - start)


def _scale(name: str, sd: StructureData, p: CPParameters) -> CPInstance:
    """Convert parsed data and parameters into a CPInstance."""
    module_index = {m: i for i, m in enumerate(sd.module_ids)}
    group_index = {g: i for i, g in enumerate(sd.group_ids)}
    slices = list(range(1, sd.n_m + 1))

    instances = [(i, k) for k in slices for i in range(len(sd.module_ids))]
    instance_of = {pair: a for a, pair in enumerate(instances)}
    instance_level = [sd.level_of_module[sd.module_ids[i]] for i, _ in instances]

    requirements: list[tuple[int, int]] = []
    consumers: list[list[int]] = [[] for _ in sd.group_ids]
    for (module, group), used in sorted(sd.a_mp.items()):
        if not used:
            continue
        for k in slices:
            a = instance_of[(module_index[module], k)]
            requirements.append((a, group_index[group]))
            consumers[group_index[group]].append(a)

    v_mod = [sd.v_mod_m3[m] * UM3_PER_M3 for m in sd.module_ids]
    v_pl = [sd.v_pl_m3[g] * UM3_PER_M3 for g in sd.group_ids]

    instance = CPInstance(
        name=name,
        params=p,
        module_ids=list(sd.module_ids),
        group_ids=list(sd.group_ids),
        slices=slices,
        instances=instances,
        levels=list(sd.levels),
        instance_level=instance_level,
        v_mod_up=[_up(v) for v in v_mod],
        v_mod_down=[_down(v) for v in v_mod],
        v_pl_up=[_up(v) for v in v_pl],
        requirements=requirements,
        consumers=consumers,
        Q_fac=_down(p.Q_fac * UM3_PER_M3),
        Q_fm=_down(p.Q_fm * UM3_PER_M3),
        Q_wh=_down(p.Q_wh * UM3_PER_M3),
        Q_st=_down(p.Q_st * UM3_PER_M3),
        q_A=_down(p.q_A * UM3_PER_M3),
        q_B=_down(p.q_B * UM3_PER_M3),
        mu_A=_up(p.mu_A * UM3_PER_M3),
        mu_B=_up(p.mu_B * UM3_PER_M3),
        e_fac=_exact(p.e_fac * MPD_PER_PD, "e_fac"),
        e_site=_exact(p.e_site * MPD_PER_PD, "e_site"),
        c_L=_exact(p.c_L * MICRO_PER_EUR, "c_L"),
        c_W=_exact(p.c_W * MICRO_PER_EUR, "c_W"),
        c_A=_exact(p.c_A * MICRO_PER_EUR, "c_A"),
        c_B=_exact(p.c_B * MICRO_PER_EUR, "c_B"),
        c_C=_exact(p.c_C * MICRO_PER_EUR, "c_C"),
        c_cr=_exact(p.c_cr * MICRO_PER_EUR, "c_cr"),
        c_su=_exact(p.c_su * MICRO_PER_EUR, "c_su"),
        h_pl=_exact(p.h_pl, "h_pl"),
        h_wh=_exact(p.h_wh, "h_wh"),
        h_st=_exact(p.h_st, "h_st"),
        alpha_fac=_exact(p.alpha_fac * WEIGHT_SCALE, "alpha_fac"),
        alpha_wh=_exact(p.alpha_wh * WEIGHT_SCALE, "alpha_wh"),
        alpha_site=_exact(p.alpha_site * WEIGHT_SCALE, "alpha_site"),
    )
    _check(instance)
    return instance


def _up(value: float) -> int:
    """Round up, ignoring floating-point noise."""
    return math.ceil(value - _TOLERANCE)


def _down(value: float) -> int:
    """Round down, ignoring floating-point noise."""
    return math.floor(value + _TOLERANCE)


def _exact(value: float, label: str) -> int:
    """Return an integer that must equal ``value`` in its scaled unit."""
    rounded = round(value)
    if abs(value - rounded) > _TOLERANCE:
        raise ValueError(f"{label} is not integral in its unit: {value}")
    return rounded


def _check(inst: CPInstance) -> None:
    """Reject single items that cannot fit any daily capacity."""
    p = inst.params
    problems: list[str] = []
    if inst.e_fac > MPD_PER_PD * p.W_bar:
        problems.append("one module exceeds a full day of all welders")
    if inst.e_site > MPD_PER_PD * p.C_bar:
        problems.append("one module exceeds a full day of the whole crew")
    largest = max(inst.v_mod_up)
    if largest > inst.q_A * p.N_bar_A or largest > inst.q_B * p.N_bar_B:
        problems.append("the largest module exceeds a day of truck capacity")
    if problems:
        raise ValueError("; ".join(problems))
