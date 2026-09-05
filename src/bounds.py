"""
Analytic lower bounds and LP-relaxation diagnostics for GridshellMILP.

Motivation
----------
On the smallest dummy instance CBC reported a 37.8% (F1) / 80.5% (F2)
optimality gap after 5 hours, yet the incumbents are provably within a
few percent of optimal. The reported gaps are an artifact of a weak LP
relaxation, not evidence of combinatorial hardness. This module makes
that statement measurable rather than rhetorical:

    reported gap  = (incumbent - solver LP bound) / |incumbent|
    true gap      <= (incumbent - analytic bound) / |incumbent|

Every bound here is a *valid* lower bound on the corresponding
objective: it is derived from constraints of formulation/main.tex by
relaxing everything else, so no feasible solution can beat it. Bounds
are therefore safe to use as the denominator of an honest gap and as a
correctness check on any incumbent (`analytic_lb <= incumbent` must
hold for every feasible run).

All quantities are derived from StructureData / ModelParameters — no
literal tied to any particular dataset appears in this module.

References
----------
formulation/main.tex: C1, C5, C17, C18, C19a, C23, C24, C25, C26,
CS1-CS3, C8, C12, Obj.1, Obj.2.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Standard library
# ---------------------------------------------------------------------------
import math

# ---------------------------------------------------------------------------
# Third-party
# ---------------------------------------------------------------------------
import pyomo.environ as pyo

# ---------------------------------------------------------------------------
# Local
# ---------------------------------------------------------------------------
from src.data_loader import StructureData
from src.model_config import ModelParameters


# ---------------------------------------------------------------------------
# Structural minima shared by both objectives
# ---------------------------------------------------------------------------

def min_assembly_days(sd: StructureData) -> int:
    """
    Minimum number of distinct on-site assembly days.

    C23 forces a one-day gap between consecutive installation levels
    within a slice, and C24 forces slice k to start strictly after
    slice k-1 completes at all levels. Every (level, slice) pair
    therefore needs its own day, giving |L| * |K| distinct days. Since
    C25/C26 make w_t an exact assembly indicator, this is also the
    minimum number of crane-active days.

    Parameters
    ----------
    sd : StructureData
        Structural data; |L| = len(sd.levels), |K| = sd.n_m.

    Returns
    -------
    int
        Minimum count of distinct assembly days [day].
    """
    return len(sd.levels) * sd.n_m


def n_instances(sd: StructureData) -> int:
    """
    Number of physical module instances |A| = |M| x |K|.

    Parameters
    ----------
    sd : StructureData
        Structural data.

    Returns
    -------
    int
        Total module instances to assemble on site.
    """
    return len(sd.module_ids) * sd.n_m


def total_module_volume(sd: StructureData) -> float:
    """
    Total volume of all module instances in the full structure [m^3].

    Every instance travels Path A once and Path B once, so this is the
    volume each transport leg must carry.

    Parameters
    ----------
    sd : StructureData
        Structural data.

    Returns
    -------
    float
        Total module volume [m^3].
    """
    return sum(sd.v_mod_m3[mod] * sd.n_m for mod in sd.module_ids)


# ---------------------------------------------------------------------------
# F1: analytic cost lower bound
# ---------------------------------------------------------------------------

def analytic_lower_bound_f1(
    sd: StructureData,
    params: ModelParameters,
) -> dict[str, float]:
    """
    Valid lower bound on F1 (Obj.1), with a per-term breakdown.

    Each term lower-bounds one cost component of Obj.1 independently.
    The terms are additive because they price disjoint resources
    (crane days, cutting setups, Path A trucks, Path B trucks, welder
    days, crew days, line days), and the omitted holding-cost terms are
    non-negative. The sum is therefore a valid — though not necessarily
    tight — lower bound on F1.

    Derivations
    -----------
    crane    : C25/C26 make w_t exact; C23/C24 force |L|*|K| distinct
               assembly days, so sum_t w_t >= min_assembly_days.
    setups   : CS1a-CS1b force z_pt = 1 on any day group p is cut, and
               CS2/CS3 charge a setup at the first such day, so
               sum_t sigma_pt >= 1 for every group with D_p > 0.
    trucks   : C8 (resp. C12) bounds shipped volume by q^A * n^A_t; all
               module volume must cross each leg exactly once, so
               sum_t n^A_t >= ceil(V_total / q^A).
    welders  : C5 at t = T_max requires cumulative welder-days to cover
               e^fac * |A|; g^W_t is integer, so the sum is at least
               the ceiling.
    crew     : C18 at t = T_max, same argument with e^site * |A|.
    lines    : C1 summed over t requires sum_t n^L_t >= ceil(sum_p D_p
               / kappa).

    Parameters
    ----------
    sd : StructureData
        Structural data.
    params : ModelParameters
        Operational and economic parameters.

    Returns
    -------
    dict of str -> float
        Per-term contributions plus "total" [EUR]. Also carries the
        integer driver of each term under a "<term>_units" key for
        reporting.
    """
    n_a       = n_instances(sd)
    asm_days  = min_assembly_days(sd)
    v_total   = total_module_volume(sd)
    n_plates  = sum(sd.d_p.values())
    n_setups  = sum(1 for grp in sd.group_ids if sd.d_p[grp] > 0)

    crane_days   = asm_days
    trucks_a     = math.ceil(v_total / params.q_A)
    trucks_b     = math.ceil(v_total / params.q_B)
    welder_days  = math.ceil(params.e_fac * n_a)
    crew_days    = math.ceil(params.e_site * n_a)
    line_days    = math.ceil(n_plates / params.kappa)

    terms = {
        "crane":   crane_days  * params.c_cr,
        "setups":  n_setups    * params.c_su,
        "truck_A": trucks_a    * params.c_A,
        "truck_B": trucks_b    * params.c_B,
        "welders": welder_days * params.c_W,
        "crew":    crew_days   * params.c_C,
        "lines":   line_days   * params.c_L,
    }
    terms["total"] = sum(terms.values())

    terms.update({
        "crane_units":   float(crane_days),
        "setups_units":  float(n_setups),
        "truck_A_units": float(trucks_a),
        "truck_B_units": float(trucks_b),
        "welders_units": float(welder_days),
        "crew_units":    float(crew_days),
        "lines_units":   float(line_days),
    })
    return terms


# ---------------------------------------------------------------------------
# F2: analytic duration lower bound
# ---------------------------------------------------------------------------

def analytic_lower_bound_f2(
    sd: StructureData,
    params: ModelParameters,
) -> dict[str, float]:
    """
    Valid lower bound on F2 (Obj.2), with a per-stage breakdown.

    Derivations
    -----------
    Delta_site : span from the first Path B dispatch (S_site, C30a) to
                 the last assembly day (F_site, C30b). Assembly cannot
                 start before the first dispatch — a module must be on
                 site to be assembled, and with lead time L_B >= 0 the
                 dispatch precedes the arrival — so the first assembly
                 day is >= S_site. C23/C24 then force |L|*|K| distinct
                 assembly days, putting the last one at
                 >= S_site + |L|*|K| - 1. Hence
                 Delta_site >= |L|*|K| = min_assembly_days.
    Delta_wh   : span from the first Path A arrival to the last Path B
                 dispatch, >= 1 (a span is at least one day).
                 No stronger generic bound is available: if site
                 capacity Q^st admits the whole structure, every module
                 may be pre-positioned on a single day, giving
                 Delta_wh = 1 exactly. A tighter bound would have to
                 reason about Q^st and is deliberately not attempted —
                 an invalid bound would corrupt every gap computed
                 against it.
    Delta_fac  : span from the first production day to the last Path A
                 dispatch, >= 1 by the same argument.

    The bound is deliberately conservative: it assumes the most
    favourable possible overlap of the three stages. A feasible
    solution can only do worse.

    Sharpening via granularity
    --------------------------
    This bound can often be tightened after the fact using
    f2_granularity(). Each Delta_s is integer-valued at any
    integer-feasible point (F_site = Gamma equals some c_mk =
    sum_t t*x_mkt, and S_s = T_max + 1 - sum_t zeta_s is a sum of
    binaries), so F2 lives on the lattice generated by the alpha
    weights. Any lower bound may therefore be rounded up to the next
    lattice point. On the dummy instance this closes the question
    outright: CBC proved F2 >= 7.595 under a 2% tolerance, and the only
    lattice point in [7.595, 7.75] is 7.75, so the incumbent 7.75 is
    optimal even though the solver never reported it as proven.

    Parameters
    ----------
    sd : StructureData
        Structural data.
    params : ModelParameters
        Operational and economic parameters (alpha weights).

    Returns
    -------
    dict of str -> float
        "delta_fac", "delta_wh", "delta_site" minima [day] and the
        weighted "total" [day].
    """
    asm_days = min_assembly_days(sd)

    delta_site_min = float(asm_days)
    # Both upstream spans admit a single-day schedule in general (see
    # the docstring): nothing generic forbids shipping the whole
    # structure on one day when capacity allows.
    delta_wh_min   = 1.0
    delta_fac_min  = 1.0

    total = (params.alpha_fac  * delta_fac_min
             + params.alpha_wh   * delta_wh_min
             + params.alpha_site * delta_site_min)

    return {
        "delta_fac":  delta_fac_min,
        "delta_wh":   delta_wh_min,
        "delta_site": delta_site_min,
        "total":      total,
    }


def f2_granularity(params: ModelParameters) -> float:
    """
    Smallest possible spacing between distinct F2 values.

    Every stage duration is integer-valued at an integer-feasible
    point, so F2 = alpha_fac*d1 + alpha_wh*d2 + alpha_site*d3 with
    d1,d2,d3 integers: F2 lies on the lattice generated by the three
    weights. The spacing is their greatest common divisor, computed
    over a rational reconstruction of the weights.

    Returns 0.0 when the weights are not commensurable (no useful
    lattice), in which case sharpen_bound() leaves bounds untouched.

    Parameters
    ----------
    params : ModelParameters
        Model parameters supplying the alpha weights.

    Returns
    -------
    float
        Lattice spacing of F2 [day], or 0.0 if not commensurable.
    """
    from fractions import Fraction

    weights = [params.alpha_fac, params.alpha_wh, params.alpha_site]
    active  = [w for w in weights if w > 0]
    if not active:
        return 0.0
    try:
        fracs = [Fraction(w).limit_denominator(10_000) for w in active]
    except (TypeError, ValueError):
        return 0.0
    # gcd of rationals: gcd(numerators) / lcm(denominators)
    num = 0
    for f in fracs:
        num = math.gcd(num, f.numerator)
    den = 1
    for f in fracs:
        den = den * f.denominator // math.gcd(den, f.denominator)
    spacing = Fraction(num, den)
    # Reject a reconstruction that does not reproduce the weights.
    for w, f in zip(active, fracs):
        if abs(float(f) - w) > 1e-9:
            return 0.0
    return float(spacing)


def sharpen_bound(bound: float, granularity: float) -> float:
    """
    Round a lower bound up to the next attainable objective value.

    Valid whenever the objective can only take values on a lattice of
    the given spacing: no feasible solution lies strictly between two
    lattice points, so the next point up is still a valid bound.

    Parameters
    ----------
    bound : float
        A valid lower bound.
    granularity : float
        Lattice spacing (0.0 disables sharpening).

    Returns
    -------
    float
        The sharpened bound, or *bound* unchanged if granularity is 0
        or the input is not finite.
    """
    if granularity <= 0 or not math.isfinite(bound):
        return bound
    steps = math.ceil(bound / granularity - 1e-9)
    return steps * granularity


def analytic_lower_bound(
    objective: str,
    sd: StructureData,
    params: ModelParameters,
) -> float:
    """
    Total analytic lower bound for the given objective mode.

    Parameters
    ----------
    objective : {"F1", "F2", "weighted"}
        Solve mode. "weighted" has no single-objective analytic bound
        (the normalised scalarisation depends on run-specific anchors),
        so NaN is returned rather than a misleading number.
    sd : StructureData
        Structural data.
    params : ModelParameters
        Model parameters.

    Returns
    -------
    float
        Valid lower bound, or NaN when not defined for the mode.
    """
    if objective == "F1":
        return analytic_lower_bound_f1(sd, params)["total"]
    if objective == "F2":
        return analytic_lower_bound_f2(sd, params)["total"]
    return float("nan")


# ---------------------------------------------------------------------------
# LP relaxation diagnostics
# ---------------------------------------------------------------------------

def root_lp_bound(
    gm,
    objective: str,
    solver: str = "cbc",
    time_limit_s: float | None = 120.0,
) -> float:
    """
    Solve the root LP relaxation and return its objective value.

    Relaxes every integrality restriction on a *clone* of the model
    (the caller's model is left untouched) and solves the resulting LP.
    The value is exactly the bound branch-and-bound starts from, so
    comparing it against analytic_lower_bound() quantifies how much of
    the reported MIP gap is relaxation weakness rather than genuine
    hardness.

    The clone is put into the same objective mode as a real solve, so
    the deactivated stage-timing block of a cost-only run is reflected
    here too (see GridshellMILP._apply_objective_mode).

    Parameters
    ----------
    gm : GridshellMILP
        Built model wrapper.
    objective : {"F1", "F2"}
        Which objective to relax and bound.
    solver : str, optional
        Pyomo solver name (default "cbc").
    time_limit_s : float or None, optional
        Time limit for the LP solve (default 120 s). An LP of this size
        solves in well under a second; the cap only guards against a
        pathological instance.

    Returns
    -------
    float
        Root LP objective value, or NaN if the LP did not solve.

    Raises
    ------
    ValueError
        If objective is not "F1" or "F2".
    """
    if objective not in ("F1", "F2"):
        raise ValueError(f"objective must be 'F1' or 'F2', got {objective!r}")

    relaxed = gm.model.clone()

    if objective == "F1":
        relaxed.obj_F1.activate()
        relaxed.obj_F2.deactivate()
    else:
        relaxed.obj_F1.deactivate()
        relaxed.obj_F2.activate()
    if hasattr(relaxed, "obj_weighted"):
        relaxed.obj_weighted.deactivate()

    # Mirror the solve-mode constraint activation on the clone.
    f2_active = (objective == "F2")
    for name in gm.timing_constraint_names():
        con = getattr(relaxed, name)
        con.activate() if f2_active else con.deactivate()
    if f2_active:
        if pyo.value(relaxed.alpha_fac) == 0:
            relaxed.C28b.deactivate()
            relaxed.C28c.deactivate()
        if pyo.value(relaxed.alpha_wh) == 0:
            relaxed.C29b.deactivate()
            relaxed.C29c.deactivate()

    pyo.TransformationFactory("core.relax_integer_vars").apply_to(relaxed)

    s = pyo.SolverFactory(solver)
    gm._apply_stopping_criteria(s, solver, time_limit_s, None)
    try:
        s.solve(relaxed, tee=False)
        return float(pyo.value(
            relaxed.obj_F1 if objective == "F1" else relaxed.obj_F2
        ))
    except Exception:
        return float("nan")


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------

def relative_gap(incumbent: float, bound: float) -> float:
    """
    Relative gap of an incumbent against a lower bound.

    Parameters
    ----------
    incumbent : float
        Objective value of a feasible solution (upper bound).
    bound : float
        Valid lower bound.

    Returns
    -------
    float
        (incumbent - bound) / |incumbent|, or NaN if not computable.
    """
    try:
        if not math.isfinite(incumbent) or not math.isfinite(bound):
            return float("nan")
        if abs(incumbent) < 1e-12:
            return float("nan")
        return (incumbent - bound) / abs(incumbent)
    except (TypeError, ValueError):
        return float("nan")


def bound_report(
    objective: str,
    sd: StructureData,
    params: ModelParameters,
    incumbent: float,
    solver_bound: float | None = None,
    lp_bound: float | None = None,
) -> dict[str, float]:
    """
    Assemble the diagnostic comparison for one solve.

    Parameters
    ----------
    objective : {"F1", "F2"}
        Objective mode of the solve being diagnosed.
    sd : StructureData
        Structural data.
    params : ModelParameters
        Model parameters.
    incumbent : float
        Best objective value found.
    solver_bound : float or None, optional
        The solver's own lower bound at termination (from the run log).
    lp_bound : float or None, optional
        Root LP bound from root_lp_bound(), if computed.

    Returns
    -------
    dict of str -> float
        Bounds, both gaps, and the share of the reported gap explained
        by relaxation weakness.
    """
    analytic = analytic_lower_bound(objective, sd, params)

    rep = {
        "incumbent":      float(incumbent),
        "analytic_lb":    analytic,
        "solver_lb":      float("nan") if solver_bound is None else float(solver_bound),
        "root_lp_lb":     float("nan") if lp_bound is None else float(lp_bound),
        "true_gap":       relative_gap(incumbent, analytic),
        "reported_gap":   relative_gap(incumbent, solver_bound)
                          if solver_bound is not None else float("nan"),
    }

    # Fraction of the solver-reported gap that is relaxation weakness
    # rather than distance from optimality.
    if (math.isfinite(rep["reported_gap"])
            and math.isfinite(rep["true_gap"])
            and rep["reported_gap"] > 1e-12):
        rep["artifact_share"] = 1.0 - rep["true_gap"] / rep["reported_gap"]
    else:
        rep["artifact_share"] = float("nan")

    return rep


def print_bound_report(label: str, rep: dict[str, float]) -> None:
    """
    Print one bound_report() dict as an aligned block.

    Parameters
    ----------
    label : str
        Heading (e.g. "F1 (cost)").
    rep : dict
        Output of bound_report().
    """
    def _fmt(v: float, nd: int = 2) -> str:
        return "n/a" if not math.isfinite(v) else f"{v:,.{nd}f}"

    print(f"\n  {label}")
    print(f"    incumbent          : {_fmt(rep['incumbent'])}")
    print(f"    analytic lower bnd : {_fmt(rep['analytic_lb'])}")
    print(f"    root LP bound      : {_fmt(rep['root_lp_lb'])}")
    print(f"    solver lower bound : {_fmt(rep['solver_lb'])}")
    print(f"    reported gap       : {_fmt(100 * rep['reported_gap'], 1)} %")
    print(f"    TRUE gap (<=)      : {_fmt(100 * rep['true_gap'], 1)} %")
    print(f"    gap that is a relaxation artifact: "
          f"{_fmt(100 * rep['artifact_share'], 1)} %")
