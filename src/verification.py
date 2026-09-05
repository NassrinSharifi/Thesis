"""
Post-solve constraint verification and schedule extraction for GridshellMILP.

Every constraint from formulation/main.tex is independently re-derived from
raw variable values (not the solver's feasibility flag). Each check prints
PASS or FAIL with the offending index and value.

The module also provides helpers to extract stage spans, inventory
trajectories, and resource-usage series from a solved Pyomo model,
suitable for plotting in the verification notebook.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Standard library
# ---------------------------------------------------------------------------
from dataclasses import dataclass, field
from typing import Any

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
# Result containers
# ---------------------------------------------------------------------------

@dataclass
class VerificationReport:
    """Collected PASS/FAIL results for all constraint checks."""

    checks: list[dict[str, Any]] = field(default_factory=list)

    def record(self, name: str, passed: bool, details: str = "") -> None:
        """
        Record a single check result.

        Parameters
        ----------
        name : str
            Constraint or check label.
        passed : bool
            True if the check passed.
        details : str, optional
            Failure detail string; empty for passing checks.
        """
        status = "PASS" if passed else "FAIL"
        self.checks.append({"name": name, "status": status, "details": details})
        symbol = "✓" if passed else "✗"
        msg = f"  [{symbol}] {name}: {status}"
        if not passed:
            msg += f"\n      → {details}"
        print(msg)

    @property
    def all_passed(self) -> bool:
        """True if every recorded check passed."""
        return all(c["status"] == "PASS" for c in self.checks)

    def summary(self) -> str:
        """One-line summary string."""
        n_pass = sum(1 for c in self.checks if c["status"] == "PASS")
        n_fail = len(self.checks) - n_pass
        return f"Verification: {n_pass}/{len(self.checks)} PASS, {n_fail} FAIL"


@dataclass
class SolvedSchedule:
    """
    Extracted scalar values from a solved Pyomo model.

    All index keys are the same Python objects (str labels, ints) as used
    in StructureData and the Pyomo sets.
    """
    # Objective values
    f1: float = 0.0
    f2: float = 0.0

    # Day-indexed series (dict: t → value)
    n_L: dict[int, int]        = field(default_factory=dict)
    g_W: dict[int, int]        = field(default_factory=dict)
    n_A: dict[int, int]        = field(default_factory=dict)
    n_B: dict[int, int]        = field(default_factory=dict)
    g_C: dict[int, int]        = field(default_factory=dict)
    w: dict[int, int]          = field(default_factory=dict)
    u_P: dict[int, int]        = field(default_factory=dict)
    u_A: dict[int, int]        = field(default_factory=dict)
    u_B: dict[int, int]        = field(default_factory=dict)

    # (p, t) indexed
    q_pt: dict[tuple, int]     = field(default_factory=dict)
    I_pl: dict[tuple, int]     = field(default_factory=dict)
    z: dict[tuple, int]        = field(default_factory=dict)
    sigma: dict[tuple, int]    = field(default_factory=dict)

    # (m, t) indexed
    y_mt: dict[tuple, int]     = field(default_factory=dict)
    I_FM: dict[tuple, int]     = field(default_factory=dict)
    s_A: dict[tuple, int]      = field(default_factory=dict)
    I_WH: dict[tuple, int]     = field(default_factory=dict)
    s_B: dict[tuple, int]      = field(default_factory=dict)
    I_ST: dict[tuple, int]     = field(default_factory=dict)

    # (m, k, t) indexed
    x: dict[tuple, int]        = field(default_factory=dict)

    # (m, k) indexed
    c_mk: dict[tuple, float]   = field(default_factory=dict)

    # (k, l) indexed
    Gamma: dict[tuple, float]  = field(default_factory=dict)

    # Stage variables
    S_fac: float  = 0.0
    F_fac: float  = 0.0
    Delta_fac: float = 0.0
    S_wh: float   = 0.0
    F_wh: float   = 0.0
    Delta_wh: float  = 0.0
    S_site: float = 0.0
    F_site: float = 0.0
    Delta_site: float = 0.0


# ---------------------------------------------------------------------------
# Extraction
# ---------------------------------------------------------------------------

def _val(var, default: float = float("nan")) -> float:
    """
    Value of a Pyomo variable, or *default* if it was never assigned.

    A variable stays unassigned (value None) when every constraint that
    references it was deactivated for the solve — e.g. the stage-timing
    block (u, zeta, S, F, Delta) in a cost-only solve; see
    GridshellMILP._apply_objective_mode.
    """
    v = var.value
    return default if v is None else float(v)


def _int_val(var, default: int = 0) -> int:
    """Integer-rounded variable value; *default* if never assigned."""
    v = var.value
    return default if v is None else int(round(float(v)))


def extract_schedule(
    model: pyo.ConcreteModel,
    sd: StructureData,
    params: ModelParameters,
    active_objective: str = "F1",
) -> SolvedSchedule:
    """
    Extract all variable values from a solved Pyomo model into a plain
    Python SolvedSchedule object.

    Parameters
    ----------
    model : pyo.ConcreteModel
        A fully solved GridshellMILP Pyomo model.
    sd : StructureData
        Structural data (used for set labels).
    params : ModelParameters
        Model parameters.
    active_objective : str, optional
        "F1" or "F2" — which objective was active (used to read the value).

    Returns
    -------
    SolvedSchedule

    Notes
    -----
    Timing bookkeeping variables (u, zeta, S, F, Delta) are unassigned
    after a cost-only solve because their constraint block is
    deactivated (see GridshellMILP._apply_objective_mode). Indicator
    series then default to 0 and stage scalars to NaN; use
    compute_true_spans() for stage spans valid in every solve mode.
    """
    T    = list(range(1, params.T_max + 1))
    M    = sd.module_ids
    K    = list(range(1, sd.n_m + 1))   # derived from data, never {1,2}
    P    = sd.group_ids
    L    = sd.levels

    s = SolvedSchedule()

    # Objective values (both, regardless of which was active). F2_expr
    # references the stage-duration variables, which are unassigned
    # after a cost-only solve because their constraint block was
    # deactivated. Test for that explicitly rather than letting
    # pyo.value() raise: the exception path works, but Pyomo logs a
    # spurious ERROR line on the way out that reads like a failure.
    def _safe(expr, guard_vars=()) -> float:
        if any(v.value is None for v in guard_vars):
            return float("nan")
        try:
            return float(pyo.value(expr))
        except Exception:
            return float("nan")

    s.f1 = _safe(model.F1_expr)
    s.f2 = _safe(model.F2_expr,
                 (model.Delta_fac, model.Delta_wh, model.Delta_site))

    # Day-indexed scalars
    for t in T:
        s.n_L[t]  = _int_val(model.n_L[t])
        s.g_W[t]  = _int_val(model.g_W[t])
        s.n_A[t]  = _int_val(model.n_A[t])
        s.n_B[t]  = _int_val(model.n_B[t])
        s.g_C[t]  = _int_val(model.g_C[t])
        s.w[t]    = _int_val(model.w[t])
        s.u_P[t]  = _int_val(model.u_P[t])
        s.u_A[t]  = _int_val(model.u_A[t])
        s.u_B[t]  = _int_val(model.u_B[t])

    # (p, t) indexed
    for p in P:
        for t in T:
            s.q_pt[(p, t)]  = _int_val(model.q_pt[p, t])
            s.I_pl[(p, t)]  = _int_val(model.I_pl[p, t])
            s.z[(p, t)]     = _int_val(model.z[p, t])
            s.sigma[(p, t)] = _int_val(model.sigma[p, t])

    # (m, t) indexed
    for mod in M:
        for t in T:
            s.y_mt[(mod, t)] = _int_val(model.y_mt[mod, t])
            s.I_FM[(mod, t)] = _int_val(model.I_FM[mod, t])
            s.s_A[(mod, t)]  = _int_val(model.s_A[mod, t])
            s.I_WH[(mod, t)] = _int_val(model.I_WH[mod, t])
            s.s_B[(mod, t)]  = _int_val(model.s_B[mod, t])
            s.I_ST[(mod, t)] = _int_val(model.I_ST[mod, t])

    # (m, k, t) indexed
    for mod in M:
        for k in K:
            for t in T:
                s.x[(mod, k, t)] = _int_val(model.x[mod, k, t])

    # (m, k) indexed
    for mod in M:
        for k in K:
            s.c_mk[(mod, k)] = _val(model.c_mk[mod, k])

    # (k, l) indexed
    for k in K:
        for lv in L:
            s.Gamma[(k, lv)] = _val(model.Gamma[k, lv])

    # Stage variables (NaN when the timing block was deactivated)
    s.S_fac      = _val(model.S_fac)
    s.F_fac      = _val(model.F_fac)
    s.Delta_fac  = _val(model.Delta_fac)
    s.S_wh       = _val(model.S_wh)
    s.F_wh       = _val(model.F_wh)
    s.Delta_wh   = _val(model.Delta_wh)
    s.S_site     = _val(model.S_site)
    s.F_site     = _val(model.F_site)
    s.Delta_site = _val(model.Delta_site)

    return s


# ---------------------------------------------------------------------------
# True span computation (valid in every solve mode)
# ---------------------------------------------------------------------------

def compute_true_spans(
    sch: SolvedSchedule,
    sd: StructureData,
    params: ModelParameters,
) -> dict[str, dict[str, float]]:
    """
    Derive stage start, end, and duration from the *physical* decision
    variables (q_pt, s_A, s_B, x) only.

    The timing bookkeeping variables (u, zeta, S, F, Delta, and the
    terminal Gamma) are pinned by objective pressure only when F2 is
    active; in a cost-only solve they are deactivated entirely (see
    GridshellMILP._apply_objective_mode) and would be arbitrary. This
    function therefore never reads them — spans are exact derived
    quantities in every solve mode (F1-only, F2-only).

    Semantics match C28-C30 of formulation/main.tex:
      - factory   : first cutting day → last Path A dispatch day (C28b)
      - warehouse : first Path A arrival day (dispatch + L_A, C29a)
                    → last Path B dispatch day (C29b)
      - site      : first Path B dispatch day (C30a, as written: no
                    +L_B) → last assembly day (= Γ_{max K, max L} when
                    tight, C30b)

    Parameters
    ----------
    sch : SolvedSchedule
        Extracted schedule values.
    sd : StructureData
        Structural data.
    params : ModelParameters
        Model parameters.

    Returns
    -------
    dict of str → dict
        Keys: "factory", "warehouse", "site".
        Values: {"start": float, "end": float, "duration": float}.
    """
    T = list(range(1, params.T_max + 1))
    M = sd.module_ids
    P = sd.group_ids
    K = list(range(1, sd.n_m + 1))

    prod_days  = [t for t in T
                  if sum(sch.q_pt[(p, t)] for p in P) > 0]
    shipA_days = [t for t in T
                  if sum(sch.s_A[(mod, t)] for mod in M) > 0]
    shipB_days = [t for t in T
                  if sum(sch.s_B[(mod, t)] for mod in M) > 0]
    asm_days   = [t for t in T
                  if sum(sch.x[(mod, k, t)] for mod in M for k in K) > 0]

    # Factory: first cutting day → last Path A dispatch day
    s_fac_true = float(min(prod_days))  if prod_days  else 0.0
    f_fac_true = float(max(shipA_days)) if shipA_days else s_fac_true

    # Warehouse: first Path A arrival (dispatch + L_A) → last Path B dispatch
    s_wh_true = float(min(shipA_days) + params.L_A) if shipA_days else 0.0
    f_wh_true = float(max(shipB_days)) if shipB_days else s_wh_true

    # Site: first Path B dispatch → last assembly day
    s_site_true = float(min(shipB_days)) if shipB_days else 0.0
    f_site_true = float(max(asm_days))   if asm_days   else s_site_true

    return {
        "factory": {
            "start":    s_fac_true,
            "end":      f_fac_true,
            "duration": f_fac_true - s_fac_true + 1,
        },
        "warehouse": {
            "start":    s_wh_true,
            "end":      f_wh_true,
            "duration": f_wh_true - s_wh_true + 1,
        },
        "site": {
            "start":    s_site_true,
            "end":      f_site_true,
            "duration": f_site_true - s_site_true + 1,
        },
    }


def weighted_duration(
    spans: dict[str, dict[str, float]],
    params: ModelParameters,
) -> float:
    """
    Derived F2 value from physically-derived spans.

    Computes alpha_fac*Delta_fac + alpha_wh*Delta_wh +
    alpha_site*Delta_site (Obj.2) using compute_true_spans() output, so
    a meaningful duration value can be reported even for cost-only
    solves in which the F2 expression itself is undefined.

    Parameters
    ----------
    spans : dict
        Output of compute_true_spans().
    params : ModelParameters
        Model parameters (alpha weights).

    Returns
    -------
    float
        Weighted stage duration [days].
    """
    return (params.alpha_fac  * spans["factory"]["duration"]
            + params.alpha_wh   * spans["warehouse"]["duration"]
            + params.alpha_site * spans["site"]["duration"])


def compare_stage_vars_to_derived(
    sch: SolvedSchedule,
    spans: dict[str, dict[str, float]],
    params: ModelParameters,
    tol: float = 1e-4,
) -> list[str]:
    """
    Cross-check MILP stage variables against physically-derived spans.

    Only meaningful after a solve in which F2 carried positive weight
    (the stage variables are deactivated/arbitrary otherwise). Any
    stage whose alpha weight is zero is skipped for the F/Delta
    comparison, per Assumption 9.

    Parameters
    ----------
    sch : SolvedSchedule
        Extracted schedule (stage variables populated).
    spans : dict
        Output of compute_true_spans() for the same solution.
    params : ModelParameters
        Model parameters (alpha weights).
    tol : float, optional
        Comparison tolerance (default 1e-4).

    Returns
    -------
    list of str
        Human-readable mismatch descriptions; empty if consistent.
    """
    mismatches: list[str] = []

    def _check(label: str, var_value: float, derived: float) -> None:
        if abs(var_value - derived) > tol:
            mismatches.append(
                f"{label}: MILP var={var_value:.2f}, derived={derived:.2f}"
            )

    _check("S_fac",  sch.S_fac,  spans["factory"]["start"])
    _check("S_wh",   sch.S_wh,   spans["warehouse"]["start"])
    _check("S_site", sch.S_site, spans["site"]["start"])
    if params.alpha_fac > 0:
        _check("F_fac",     sch.F_fac,     spans["factory"]["end"])
        _check("Delta_fac", sch.Delta_fac, spans["factory"]["duration"])
    if params.alpha_wh > 0:
        _check("F_wh",     sch.F_wh,     spans["warehouse"]["end"])
        _check("Delta_wh", sch.Delta_wh, spans["warehouse"]["duration"])
    _check("F_site",     sch.F_site,     spans["site"]["end"])
    _check("Delta_site", sch.Delta_site, spans["site"]["duration"])

    return mismatches


# ---------------------------------------------------------------------------
# Constraint verification
# ---------------------------------------------------------------------------

def verify_all(
    sch: SolvedSchedule,
    sd: StructureData,
    params: ModelParameters,
    tol: float = 1e-4,
) -> VerificationReport:
    """
    Independently re-derive every constraint from formulation/main.tex
    using raw extracted variable values.

    Parameters
    ----------
    sch : SolvedSchedule
        Extracted schedule values.
    sd : StructureData
        Structural data.
    params : ModelParameters
        Model parameters.
    tol : float, optional
        Numerical tolerance for floating-point comparisons (default 1e-4).

    Returns
    -------
    VerificationReport
        All PASS/FAIL results with details for any failure.
    """
    rep = VerificationReport()
    T   = list(range(1, params.T_max + 1))
    M   = sd.module_ids
    K   = list(range(1, sd.n_m + 1))   # derived from data, never {1,2}
    P   = sd.group_ids
    L   = sd.levels
    min_L = min(L)
    max_L = max(L)
    min_K = min(K)

    print("\n" + "=" * 60)
    print("CONSTRAINT VERIFICATION")
    print("=" * 60)

    # ---- C1: cutting capacity -----------------------------------------------
    fails_C1 = []
    for t in T:
        lhs = sum(sch.q_pt[(p, t)] for p in P)
        rhs = params.kappa * sch.n_L[t]
        if lhs > rhs + tol:
            fails_C1.append(f"t={t}: {lhs:.1f} > {rhs:.1f}")
    rep.record("C1 cutting capacity", len(fails_C1) == 0,
               "; ".join(fails_C1[:3]))

    # ---- C2: total plates cut = D_p ------------------------------------------
    fails_C2 = []
    for p in P:
        total = sum(sch.q_pt[(p, t)] for t in T)
        d_p   = sd.d_p[p]
        if abs(total - d_p) > tol:
            fails_C2.append(f"p={p}: cut={total}, D_p={d_p}")
    rep.record("C2 plate demand satisfaction", len(fails_C2) == 0,
               "; ".join(fails_C2[:3]))

    # ---- C3: plate inventory balance -----------------------------------------
    fails_C3 = []
    for p in P:
        for t in T:
            prev = 0 if t == 1 else sch.I_pl[(p, t - 1)]
            cons = sum(sd.a_mp[(mod, p)] * sch.y_mt[(mod, t)] for mod in M)
            expected = prev + sch.q_pt[(p, t)] - cons
            if abs(sch.I_pl[(p, t)] - expected) > tol:
                fails_C3.append(
                    f"p={p},t={t}: I_pl={sch.I_pl[(p,t)]}, expected={expected:.1f}"
                )
    rep.record("C3 plate inventory balance", len(fails_C3) == 0,
               "; ".join(fails_C3[:3]))

    # ---- C4: plate inventory volume capacity ---------------------------------
    fails_C4 = []
    for t in T:
        vol = sum(sd.v_pl_m3[p] * sch.I_pl[(p, t)] for p in P)
        if vol > params.Q_fac + tol:
            fails_C4.append(f"t={t}: {vol:.4f} m³ > Q_fac={params.Q_fac}")
    rep.record("C4 plate inventory capacity", len(fails_C4) == 0,
               "; ".join(fails_C4[:3]))

    # ---- CS1a/CS1b: z-linking -----------------------------------------------
    fails_CS1 = []
    for p in P:
        for t in T:
            # CS1a: z ≤ q
            if sch.z[(p, t)] > sch.q_pt[(p, t)] + tol:
                fails_CS1.append(f"CS1a p={p},t={t}: z={sch.z[(p,t)]}>q={sch.q_pt[(p,t)]}")
            # CS1b: q ≤ D_p * z
            if sch.q_pt[(p, t)] > sd.d_p[p] * sch.z[(p, t)] + tol:
                fails_CS1.append(f"CS1b p={p},t={t}: q={sch.q_pt[(p,t)]}>D_p*z")
    rep.record("CS1a/CS1b z-linking", len(fails_CS1) == 0,
               "; ".join(fails_CS1[:3]))

    # ---- CS2/CS3: setup detection -------------------------------------------
    fails_CS2 = []
    for p in P:
        # CS3: t=1
        if sch.sigma[(p, 1)] < sch.z[(p, 1)] - tol:
            fails_CS2.append(f"CS3 p={p}: sigma_1={sch.sigma[(p,1)]}<z_1={sch.z[(p,1)]}")
        # CS2: t > 1
        for t in T[1:]:
            lb = sch.z[(p, t)] - sch.z[(p, t - 1)]
            if sch.sigma[(p, t)] < lb - tol:
                fails_CS2.append(f"CS2 p={p},t={t}: sigma={sch.sigma[(p,t)]}<{lb:.0f}")
    rep.record("CS2/CS3 setup detection", len(fails_CS2) == 0,
               "; ".join(fails_CS2[:3]))

    # ---- C5: cumulative welder effort pool ----------------------------------
    fails_C5 = []
    for t in T:
        lhs = params.e_fac * sum(
            sch.y_mt[(mod, tau)] for mod in M for tau in T if tau <= t
        )
        rhs = sum(sch.g_W[tau] for tau in T if tau <= t)
        if lhs > rhs + tol:
            fails_C5.append(f"t={t}: effort={lhs:.2f}>welders={rhs:.2f}")
    rep.record("C5 cumulative welder effort", len(fails_C5) == 0,
               "; ".join(fails_C5[:3]))

    # ---- C6: module demand --------------------------------------------------
    fails_C6 = []
    for mod in M:
        total = sum(sch.y_mt[(mod, t)] for t in T)
        if abs(total - sd.n_m) > tol:
            fails_C6.append(f"mod={mod}: y_total={total}, N_m={sd.n_m}")
    rep.record("C6 module demand satisfaction", len(fails_C6) == 0,
               "; ".join(fails_C6[:3]))

    # ---- C7: factory finished-module buffer balance -------------------------
    fails_C7 = []
    for mod in M:
        for t in T:
            prev = 0 if t == 1 else sch.I_FM[(mod, t - 1)]
            exp  = prev + sch.y_mt[(mod, t)] - sch.s_A[(mod, t)]
            if abs(sch.I_FM[(mod, t)] - exp) > tol:
                fails_C7.append(f"mod={mod},t={t}: I_FM={sch.I_FM[(mod,t)]},exp={exp}")
    rep.record("C7 finished-module buffer balance", len(fails_C7) == 0,
               "; ".join(fails_C7[:3]))

    # ---- C8/C9: Path A capacity & min load ----------------------------------
    fails_C8C9 = []
    for t in T:
        vol = sum(sd.v_mod_m3[mod] * sch.s_A[(mod, t)] for mod in M)
        # C8 upper
        if vol > params.q_A * sch.n_A[t] + tol:
            fails_C8C9.append(f"C8 t={t}: vol={vol:.3f}>q_A*n_A={params.q_A*sch.n_A[t]:.3f}")
        # C9 lower (only if trucks dispatched)
        if sch.n_A[t] > 0 and vol < params.mu_A * sch.n_A[t] - tol:
            fails_C8C9.append(f"C9 t={t}: vol={vol:.3f}<mu_A*n_A={params.mu_A*sch.n_A[t]:.3f}")
    rep.record("C8/C9 Path A truck capacity & min load", len(fails_C8C9) == 0,
               "; ".join(fails_C8C9[:3]))

    # ---- C10: warehouse inventory balance -----------------------------------
    fails_C10 = []
    for mod in M:
        for t in T:
            prev = 0 if t == 1 else sch.I_WH[(mod, t - 1)]
            L_A  = params.L_A
            arr  = sch.s_A[(mod, t - L_A)] if t > L_A else 0
            exp  = prev + arr - sch.s_B[(mod, t)]
            if abs(sch.I_WH[(mod, t)] - exp) > tol:
                fails_C10.append(
                    f"mod={mod},t={t}: I_WH={sch.I_WH[(mod,t)]},exp={exp}"
                )
    rep.record("C10 warehouse inventory balance", len(fails_C10) == 0,
               "; ".join(fails_C10[:3]))

    # ---- C11: warehouse volume capacity -------------------------------------
    fails_C11 = []
    for t in T:
        vol = sum(sd.v_mod_m3[mod] * sch.I_WH[(mod, t)] for mod in M)
        if vol > params.Q_wh + tol:
            fails_C11.append(f"t={t}: {vol:.3f}>Q_wh={params.Q_wh}")
    rep.record("C11 warehouse capacity", len(fails_C11) == 0,
               "; ".join(fails_C11[:3]))

    # ---- C12/C13: Path B capacity & min load --------------------------------
    fails_C12C13 = []
    for t in T:
        vol = sum(sd.v_mod_m3[mod] * sch.s_B[(mod, t)] for mod in M)
        if vol > params.q_B * sch.n_B[t] + tol:
            fails_C12C13.append(f"C12 t={t}: vol={vol:.3f}>q_B*n_B")
        if sch.n_B[t] > 0 and vol < params.mu_B * sch.n_B[t] - tol:
            fails_C12C13.append(f"C13 t={t}: vol={vol:.3f}<mu_B*n_B")
    rep.record("C12/C13 Path B truck capacity & min load", len(fails_C12C13) == 0,
               "; ".join(fails_C12C13[:3]))

    # ---- C15: site inventory balance ----------------------------------------
    fails_C15 = []
    for mod in M:
        for t in T:
            prev = 0 if t == 1 else sch.I_ST[(mod, t - 1)]
            L_B  = params.L_B
            arr  = sch.s_B[(mod, t - L_B)] if t > L_B else 0
            asm  = sum(sch.x[(mod, k, t)] for k in K)
            exp  = prev + arr - asm
            if abs(sch.I_ST[(mod, t)] - exp) > tol:
                fails_C15.append(
                    f"mod={mod},t={t}: I_ST={sch.I_ST[(mod,t)]},exp={exp}"
                )
    rep.record("C15 site inventory balance", len(fails_C15) == 0,
               "; ".join(fails_C15[:3]))

    # ---- C16: site inventory volume capacity --------------------------------
    fails_C16 = []
    for t in T:
        vol = sum(sd.v_mod_m3[mod] * sch.I_ST[(mod, t)] for mod in M)
        if vol > params.Q_st + tol:
            fails_C16.append(f"t={t}: {vol:.3f}>Q_st={params.Q_st}")
    rep.record("C16 site inventory capacity", len(fails_C16) == 0,
               "; ".join(fails_C16[:3]))

    # ---- Physical: site inventory ≥ 0 (no assembly before delivery) ---------
    neg_inv = [
        f"mod={mod},t={t}: I_ST={sch.I_ST[(mod,t)]}"
        for mod in M for t in T
        if sch.I_ST[(mod, t)] < -tol
    ]
    rep.record("Physical: site inventory ≥ 0 (no asm before delivery)",
               len(neg_inv) == 0, "; ".join(neg_inv[:3]))

    # ---- C17: each (m,k) assembled exactly once -----------------------------
    fails_C17 = []
    for mod in M:
        for k in K:
            total = sum(sch.x[(mod, k, t)] for t in T)
            if abs(total - 1) > tol:
                fails_C17.append(f"(m={mod},k={k}): sum={total}")
    rep.record("C17 each instance assembled once", len(fails_C17) == 0,
               "; ".join(fails_C17[:3]))

    # ---- C18: cumulative crew effort pool -----------------------------------
    fails_C18 = []
    for t in T:
        lhs = params.e_site * sum(
            sch.x[(mod, k, tau)]
            for mod in M for k in K for tau in T if tau <= t
        )
        rhs = sum(sch.g_C[tau] for tau in T if tau <= t)
        if lhs > rhs + tol:
            fails_C18.append(f"t={t}: effort={lhs:.2f}>crew={rhs:.2f}")
    rep.record("C18 cumulative crew effort", len(fails_C18) == 0,
               "; ".join(fails_C18[:3]))

    # ---- C19a: crew ≤ C_bar * w_t ------------------------------------------
    fails_C19 = [
        f"t={t}: g_C={sch.g_C[t]}>C_bar*w={params.C_bar*sch.w[t]}"
        for t in T
        if sch.g_C[t] > params.C_bar * sch.w[t] + tol
    ]
    rep.record("C19a crew bounded by crane", len(fails_C19) == 0,
               "; ".join(fails_C19[:3]))

    # ---- C21: completion day = sum_t t*x ------------------------------------
    fails_C21 = []
    for mod in M:
        for k in K:
            c_computed = sum(t * sch.x[(mod, k, t)] for t in T)
            if abs(sch.c_mk[(mod, k)] - c_computed) > tol:
                fails_C21.append(
                    f"(m={mod},k={k}): c_mk={sch.c_mk[(mod,k)]:.1f}, "
                    f"computed={c_computed:.1f}"
                )
    rep.record("C21 completion day formula", len(fails_C21) == 0,
               "; ".join(fails_C21[:3]))

    # ---- C22: Gamma ≥ c_mk for all m in M_l ---------------------------------
    fails_C22 = []
    for k in K:
        for lv in L:
            for mod in sd.level_to_modules[lv]:
                if sch.Gamma[(k, lv)] < sch.c_mk[(mod, k)] - tol:
                    fails_C22.append(
                        f"k={k},ℓ={lv},m={mod}: Γ={sch.Gamma[(k,lv)]:.1f}"
                        f"<c={sch.c_mk[(mod,k)]:.1f}"
                    )
    rep.record("C22 Gamma ≥ c_mk", len(fails_C22) == 0,
               "; ".join(fails_C22[:3]))

    # ---- C23: within-slice level precedence --------------------------------
    fails_C23 = []
    for k in K:
        for lv in L:
            if lv == min_L:
                continue
            prev_lv = sorted(lv_i for lv_i in L if lv_i < lv)[-1]
            for mod in sd.level_to_modules[lv]:
                lb = sch.Gamma[(k, prev_lv)] + 1
                if sch.c_mk[(mod, k)] < lb - tol:
                    fails_C23.append(
                        f"k={k},m={mod}@ℓ={lv}: c={sch.c_mk[(mod,k)]:.1f}<Γ_{prev_lv}+1={lb:.1f}"
                    )
    rep.record("C23 within-slice level precedence", len(fails_C23) == 0,
               "; ".join(fails_C23[:3]))

    # ---- C24: inter-slice precedence (generic over all k > min(K)) ---------
    fails_C24 = []
    for k in K:
        if k == min_K:
            continue
        lb = sch.Gamma[(k - 1, max_L)] + 1
        for mod in M:
            if sch.c_mk[(mod, k)] < lb - tol:
                fails_C24.append(
                    f"m={mod},k={k}: c_mk={sch.c_mk[(mod,k)]:.1f}"
                    f"<Γ_{{{k-1},maxL}}+1={lb:.1f}"
                )
    rep.record("C24 slice k starts after slice k-1 fully done",
               len(fails_C24) == 0, "; ".join(fails_C24[:3]))

    # ---- Physical: inter-slice ordering from c_mk directly ------------------
    # Independent of Gamma (which is only lower-bounded): the earliest
    # assembly day of slice k must strictly exceed the latest assembly
    # day of slice k-1.
    fails_slice = []
    for k in K:
        if k == min_K:
            continue
        prev_last  = max(sch.c_mk[(mod, k - 1)] for mod in M)
        this_first = min(sch.c_mk[(mod, k)] for mod in M)
        if this_first < prev_last + 1 - tol:
            fails_slice.append(
                f"k={k}: first day {this_first:.1f} < last day of "
                f"k-1 ({prev_last:.1f}) + 1"
            )
    rep.record("Physical: inter-slice ordering (c_mk)", len(fails_slice) == 0,
               "; ".join(fails_slice[:3]))

    # ---- C25/C26: crane exact assembly indicator ----------------------------
    fails_crane = []
    A_size = len(M) * sd.n_m   # |A| = |M| × |K|, derived from data
    for t in T:
        asm_count = sum(sch.x[(mod, k, t)] for mod in M for k in K)
        # C25: w ≤ asm_count
        if sch.w[t] > asm_count + tol:
            fails_crane.append(f"C25 t={t}: w=1 but no assembly")
        # C26: asm_count ≤ |A|*w
        if asm_count > A_size * sch.w[t] + tol:
            fails_crane.append(f"C26 t={t}: asm={asm_count} but w=0")
    rep.record("C25/C26 crane = exact assembly indicator", len(fails_crane) == 0,
               "; ".join(fails_crane[:3]))

    # ---- Resource caps (C31a,c,e,f,h) ---------------------------------------
    fails_caps = []
    for t in T:
        if sch.n_L[t] > params.L_bar:
            fails_caps.append(f"n_L t={t}:{sch.n_L[t]}>L_bar={params.L_bar}")
        if sch.g_W[t] > params.W_bar:
            fails_caps.append(f"g_W t={t}:{sch.g_W[t]}>W_bar={params.W_bar}")
        if sch.n_A[t] > params.N_bar_A:
            fails_caps.append(f"n_A t={t}:{sch.n_A[t]}>N_bar_A={params.N_bar_A}")
        if sch.n_B[t] > params.N_bar_B:
            fails_caps.append(f"n_B t={t}:{sch.n_B[t]}>N_bar_B={params.N_bar_B}")
        if sch.g_C[t] > params.C_bar:
            fails_caps.append(f"g_C t={t}:{sch.g_C[t]}>C_bar={params.C_bar}")
    rep.record("C31 resource caps", len(fails_caps) == 0,
               "; ".join(fails_caps[:3]))

    print("\n" + rep.summary())
    return rep
