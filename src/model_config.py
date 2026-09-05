# -*- coding: utf-8 -*-
"""
Operational and economic parameters for GridshellMILP.

Every parameter listed here corresponds to a named parameter in
formulation/main.tex (Section 1.2, Operational and Economic Parameters).
No numerical value is hardcoded inside the model class; all values flow
through this module.

Usage
-----
    from src.model_config import ModelParameters, derive_t_max, default_parameters

    sd = load_structure_data(...)
    params = default_parameters(sd)
    # Override any field:
    params.L_A = 1
    model = GridshellMILP(sd, params)
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Standard library
# ---------------------------------------------------------------------------
import math
from dataclasses import dataclass, field, fields

# ---------------------------------------------------------------------------
# Local
# ---------------------------------------------------------------------------
# (No local imports here -- model_config is the lowest-level module)


# ---------------------------------------------------------------------------
# Dataclass
# ---------------------------------------------------------------------------

@dataclass
class ModelParameters:
    """
    All operational and economic parameters for the gridshell MILP.

    Each field name mirrors the LaTeX symbol in formulation/main.tex
    Section 1.2. Descriptions are quoted from that document.

    Corresponds to: Operational and Economic Parameters table in
    formulation/main.tex.
    """

    # ---- Production capacity ----------------------------------------
    kappa: float = 50.0
    """kappa: cutting capacity per production line [plates/day]."""

    L_bar: int = 2
    """L_bar: maximum number of simultaneously active production lines [-]."""

    Q_fac: float = 10.0
    """Q_fac: factory plate-inventory volume capacity [m3]."""

    # ---- Factory labour ----------------------------------------------
    H: float = 8.0
    """
    H: working-day length [h/day].
    [ASSUMPTION] Daily-resolution MILP; recalibrate without restructuring.
    """

    e_fac: float = 0.125
    """
    e_fac: welder effort per module at factory [welder-days].
    Default = 1 h / 8 h = 0.125 person-day (i.e. 1 welder-hour per module).
    """

    W_bar: int = 4
    """W_bar: maximum welders available per day [-]."""

    # ---- Path A transport (factory -> warehouse) ----------------------
    q_A: float = 2.0
    """q_A: truck volume capacity on Path A [m3]."""

    mu_A: float = 0.05
    """
    mu_A: minimum load per dispatched truck on Path A [m3].
    [ASSUMPTION] Enforced as aggregate mean load >= mu; no bin-packing.
    Set below the smallest module volume to allow any single-module dispatch.
    """

    N_bar_A: int = 3
    """N_bar_A: maximum trucks available per day on Path A [-]."""

    L_A: int = 0
    """L_A: transport lead time on Path A [day]. Default 0; adjustable."""

    # ---- Warehouse ---------------------------------------------------
    Q_wh: float = 5.0
    """Q_wh: warehouse module-inventory volume capacity [m3]."""

    # ---- Path B transport (warehouse -> site) -------------------------
    q_B: float = 2.0
    """q_B: truck volume capacity on Path B [m3]."""

    mu_B: float = 0.05
    """
    mu_B: minimum load per dispatched truck on Path B [m3].
    [ASSUMPTION] Same aggregate-load proxy as mu_A.
    """

    N_bar_B: int = 3
    """N_bar_B: maximum trucks available per day on Path B [-]."""

    L_B: int = 0
    """L_B: transport lead time on Path B [day]. Default 0; adjustable."""

    # ---- Site inventory & assembly ----------------------------------
    Q_st: float = 5.0
    """Q_st: site module-inventory volume capacity [m3]."""

    e_site: float = 0.25
    """e_site: assembly-crew effort per module on site [crew-days]."""

    C_bar: int = 4
    """C_bar: maximum assembly crew available per day [-]."""

    # ---- Planning horizon -------------------------------------------
    T_max: int = 50
    """
    T_max: planning horizon upper bound [day].
    Computed by derive_t_max() and stored here; exposed as a parameter,
    never hardcoded inside the model.
    """

    # ---- Cost rates -------------------------------------------------
    c_L: float = 200.0
    """c_L: production-line operating cost [EUR/(line*day)]."""

    c_W: float = 300.0
    """c_W: welder cost [EUR/(welder*day)]."""

    c_A: float = 150.0
    """c_A: truck operating cost per trip on Path A [EUR/trip]."""

    c_B: float = 200.0
    """c_B: truck operating cost per trip on Path B [EUR/trip]."""

    c_C: float = 250.0
    """c_C: assembly-crew cost [EUR/(crew*day)]."""

    c_cr: float = 500.0
    """c_cr: crane operating cost per active assembly day [EUR/day]."""

    c_su: float = 100.0
    """
    c_su: setup cost per plate-group activation event [EUR/setup].
    [ASSUMPTION] Aggregate proxy; per-line sequence tracking not modelled.
    """

    h_pl: float = 5.0
    """h_pl: holding cost for factory plate inventory [EUR/(m3*day)]."""

    h_wh: float = 3.0
    """h_wh: holding cost for warehouse module inventory [EUR/(m3*day)]."""

    h_st: float = 4.0
    """h_st: holding cost for site module inventory [EUR/(m3*day)]."""

    # ---- Objective 2 weights ----------------------------------------
    alpha_fac: float = 0.25
    """alpha_fac: duration weight for factory stage [-]. Default 0.25."""

    alpha_wh: float = 0.25
    """alpha_wh: duration weight for warehouse stage [-]. Default 0.25."""

    alpha_site: float = 1.0
    """alpha_site: duration weight for on-site stage [-]. Default 1.0."""


# ---------------------------------------------------------------------------
# T_max derivation
# ---------------------------------------------------------------------------

def derive_t_max(
    sd_module_ids: list[str],
    sd_group_ids: list[str],
    sd_d_p: dict[str, int],
    sd_levels: list[int],
    kappa: float,
    L_bar: int,
    e_fac: float,
    W_bar: int,
    e_site: float,
    C_bar: int,
    L_A: int,
    L_B: int,
    n_slices: int,
    buffer_days: int = 5,
) -> int:
    """
    Compute a conservative upper bound T_max for the planning horizon.

    The bound decomposes the project into three sequential phases:

    1. Plate cutting:   ceil(sum_p D_p / (kappa * L_bar))
    2. Module welding:  ceil(N_total * e_fac / W_bar)
       where N_total = |M| * n_slices
    3. On-site assembly: |L| * n_slices * 1 day/level/slice (daily precedence)

    Lead times L_A, L_B are added once each. A buffer is added to ensure
    strict feasibility.

    This formula is a *conservative upper bound*, not a tight estimate.
    The parameter T_max is exposed on ModelParameters and can be overridden.

    Parameters
    ----------
    sd_module_ids : list of str
        Module type labels.
    sd_group_ids : list of str
        Group labels.
    sd_d_p : dict
        D_p: total plate demand per group.
    sd_levels : list of int
        Sorted installation levels.
    kappa : float
        Cutting capacity per line [plates/day].
    L_bar : int
        Max production lines.
    e_fac : float
        Factory effort per module [welder-days].
    W_bar : int
        Max welders.
    e_site : float
        Site effort per module [crew-days].
    C_bar : int
        Max assembly crew.
    L_A, L_B : int
        Lead times [days].
    n_slices : int
        Number of slices in the full structure. Must equal N_m from the
        data file (one instance of each module type per slice) — never
        a literal.
    buffer_days : int, optional
        Extra days appended for strict feasibility (default 5).

    Returns
    -------
    int
        Conservative upper bound for T_max [days].
    """
    n_modules = len(sd_module_ids)
    n_total   = n_modules * n_slices   # one instance per module type per slice

    # Phase 1: cutting (total plates = sum_p D_p)
    total_plates   = sum(sd_d_p.values())
    cutting_days   = math.ceil(total_plates / (kappa * L_bar))

    # Phase 2: factory welding
    welding_days   = math.ceil(n_total * e_fac / W_bar)

    # Phase 3: on-site (precedence minimum: |L| days per slice, sequential)
    n_levels       = len(sd_levels)
    assembly_days  = n_levels * n_slices

    t_max = cutting_days + L_A + welding_days + L_B + assembly_days + buffer_days
    return max(t_max, n_levels * n_slices + buffer_days)


# ---------------------------------------------------------------------------
# Default parameters factory
# ---------------------------------------------------------------------------

def default_parameters(sd: object, buffer_days: int = 10) -> ModelParameters:
    """
    Build a ModelParameters instance with default values calibrated
    to the given StructureData object *sd*.

    Capacities are sized to guarantee a feasible solution exists:
      - mu_A and mu_B <= smallest module volume (single-module dispatch legal)
      - kappa*L_bar large enough to clear all plates within T_max/2
      - Q_fac, Q_wh, Q_st set to max module volumes x small buffer
        (finite but non-binding by default -- can be tightened for stress tests)

    Parameters
    ----------
    sd : StructureData
        Populated structural data object (from load_structure_data).
    buffer_days : int, optional
        Days added to T_max beyond the minimum bound (default 10).

    Returns
    -------
    ModelParameters
        All fields set; T_max computed by derive_t_max.
    """
    # Smallest single-module volume for mu calibration
    min_v_mod   = min(sd.v_mod_m3.values())
    max_v_mod   = max(sd.v_mod_m3.values())
    total_v_mod = sum(sd.v_mod_m3[m] * sd.n_m for m in sd.module_ids)

    params = ModelParameters()

    # Minimum truck loads: allow any single-module dispatch
    # من اینو بعدا به یه ضریب بزرگتر از 1 تغییر میدم.
    params.mu_A = min_v_mod * 0.5
    params.mu_B = min_v_mod * 0.5

    # Truck capacities: comfortably above max module volume
    params.q_A = max_v_mod * 2.0
    params.q_B = max_v_mod * 2.0

    # Inventory caps: hold a reasonable fraction of the total stock
    # پلیت اینونتوری باید درصدی از حجم پلیت ها باشه نه ماژول خب. درصدشو خیلی کم میکنم
    params.Q_fac = total_v_mod * 0.1   # plate inventory ~ 10% of all modules
    params.Q_wh  = total_v_mod * 0.4   # warehouse ~ 40%
    params.Q_st  = total_v_mod * 0.4   # site ~ 40%

    # Compute T_max (n_slices = N_m from the data file, never a literal)
    params.T_max = derive_t_max(
        sd_module_ids=sd.module_ids,
        sd_group_ids=sd.group_ids,
        sd_d_p=sd.d_p,
        sd_levels=sd.levels,
        kappa=params.kappa,
        L_bar=params.L_bar,
        e_fac=params.e_fac,
        W_bar=params.W_bar,
        e_site=params.e_site,
        C_bar=params.C_bar,
        L_A=params.L_A,
        L_B=params.L_B,
        n_slices=sd.n_m,
        buffer_days=buffer_days,
    )

    return params


# ---------------------------------------------------------------------------
# Manual override layer (highest precedence)
# ---------------------------------------------------------------------------

def make_parameters(
    sd: object,
    buffer_days: int = 10,
    overrides: dict[str, object] | None = None,
) -> ModelParameters:
    """
    Build ModelParameters with explicit per-run override support.

    Precedence order (highest wins):
        1. manual override  — any entry in *overrides*
        2. derived          — values computed from the data by
                              default_parameters() / derive_t_max()
        3. default          — ModelParameters field defaults

    derive_t_max() and default_parameters() are used unchanged; this
    function only layers overrides on top of their result. If any
    T_max *input* (kappa, L_bar, e_fac, W_bar, e_site, C_bar, L_A, L_B)
    is overridden but ``T_max`` itself is not, T_max is re-derived from
    the overridden inputs so the planning horizon stays consistent with
    them. An explicit ``overrides["T_max"]`` always wins.

    Parameters
    ----------
    sd : StructureData
        Populated structural data object (from load_structure_data).
    buffer_days : int, optional
        Days added to T_max beyond the minimum bound (default 10).
    overrides : dict or None, optional
        Mapping of ModelParameters field name → value, applied with
        highest precedence. Unknown field names raise KeyError so a
        typo cannot silently fall back to a default.

    Returns
    -------
    ModelParameters

    Raises
    ------
    KeyError
        If *overrides* contains a name that is not a ModelParameters
        field.
    """
    params = default_parameters(sd, buffer_days=buffer_days)
    if not overrides:
        return params

    valid_fields = {f.name for f in fields(ModelParameters)}
    unknown = sorted(set(overrides) - valid_fields)
    if unknown:
        raise KeyError(
            f"Unknown ModelParameters override(s): {unknown}. "
            f"Valid fields: {sorted(valid_fields)}"
        )

    for name, value in overrides.items():
        setattr(params, name, value)

    if "T_max" not in overrides:
        params.T_max = derive_t_max(
            sd_module_ids=sd.module_ids,
            sd_group_ids=sd.group_ids,
            sd_d_p=sd.d_p,
            sd_levels=sd.levels,
            kappa=params.kappa,
            L_bar=params.L_bar,
            e_fac=params.e_fac,
            W_bar=params.W_bar,
            e_site=params.e_site,
            C_bar=params.C_bar,
            L_A=params.L_A,
            L_B=params.L_B,
            n_slices=sd.n_m,
            buffer_days=buffer_days,
        )

    return params


# ---------------------------------------------------------------------------
# Solver stopping-criteria defaults
# ---------------------------------------------------------------------------

@dataclass
class SolverSettings:
    """
    Stopping criteria for the exact solver (CBC).

    Defaults are calibrated for dummy-dataset verification runs:

    - ``mip_gap = 0.0`` requires a *proven* optimum. Verification runs
      exist to certify the formulation, and the scaling study measures
      time-to-proven-optimality; a nonzero default gap would let the
      solver stop at sub-optimal incumbents, masking small formulation
      errors and contaminating the scaling curve.
    - ``time_limit_s = 600.0`` (10 minutes) is generous for the dummy
      instances (which solve in seconds) yet bounded, so a scaling-study
      run that blows up terminates and gets logged with a time-limit
      termination condition instead of stalling the whole sweep.

    Either criterion can be disabled by setting it to ``None``
    (no time cap / require exact optimality).

    Precedence (same contract as make_parameters): a value passed
    manually per run > a SolverSettings instance built for the session
    > these class defaults.
    """

    time_limit_s: float | None = 600.0
    """Wall-clock time limit per solve [s]. None disables the limit."""

    mip_gap: float | None = 0.0
    """Relative MIP gap at which the solver may stop. None or 0.0
    requires a proven optimum."""


DEFAULT_SOLVER_SETTINGS = SolverSettings()
"""Module-level defaults consumed by GridshellMILP.solve() when the
caller does not pass explicit stopping criteria."""


def make_solver_settings(
    overrides: dict[str, object] | None = None,
) -> SolverSettings:
    """
    Build SolverSettings with explicit override support.

    Same precedence contract as make_parameters():
    manual override > default.

    Parameters
    ----------
    overrides : dict or None, optional
        Mapping of SolverSettings field name → value. Unknown names
        raise KeyError.

    Returns
    -------
    SolverSettings
    """
    settings = SolverSettings()
    if not overrides:
        return settings

    valid_fields = {f.name for f in fields(SolverSettings)}
    unknown = sorted(set(overrides) - valid_fields)
    if unknown:
        raise KeyError(
            f"Unknown SolverSettings override(s): {unknown}. "
            f"Valid fields: {sorted(valid_fields)}"
        )
    for name, value in overrides.items():
        setattr(settings, name, value)
    return settings
