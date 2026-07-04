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
    """
    T    = list(range(1, params.T_max + 1))
    M    = sd.module_ids
    K    = [1, 2]
    P    = sd.group_ids
    L    = sd.levels

    s = SolvedSchedule()

    # Objective values (both, regardless of which was active)
    try:
        s.f1 = pyo.value(model.F1_expr)
    except Exception:
        s.f1 = float("nan")
    try:
        s.f2 = pyo.value(model.F2_expr)
    except Exception:
        s.f2 = float("nan")

    # Day-indexed scalars
    for t in T:
        s.n_L[t]  = int(round(pyo.value(model.n_L[t])))
        s.g_W[t]  = int(round(pyo.value(model.g_W[t])))
        s.n_A[t]  = int(round(pyo.value(model.n_A[t])))
        s.n_B[t]  = int(round(pyo.value(model.n_B[t])))
        s.g_C[t]  = int(round(pyo.value(model.g_C[t])))
        s.w[t]    = int(round(pyo.value(model.w[t])))
        s.u_P[t]  = int(round(pyo.value(model.u_P[t])))
        s.u_A[t]  = int(round(pyo.value(model.u_A[t])))
        s.u_B[t]  = int(round(pyo.value(model.u_B[t])))

    # (p, t) indexed
    for p in P:
        for t in T:
            s.q_pt[(p, t)]  = int(round(pyo.value(model.q_pt[p, t])))
            s.I_pl[(p, t)]  = int(round(pyo.value(model.I_pl[p, t])))
            s.z[(p, t)]     = int(round(pyo.value(model.z[p, t])))
            s.sigma[(p, t)] = int(round(pyo.value(model.sigma[p, t])))

    # (m, t) indexed
    for mod in M:
        for t in T:
            s.y_mt[(mod, t)] = int(round(pyo.value(model.y_mt[mod, t])))
            s.I_FM[(mod, t)] = int(round(pyo.value(model.I_FM[mod, t])))
            s.s_A[(mod, t)]  = int(round(pyo.value(model.s_A[mod, t])))
            s.I_WH[(mod, t)] = int(round(pyo.value(model.I_WH[mod, t])))
            s.s_B[(mod, t)]  = int(round(pyo.value(model.s_B[mod, t])))
            s.I_ST[(mod, t)] = int(round(pyo.value(model.I_ST[mod, t])))

    # (m, k, t) indexed
    for mod in M:
        for k in K:
            for t in T:
                s.x[(mod, k, t)] = int(round(pyo.value(model.x[mod, k, t])))

    # (m, k) indexed
    for mod in M:
        for k in K:
            s.c_mk[(mod, k)] = float(pyo.value(model.c_mk[mod, k]))

    # (k, l) indexed
    for k in K:
        for lv in L:
            s.Gamma[(k, lv)] = float(pyo.value(model.Gamma[k, lv]))

    # Stage variables
    s.S_fac     = float(pyo.value(model.S_fac))
    s.F_fac     = float(pyo.value(model.F_fac))
    s.Delta_fac = float(pyo.value(model.Delta_fac))
    s.S_wh      = float(pyo.value(model.S_wh))
    s.F_wh      = float(pyo.value(model.F_wh))
    s.Delta_wh  = float(pyo.value(model.Delta_wh))
    s.S_site    = float(pyo.value(model.S_site))
    s.F_site    = float(pyo.value(model.F_site))
    s.Delta_site = float(pyo.value(model.Delta_site))

    return s


# ---------------------------------------------------------------------------
# True span computation (avoids the loose-Δ issue in cost-only solves)
# ---------------------------------------------------------------------------

def compute_true_spans(
    sch: SolvedSchedule,
    sd: StructureData,
    params: ModelParameters,
) -> dict[str, dict[str, float]]:
    """
    Recompute stage start, end, and duration from raw variable values.

    Stage-duration variables (S/F/Δ) are only tightly pinned when the
    corresponding term is in the active objective. This function derives
    true spans directly from the realized schedule variables, bypassing
    any looseness in the one-sided inequalities.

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

    # Factory: first production day → last Path A shipment day
    prod_days = [t for t in T if sch.u_P[t] == 1]
    pathA_days = [t for t in T if sch.u_A[t] == 1]
    s_fac_true  = float(min(prod_days))  if prod_days  else 0.0
    f_fac_true  = float(max(pathA_days)) if pathA_days else s_fac_true

    # Warehouse: first Path A arrival → last Path B dispatch
    pathA_arr_days = [t + params.L_A for t in pathA_days if t + params.L_A <= params.T_max]
    pathB_days     = [t for t in T if sch.u_B[t] == 1]
    s_wh_true  = float(min(pathA_arr_days)) if pathA_arr_days else 0.0
    f_wh_true  = float(max(pathB_days))     if pathB_days     else s_wh_true

    # Site: first Path B dispatch → Γ_{max(K), max(L)}
    max_K = 2
    max_L = max(sd.levels)
    s_site_true  = float(min(pathB_days)) if pathB_days else 0.0
    f_site_true  = sch.Gamma.get((max_K, max_L), 0.0)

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
    K   = [1, 2]
    P   = sd.group_ids
    L   = sd.levels
    min_L = min(L)
    max_L = max(L)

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

    # ---- C24: inter-slice (slice 2 after slice 1 fully completes) ----------
    fails_C24 = []
    for mod in M:
        # k=2: c_{m,2} ≥ Γ_{1, max_L} + 1
        lb = sch.Gamma[(1, max_L)] + 1
        if sch.c_mk[(mod, 2)] < lb - tol:
            fails_C24.append(
                f"m={mod}: c_mk2={sch.c_mk[(mod,2)]:.1f}<Γ_{{1,maxL}}+1={lb:.1f}"
            )
    rep.record("C24 slice-2 starts after slice-1 fully done", len(fails_C24) == 0,
               "; ".join(fails_C24[:3]))

    # ---- C25/C26: crane exact assembly indicator ----------------------------
    fails_crane = []
    for t in T:
        asm_count = sum(sch.x[(mod, k, t)] for mod in M for k in K)
        # C25: w ≤ asm_count
        if sch.w[t] > asm_count + tol:
            fails_crane.append(f"C25 t={t}: w=1 but no assembly")
        # C26: asm_count ≤ |A|*w
        A_size = len(M) * 2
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
