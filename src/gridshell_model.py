"""
Pyomo MILP model for bi-objective optimization of prefabricated steel
gridshell construction logistics.

Implements every set, variable, constraint, and objective from
formulation/main.tex exactly and in order. Each Pyomo rule carries a
reference to the corresponding equation label. Removed elements from
the LaTeX changelog (a_t, C14, C19b, C20, C30d, F3) are NOT created.
[MOD-10] C28a/C29a/C30a use the tight closed-form equality via the
cumulative activity indicators zeta_P/zeta_A/zeta_B (C27d) in place
of the original Big-M inequalities.

References
----------
formulation/main.tex (Phase 1 model, final version).
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Standard library
# ---------------------------------------------------------------------------
from typing import Literal

# ---------------------------------------------------------------------------
# Third-party
# ---------------------------------------------------------------------------
import pyomo.environ as pyo

# ---------------------------------------------------------------------------
# Local
# ---------------------------------------------------------------------------
from src.data_loader import StructureData
from src.model_config import ModelParameters, DEFAULT_SOLVER_SETTINGS


# ---------------------------------------------------------------------------
# Helper type alias
# ---------------------------------------------------------------------------
Objective = Literal["F1", "F2"]

# Sentinel distinguishing "argument not supplied" (fall back to
# DEFAULT_SOLVER_SETTINGS) from an explicit None (criterion disabled).
_UNSET = object()

# ---------------------------------------------------------------------------
# Solver control-option name mapping (solver name -> Pyomo options key).
# Kept as a lookup rather than inlined CBC flag names so that adding
# another solver later is a one-line change and solve() stays
# solver-agnostic. Each entry is (option key, value converter).
# ---------------------------------------------------------------------------
_TIME_LIMIT_OPTION = {
    "cbc": ("seconds", float),
}
_MIP_GAP_OPTION = {"cbc": "ratioGap"}


# ---------------------------------------------------------------------------
# Main model class
# ---------------------------------------------------------------------------

class GridshellMILP:
    """
    Pyomo MILP formulation for the gridshell construction supply chain.

    Corresponds to the complete mathematical model in formulation/main.tex.
    All sets, parameters, decision variables, constraints, and both
    objective functions are built in __init__ and stored on self.model
    (a pyomo.ConcreteModel).

    Parameters
    ----------
    sd : StructureData
        Parsed structural data (sets and structural parameters).
    params : ModelParameters
        All operational and economic parameters.
    tighten : bool, optional
        Apply the [MOD-11] formulation strengthening (default True):
        disaggregated crane linking, implied-integer inventory domains,
        precedence time windows, and redundant valid inequalities. All
        four are optimum-preserving; they only tighten the LP
        relaxation and shrink the search tree. Pass False to reproduce
        the pre-MOD-11 baseline model exactly, which is what the
        scaling study uses for its before/after comparison.

    Attributes
    ----------
    model : pyo.ConcreteModel
        The fully constructed Pyomo model.
    sd : StructureData
    params : ModelParameters
    tighten : bool
    """

    def __init__(
        self,
        sd: StructureData,
        params: ModelParameters,
        tighten: bool = True,
    ) -> None:
        self.sd         = sd
        self.params     = params
        self.tighten    = tighten
        self.n_x_fixed  = 0     # set by _apply_time_windows when tighten
        self.model      = pyo.ConcreteModel(name="GridshellMILP")
        self._build()

    # -----------------------------------------------------------------------
    # Public solve interface
    # -----------------------------------------------------------------------

    def solve(
        self,
        objective: Objective,
        solver: str = "cbc",
        tee: bool = False,
        time_limit_s: float | None = _UNSET,
        mip_gap: float | None = _UNSET,
    ) -> pyo.SolverResults:
        """
        Activate one objective, deactivate the other, and solve.

        Constraint activation follows the alpha-weight deactivation rule
        (Assumption 9 in formulation/main.tex), extended to the solve
        mode: under a cost-only solve (objective="F1") the entire
        stage-timing block (C27a-d, C28a-c, C29a-c, C30a-c) is
        deactivated, because none of the timing bookkeeping variables
        (u, zeta, S, F, Delta) is pinned by objective pressure when F2
        is absent — their reported values would be arbitrary. Stage
        spans for a cost-only run are instead derived post-solve from
        the physical decisions via
        src.verification.compute_true_spans(). Under objective="F2" the
        full timing block is active (with the per-stage alpha rule of
        Assumption 9 applied), so bi-objective behaviour is unchanged.

        Parameters
        ----------
        objective : {"F1", "F2"}
            Which objective to minimize.
        solver : str, optional
            Pyomo solver name (default "cbc").
        tee : bool, optional
            Stream solver output to stdout (default False).
        time_limit_s : float or None, optional
            Wall-clock solve time limit in seconds. Defaults to
            model_config.DEFAULT_SOLVER_SETTINGS.time_limit_s.
            Pass None to disable and let the solver run to proven
            optimality.
        mip_gap : float or None, optional
            Relative MIP optimality gap at which the solver may stop,
            e.g. 0.02 = 2%. Defaults to
            model_config.DEFAULT_SOLVER_SETTINGS.mip_gap. Pass None to
            require exact optimality.

        Returns
        -------
        pyo.SolverResults
            Pyomo solver results object.
        """
        if time_limit_s is _UNSET:
            time_limit_s = DEFAULT_SOLVER_SETTINGS.time_limit_s
        if mip_gap is _UNSET:
            mip_gap = DEFAULT_SOLVER_SETTINGS.mip_gap

        m = self.model
        if objective == "F1":
            m.obj_F1.activate()
            m.obj_F2.deactivate()
        elif objective == "F2":
            m.obj_F1.deactivate()
            m.obj_F2.activate()
        else:
            raise ValueError(f"objective must be 'F1' or 'F2', got {objective!r}")

        self._apply_objective_mode(f2_active=(objective == "F2"))

        s = pyo.SolverFactory(solver)
        self._apply_stopping_criteria(s, solver, time_limit_s, mip_gap)
        results = s.solve(m, tee=tee)
        return results

    @staticmethod
    def _apply_stopping_criteria(
        solver_obj: pyo.SolverFactory,
        solver: str,
        time_limit_s: float | None,
        mip_gap: float | None,
    ) -> None:
        """
        Set solver-specific time-limit and relative-gap stopping options.

        Without an explicit stopping criterion CBC runs until exact
        optimality is proven, which on a large instance can take hours.
        Option key names are solver-specific, so the mapping in
        `_TIME_LIMIT_OPTION` / `_MIP_GAP_OPTION` is consulted instead of
        hardcoding flag names at the call site.

        Parameters
        ----------
        solver_obj : pyo.SolverFactory
            Instantiated Pyomo solver interface.
        solver : str
            Solver name (e.g. "cbc").
        time_limit_s : float or None
            Wall-clock time limit in seconds. None disables the limit.
        mip_gap : float or None
            Relative optimality gap. None disables the gap criterion.
        """
        time_entry = _TIME_LIMIT_OPTION.get(solver)
        gap_key    = _MIP_GAP_OPTION.get(solver)

        if time_limit_s is not None:
            if time_entry is None:
                print(f"[WARNING] No time-limit option mapped for solver "
                      f"'{solver}'; solve is unbounded.")
            else:
                time_key, convert = time_entry
                solver_obj.options[time_key] = convert(time_limit_s)

        if mip_gap is not None:
            if gap_key is None:
                print(f"[WARNING] No MIP-gap option mapped for solver "
                      f"'{solver}'; solve requires exact optimality.")
            else:
                solver_obj.options[gap_key] = mip_gap

    # -----------------------------------------------------------------------
    # Objective-mode constraint activation (Assumption 9, extended)
    # -----------------------------------------------------------------------

    # Stage-timing bookkeeping block: activity indicators (C27a-c), the
    # cumulative first-occurrence indicators (C27d), and the stage
    # start/finish/duration constraints (C28-C30). None of these
    # restricts the physical schedule: C27a-c are implied by C1/C8/C12
    # with the variable bounds on n_L/n_A/n_B whenever u=1, and
    # C28-C30 only define S/F/Delta from u, zeta, and Gamma.
    _TIMING_CONSTRAINTS = (
        "C27a", "C27b", "C27c",
        "C27d_P_base", "C27d_P_lb", "C27d_P_mono", "C27d_P_ub",
        "C27d_A_base", "C27d_A_lb", "C27d_A_mono", "C27d_A_ub",
        "C27d_B_base", "C27d_B_lb", "C27d_B_mono", "C27d_B_ub",
        "C28a", "C28b", "C28c",
        "C29a", "C29b", "C29c",
        "C30a", "C30b", "C30c",
        # [MOD-11] stage-duration cuts; present only when tighten=True,
        # hence the hasattr filter in timing_constraint_names().
        "VI8_site_span", "VI9_fac_span", "VI10_wh_span",
    )

    def timing_constraint_names(self) -> tuple[str, ...]:
        """
        Names of the stage-timing constraints present on this model.

        Filters _TIMING_CONSTRAINTS by what was actually constructed, so
        a baseline model (tighten=False, no VI8-VI10) and a strengthened
        one share the same activation logic.

        Returns
        -------
        tuple of str
            Constraint component names to activate/deactivate together.
        """
        return tuple(name for name in self._TIMING_CONSTRAINTS
                     if hasattr(self.model, name))

    def _apply_objective_mode(self, f2_active: bool) -> None:
        """
        Activate/deactivate the stage-timing block for the current solve
        mode, per the alpha-weight deactivation rule (Assumption 9 in
        formulation/main.tex), extended to cover the cost-only mode.

        f2_active = False (cost-only solve):
            The whole timing block is deactivated. Rationale: the
            activity indicators u are only lower-bounded by activity
            (C27a-c force u=1 on active days but nothing forces u=0 on
            idle days), so without F2 pressure the solver may set them
            arbitrarily; zeta, S, F, and Delta inherit that
            arbitrariness (F_fac/F_wh via the one-sided C28b/C29b,
            F_site via the one-sided C22 bound on Gamma). Deactivating
            the block removes these meaningless bookkeeping variables
            from the solved model; true stage spans are derived
            post-solve from the physical decisions
            (src.verification.compute_true_spans).

        f2_active = True (any solve in which F2 carries weight):
            The full block is activated, then the per-stage rule of
            Assumption 9 is applied: a stage whose alpha weight is zero
            has its one-sided finish bound and duration equality
            (C28b-c / C29b-c) deactivated because nothing pins them.
            C30a-c always remain active in this mode, as required by
            Assumption 9.

        Parameters
        ----------
        f2_active : bool
            Whether F2 carries strictly positive weight in the active
            objective.
        """
        m = self.model

        if not f2_active:
            for name in self.timing_constraint_names():
                getattr(m, name).deactivate()
            return

        for name in self.timing_constraint_names():
            getattr(m, name).activate()

        if pyo.value(m.alpha_fac) == 0:
            m.C28b.deactivate()
            m.C28c.deactivate()
        if pyo.value(m.alpha_wh) == 0:
            m.C29b.deactivate()
            m.C29c.deactivate()
        # alpha_site = 0: C30a-c stay active (Assumption 9).

    # -----------------------------------------------------------------------
    # Model construction (called once in __init__)
    # -----------------------------------------------------------------------

    def _build(self) -> None:
        """Construct all Pyomo components in the order: sets → params → vars
        → constraints → objectives."""
        self._build_sets()
        self._build_params()
        self._build_vars()
        self._build_constraints()
        self._build_objectives()
        if self.tighten:
            self._apply_time_windows()
            self._build_valid_inequalities()

    # -----------------------------------------------------------------------
    # 1. Sets
    # -----------------------------------------------------------------------

    def _build_sets(self) -> None:
        """
        Define all index sets.
        Corresponds to Section 1.1 (Sets and Indices) in formulation/main.tex.
        """
        m  = self.model
        sd = self.sd
        p  = self.params

        # T = {1, ..., T_max}
        m.T = pyo.Set(initialize=range(1, p.T_max + 1), ordered=True,
                      doc="Time periods (days); t=1..T_max. (main.tex §1.1)")

        # M: module types
        m.M = pyo.Set(initialize=sd.module_ids, ordered=True,
                      doc="Module type set. (main.tex §1.1)")

        # K = {1, ..., N_m}: slice indices, derived from the data file.
        # One instance of each module type exists per slice, so the
        # number of slices equals N_m (main.tex §1.1/§1.2); never a
        # literal — supports halves, thirds, quarters, etc.
        m.K = pyo.Set(initialize=range(1, sd.n_m + 1), ordered=True,
                      doc="Slice index set K={1..N_m}. (main.tex §1.1)")

        # P: plate group types
        m.P = pyo.Set(initialize=sd.group_ids, ordered=True,
                      doc="Plate group type set. (main.tex §1.1)")

        # L: installation levels (as integers, e.g. {0,1,2})
        m.L = pyo.Set(initialize=sd.levels, ordered=True,
                      doc="Installation level set. (main.tex §1.1)")

        # M_ℓ for each level: subset of M
        def _Ml_init(model, lv):
            return sd.level_to_modules[lv]
        m.Ml = pyo.Set(m.L, initialize=_Ml_init, within=m.M,
                       doc="M_ℓ: modules at installation level ℓ. (main.tex §1.1)")

        # A = M × K (physical module instances)
        m.A = pyo.Set(initialize=[(mod, k)
                                   for mod in sd.module_ids
                                   for k in range(1, sd.n_m + 1)],
                      doc="A = M × K: physical module instances. (main.tex §1.1)")

    # -----------------------------------------------------------------------
    # 2. Parameters (Pyomo Param objects)
    # -----------------------------------------------------------------------

    def _build_params(self) -> None:
        """
        Declare all Pyomo Param objects from StructureData and ModelParameters.
        Corresponds to Section 1.2 in formulation/main.tex.
        """
        m  = self.model
        sd = self.sd
        p  = self.params

        # --- Structural parameters ---------------------------------------
        m.a_mp = pyo.Param(
            m.M, m.P,
            initialize=lambda model, mod, grp: sd.a_mp[(mod, grp)],
            within=pyo.Binary,
            doc="a_{mp}: plate group composition binary. (main.tex §1.2)",
        )
        m.N_m = pyo.Param(
            initialize=sd.n_m,
            doc="N_m: instances per module type (= |K|, from data). "
                "(main.tex §1.2)",
        )
        m.v_mod = pyo.Param(
            m.M,
            initialize=lambda model, mod: sd.v_mod_m3[mod],
            doc="v^mod_m: module volume [m³]. (main.tex §1.2)",
        )
        m.v_pl = pyo.Param(
            m.P,
            initialize=lambda model, grp: sd.v_pl_m3[grp],
            doc="v^pl_p: plate volume [m³]. (main.tex §1.2)",
        )
        m.D_p = pyo.Param(
            m.P,
            initialize=lambda model, grp: sd.d_p[grp],
            within=pyo.PositiveIntegers,
            doc="D_p: total plate demand per group. (main.tex §1.2)",
        )

        # --- Operational parameters -------------------------------------
        m.kappa    = pyo.Param(initialize=p.kappa,   doc="κ: cutting capacity/line.")
        m.L_bar    = pyo.Param(initialize=p.L_bar,   doc="L̄: max active lines.")
        m.Q_fac    = pyo.Param(initialize=p.Q_fac,   doc="Q^fac: plate inv. cap [m³].")
        m.H        = pyo.Param(initialize=p.H,       doc="H: working-day length [h].")
        m.e_fac    = pyo.Param(initialize=p.e_fac,   doc="e^fac: welder effort/module.")
        m.W_bar    = pyo.Param(initialize=p.W_bar,   doc="W̄: max welders/day.")
        m.q_A      = pyo.Param(initialize=p.q_A,     doc="q^A: truck cap Path A [m³].")
        m.mu_A     = pyo.Param(initialize=p.mu_A,    doc="μ^A: min load Path A [m³].")
        m.N_bar_A  = pyo.Param(initialize=p.N_bar_A, doc="N̄^A: max trucks Path A.")
        m.L_A      = pyo.Param(initialize=p.L_A,
                                within=pyo.NonNegativeIntegers,
                                doc="L_A: lead time Path A [day].")
        m.Q_wh     = pyo.Param(initialize=p.Q_wh,   doc="Q^wh: warehouse cap [m³].")
        m.q_B      = pyo.Param(initialize=p.q_B,     doc="q^B: truck cap Path B [m³].")
        m.mu_B     = pyo.Param(initialize=p.mu_B,    doc="μ^B: min load Path B [m³].")
        m.N_bar_B  = pyo.Param(initialize=p.N_bar_B, doc="N̄^B: max trucks Path B.")
        m.L_B      = pyo.Param(initialize=p.L_B,
                                within=pyo.NonNegativeIntegers,
                                doc="L_B: lead time Path B [day].")
        m.Q_st     = pyo.Param(initialize=p.Q_st,   doc="Q^st: site inv. cap [m³].")
        m.e_site   = pyo.Param(initialize=p.e_site,  doc="e^site: crew effort/module.")
        m.C_bar    = pyo.Param(initialize=p.C_bar,   doc="C̄: max crew/day.")
        m.T_max    = pyo.Param(initialize=p.T_max,   doc="T_max: planning horizon [day].")

        # --- Cost parameters --------------------------------------------
        m.c_L   = pyo.Param(initialize=p.c_L,  doc="c^L: line cost [EUR/(line·day)].")
        m.c_W   = pyo.Param(initialize=p.c_W,  doc="c^W: welder cost [EUR/(welder·day)].")
        m.c_A   = pyo.Param(initialize=p.c_A,  doc="c^A: truck cost Path A [EUR/trip].")
        m.c_B   = pyo.Param(initialize=p.c_B,  doc="c^B: truck cost Path B [EUR/trip].")
        m.c_C   = pyo.Param(initialize=p.c_C,  doc="c^C: crew cost [EUR/(crew·day)].")
        m.c_cr  = pyo.Param(initialize=p.c_cr, doc="c^cr: crane cost [EUR/day].")
        m.c_su  = pyo.Param(initialize=p.c_su, doc="c^su: cutting setup cost [EUR/setup].")
        m.h_pl  = pyo.Param(initialize=p.h_pl, doc="h^pl: plate holding [EUR/(m³·day)].")
        m.h_wh  = pyo.Param(initialize=p.h_wh, doc="h^wh: WH holding [EUR/(m³·day)].")
        m.h_st  = pyo.Param(initialize=p.h_st, doc="h^st: site holding [EUR/(m³·day)].")

        # --- Objective-2 weights ----------------------------------------
        m.alpha_fac  = pyo.Param(initialize=p.alpha_fac,
                                  doc="α^fac: factory duration weight.")
        m.alpha_wh   = pyo.Param(initialize=p.alpha_wh,
                                  doc="α^wh: warehouse duration weight.")
        m.alpha_site = pyo.Param(initialize=p.alpha_site,
                                  doc="α^site: site duration weight.")

    # -----------------------------------------------------------------------
    # 3. Decision Variables
    # -----------------------------------------------------------------------

    def _build_vars(self) -> None:
        """
        Declare all decision variables.
        Corresponds to Section 1.3 (Decision Variables) in formulation/main.tex.
        Domains follow C31a–k.
        """
        m  = self.model
        sd = self.sd
        p  = self.params

        # [MOD-11] Implied-integer inventory domains.
        # I^pl, I^FM, I^WH, I^ST need not be *declared* integer: with
        # zero initial inventory, each balance equation (C3, C7, C10,
        # C15) expresses the end-of-day level as a sum and difference of
        # quantities that are themselves integer (q, y, s^A, s^B, x). By
        # induction on t, every feasible solution therefore assigns them
        # integer values automatically. Declaring them continuous
        # removes them from branching without enlarging the set of
        # integer-feasible solutions — the optimum is unchanged.
        # tighten=False restores the literal C31b/C31d declarations.
        inv_domain = (pyo.NonNegativeReals if self.tighten
                      else pyo.NonNegativeIntegers)

        # --- Production (C31a, C31b) ------------------------------------
        m.n_L = pyo.Var(
            m.T,
            domain=pyo.NonNegativeIntegers,
            bounds=(0, p.L_bar),
            doc="n^L_t: active production lines. (main.tex §1.3, C31a)",
        )
        m.q_pt = pyo.Var(
            m.P, m.T,
            domain=pyo.NonNegativeIntegers,
            doc="q_{pt}: plates of group p cut on day t. (main.tex §1.3, C31b)",
        )
        m.I_pl = pyo.Var(
            m.P, m.T,
            domain=inv_domain,
            doc="I^pl_{pt}: factory plate inventory eod. Implied-integer "
                "via C3. (main.tex §1.3, C31b; MOD-11)",
        )

        # --- Factory assembly (C31c, C31d) ------------------------------
        m.g_W = pyo.Var(
            m.T,
            domain=pyo.NonNegativeIntegers,
            bounds=(0, p.W_bar),
            doc="g^W_t: welders on day t. (main.tex §1.3, C31c)",
        )
        m.y_mt = pyo.Var(
            m.M, m.T,
            domain=pyo.NonNegativeIntegers,
            doc="y_{mt}: modules of type m completed on day t. (main.tex §1.3, C31d)",
        )
        m.I_FM = pyo.Var(
            m.M, m.T,
            domain=inv_domain,
            doc="I^FM_{mt}: factory finished-module buffer eod. "
                "Implied-integer via C7. (main.tex §1.3; MOD-11)",
        )

        # --- Path A transport (C31e) ------------------------------------
        m.s_A = pyo.Var(
            m.M, m.T,
            domain=pyo.NonNegativeIntegers,
            doc="s^A_{mt}: modules shipped Path A on day t. (main.tex §1.3)",
        )
        m.n_A = pyo.Var(
            m.T,
            domain=pyo.NonNegativeIntegers,
            bounds=(0, p.N_bar_A),
            doc="n^A_t: trucks dispatched Path A. (main.tex §1.3, C31e)",
        )

        # --- Warehouse inventory ----------------------------------------
        m.I_WH = pyo.Var(
            m.M, m.T,
            domain=inv_domain,
            doc="I^WH_{mt}: warehouse inventory eod. Implied-integer "
                "via C10. (main.tex §1.3; MOD-11)",
        )

        # --- Path B transport (C31f) ------------------------------------
        m.s_B = pyo.Var(
            m.M, m.T,
            domain=pyo.NonNegativeIntegers,
            doc="s^B_{mt}: modules shipped Path B on day t. (main.tex §1.3)",
        )
        m.n_B = pyo.Var(
            m.T,
            domain=pyo.NonNegativeIntegers,
            bounds=(0, p.N_bar_B),
            doc="n^B_t: trucks dispatched Path B. (main.tex §1.3, C31f)",
        )

        # --- Site inventory --------------------------------------------
        m.I_ST = pyo.Var(
            m.M, m.T,
            domain=inv_domain,
            doc="I^ST_{mt}: site module inventory eod. Implied-integer "
                "via C15. (main.tex §1.3; MOD-11)",
        )

        # --- On-site assembly (C31g, C31h) ------------------------------
        m.x = pyo.Var(
            m.M, m.K, m.T,
            domain=pyo.Binary,
            doc="x_{mkt}: 1 if (m,k) assembled on day t. (main.tex §1.3, C31g)",
        )
        m.g_C = pyo.Var(
            m.T,
            domain=pyo.NonNegativeIntegers,
            bounds=(0, p.C_bar),
            doc="g^C_t: crew on day t. (main.tex §1.3, C31h)",
        )

        # --- Crane and activity indicators (C31i) -----------------------
        m.w = pyo.Var(
            m.T,
            domain=pyo.Binary,
            doc="w_t: crane active on day t. (main.tex §1.3, C31i)",
        )
        m.u_P = pyo.Var(
            m.T, domain=pyo.Binary,
            doc="u^P_t: production active indicator. (main.tex §1.3, C31i)",
        )
        m.u_A = pyo.Var(
            m.T, domain=pyo.Binary,
            doc="u^A_t: Path A active indicator. (main.tex §1.3, C31i)",
        )
        m.u_B = pyo.Var(
            m.T, domain=pyo.Binary,
            doc="u^B_t: Path B active indicator. (main.tex §1.3, C31i)",
        )

        # --- Cumulative stage-activity indicators (C27d, MOD-10) -------
        m.zeta_P = pyo.Var(
            m.T, domain=pyo.Binary,
            doc="ζ^P_t: production active on/before day t (cumulative). "
                "(main.tex §1.3, C27d, C31i)",
        )
        m.zeta_A = pyo.Var(
            m.T, domain=pyo.Binary,
            doc="ζ^A_t: Path A active on/before day t (cumulative). "
                "(main.tex §1.3, C27d, C31i)",
        )
        m.zeta_B = pyo.Var(
            m.T, domain=pyo.Binary,
            doc="ζ^B_t: Path B active on/before day t (cumulative). "
                "(main.tex §1.3, C27d, C31i)",
        )

        # --- Cutting setup indicators (C31j) ----------------------------
        m.z = pyo.Var(
            m.P, m.T,
            domain=pyo.Binary,
            doc="z_{pt}: 1 if group p cut on day t. (main.tex §1.3, C31j)",
        )
        m.sigma = pyo.Var(
            m.P, m.T,
            domain=pyo.Binary,
            doc="σ_{pt}: 1 if group p setup on day t. (main.tex §1.3, C31j)",
        )

        # --- Completion days and Gamma (C31k) ----------------------------
        m.c_mk = pyo.Var(
            m.M, m.K,
            domain=pyo.NonNegativeReals,
            doc="c_{mk}: assembly day of instance (m,k). (main.tex §1.3, C31k)",
        )
        m.Gamma = pyo.Var(
            m.K, m.L,
            domain=pyo.NonNegativeReals,
            doc="Γ_{kℓ}: latest completion day at level ℓ in slice k. (main.tex §1.3)",
        )

        # --- Stage variables (C31k) -------------------------------------
        m.S_fac  = pyo.Var(domain=pyo.NonNegativeReals,
                            doc="S_fac: factory stage start day.")
        m.F_fac  = pyo.Var(domain=pyo.NonNegativeReals,
                            doc="F_fac: factory stage end day.")
        m.Delta_fac = pyo.Var(domain=pyo.NonNegativeReals,
                               doc="Δ_fac: factory stage duration.")
        m.S_wh   = pyo.Var(domain=pyo.NonNegativeReals,
                            doc="S_wh: warehouse stage start day.")
        m.F_wh   = pyo.Var(domain=pyo.NonNegativeReals,
                            doc="F_wh: warehouse stage end day.")
        m.Delta_wh = pyo.Var(domain=pyo.NonNegativeReals,
                              doc="Δ_wh: warehouse stage duration.")
        m.S_site = pyo.Var(domain=pyo.NonNegativeReals,
                            doc="S_site: site stage start day.")
        m.F_site = pyo.Var(domain=pyo.NonNegativeReals,
                            doc="F_site: site stage end day.")
        m.Delta_site = pyo.Var(domain=pyo.NonNegativeReals,
                                doc="Δ_site: site stage duration.")

    # -----------------------------------------------------------------------
    # 4. Constraints
    # -----------------------------------------------------------------------

    def _build_constraints(self) -> None:
        """
        Declare all active constraints from formulation/main.tex.
        Constraints C14, C19b, C20, C30d are removed per the changelog.
        """
        m = self.model
        self._c_production_plate_inventory()
        self._c_cutting_setup()
        self._c_factory_assembly()
        self._c_path_a_warehouse()
        self._c_path_b_site_inventory()
        self._c_on_site_assembly()
        self._c_crane()
        self._c_stage_durations()

    # ---- Production and Plate Inventory --------------------------------

    def _c_production_plate_inventory(self) -> None:
        m = self.model

        # C1: total cutting capacity bounded by active production lines.
        # Implements (C1) from formulation/main.tex.
        def _C1(model, t):
            return (sum(model.q_pt[p, t] for p in model.P)
                    <= model.kappa * model.n_L[t])
        m.C1 = pyo.Constraint(m.T, rule=_C1,
                               doc="(C1) Cutting capacity ≤ κ·n^L_t.")

        # C2: exact plate demand satisfaction.
        # Implements (C2) from formulation/main.tex.
        def _C2(model, p):
            return sum(model.q_pt[p, t] for t in model.T) == model.D_p[p]
        m.C2 = pyo.Constraint(m.P, rule=_C2,
                               doc="(C2) Total plates cut = D_p for all p.")

        # C3: factory plate inventory balance (I^pl_{p,0} = 0 handled below).
        # Implements (C3) from formulation/main.tex.
        def _C3(model, p, t):
            if t == 1:
                prev_inv = 0   # I^pl_{p,0} = 0
            else:
                prev_inv = model.I_pl[p, t - 1]
            consumption = sum(model.a_mp[mod, p] * model.y_mt[mod, t]
                              for mod in model.M)
            return model.I_pl[p, t] == prev_inv + model.q_pt[p, t] - consumption
        m.C3 = pyo.Constraint(m.P, m.T, rule=_C3,
                               doc="(C3) Factory plate inventory balance.")

        # C4: factory plate inventory volume capacity.
        # Implements (C4) from formulation/main.tex.
        def _C4(model, t):
            return (sum(model.v_pl[p] * model.I_pl[p, t] for p in model.P)
                    <= model.Q_fac)
        m.C4 = pyo.Constraint(m.T, rule=_C4,
                               doc="(C4) Factory plate inventory volume ≤ Q^fac.")

    # ---- Cutting Line Setup --------------------------------------------

    def _c_cutting_setup(self) -> None:
        m = self.model

        # CS1a: z_pt ≤ q_pt (z=0 when no plates cut).
        # Implements (CS1a) from formulation/main.tex.
        def _CS1a(model, p, t):
            return model.z[p, t] <= model.q_pt[p, t]
        m.CS1a = pyo.Constraint(m.P, m.T, rule=_CS1a,
                                 doc="(CS1a) z_{pt} ≤ q_{pt}.")

        # CS1b: q_pt ≤ D_p · z_pt (tight Big-M = D_p).
        # Implements (CS1b) from formulation/main.tex.
        def _CS1b(model, p, t):
            return model.q_pt[p, t] <= model.D_p[p] * model.z[p, t]
        m.CS1b = pyo.Constraint(m.P, m.T, rule=_CS1b,
                                 doc="(CS1b) q_{pt} ≤ D_p·z_{pt}.")

        # CS2: setup detection for t > 1.
        # Implements (CS2) from formulation/main.tex.
        def _CS2(model, p, t):
            if t == 1:
                return pyo.Constraint.Skip   # handled by CS3
            return model.sigma[p, t] >= model.z[p, t] - model.z[p, t - 1]
        m.CS2 = pyo.Constraint(m.P, m.T, rule=_CS2,
                                doc="(CS2) σ_{pt} ≥ z_{pt} - z_{p,t-1} for t > 1.")

        # CS3: any group cut on day 1 incurs a setup.
        # Implements (CS3) from formulation/main.tex.
        def _CS3(model, p):
            return model.sigma[p, 1] >= model.z[p, 1]
        m.CS3 = pyo.Constraint(m.P, rule=_CS3,
                                doc="(CS3) σ_{p,1} ≥ z_{p,1}.")

    # ---- Factory Module Assembly ----------------------------------------

    def _c_factory_assembly(self) -> None:
        m = self.model

        # C5: cumulative welder effort pool.
        # Implements (C5) from formulation/main.tex.
        # [ASSUMPTION] Work-conserving pool: per-module WIP not tracked in MILP.
        def _C5(model, t):
            lhs = model.e_fac * sum(
                model.y_mt[mod, tau]
                for mod in model.M
                for tau in model.T if tau <= t
            )
            rhs = sum(model.g_W[tau] for tau in model.T if tau <= t)
            return lhs <= rhs
        m.C5 = pyo.Constraint(m.T, rule=_C5,
                               doc="(C5) Cumulative welder effort pool.")

        # C6: exact module demand satisfaction.
        # Implements (C6) from formulation/main.tex.
        def _C6(model, mod):
            return sum(model.y_mt[mod, t] for t in model.T) == model.N_m
        m.C6 = pyo.Constraint(m.M, rule=_C6,
                               doc="(C6) Total modules completed = N_m for all m.")

        # C7: factory finished-module buffer balance (I^FM_{m,0} = 0).
        # Implements (C7) from formulation/main.tex.
        def _C7(model, mod, t):
            prev = 0 if t == 1 else model.I_FM[mod, t - 1]
            return (model.I_FM[mod, t]
                    == prev + model.y_mt[mod, t] - model.s_A[mod, t])
        m.C7 = pyo.Constraint(m.M, m.T, rule=_C7,
                               doc="(C7) Factory finished-module buffer balance.")

    # ---- Path A Transport and Warehouse --------------------------------

    def _c_path_a_warehouse(self) -> None:
        m = self.model

        # C8: Path A truck volume capacity (upper bound).
        # Implements (C8) from formulation/main.tex.
        def _C8(model, t):
            return (sum(model.v_mod[mod] * model.s_A[mod, t] for mod in model.M)
                    <= model.q_A * model.n_A[t])
        m.C8 = pyo.Constraint(m.T, rule=_C8,
                               doc="(C8) Path A truck volume ≤ q^A·n^A_t.")

        # C9: Path A minimum truck load (aggregate).
        # Implements (C9) from formulation/main.tex.
        # [ASSUMPTION] Mean-load proxy; no per-truck bin-packing.
        def _C9(model, t):
            return (sum(model.v_mod[mod] * model.s_A[mod, t] for mod in model.M)
                    >= model.mu_A * model.n_A[t])
        m.C9 = pyo.Constraint(m.T, rule=_C9,
                               doc="(C9) Path A aggregate min truck load ≥ μ^A·n^A_t.")

        # C10: warehouse inventory balance with Path A lead time.
        # 1[t > L_A] is handled by the conditional below.
        # Implements (C10) from formulation/main.tex.
        def _C10(model, mod, t):
            prev = 0 if t == 1 else model.I_WH[mod, t - 1]
            # Arrival on day t: shipment from day t - L_A (if t > L_A)
            L_A_val = int(pyo.value(model.L_A))
            arrival = (model.s_A[mod, t - L_A_val]
                       if t > L_A_val else 0)
            return model.I_WH[mod, t] == prev + arrival - model.s_B[mod, t]
        m.C10 = pyo.Constraint(m.M, m.T, rule=_C10,
                                doc="(C10) Warehouse inventory balance (lead time L_A).")

        # C11: warehouse volume capacity.
        # Implements (C11) from formulation/main.tex.
        def _C11(model, t):
            return (sum(model.v_mod[mod] * model.I_WH[mod, t] for mod in model.M)
                    <= model.Q_wh)
        m.C11 = pyo.Constraint(m.T, rule=_C11,
                                doc="(C11) Warehouse inventory volume ≤ Q^wh.")

        # C27b: Path A activity indicator.
        # Implements (C27b) from formulation/main.tex.
        def _C27b(model, t):
            return (sum(model.v_mod[mod] * model.s_A[mod, t] for mod in model.M)
                    <= model.q_A * model.N_bar_A * model.u_A[t])
        m.C27b = pyo.Constraint(m.T, rule=_C27b,
                                 doc="(C27b) Path A activity indicator u^A_t.")

        # C27d (s=A): cumulative activity indicator zeta^A_t.
        # Implements (C27d) from formulation/main.tex, family s=A.
        # [STANDARD] Tight (unit-coefficient) first-occurrence
        # linearization; replaces the Big-M coupling previously
        # embedded directly in C29a (MOD-10).
        def _C27d_A_base(model):
            return model.zeta_A[1] == model.u_A[1]
        m.C27d_A_base = pyo.Constraint(rule=_C27d_A_base,
                                        doc="(C27d-i, s=A) ζ^A_1 = u^A_1.")

        def _C27d_A_lb(model, t):
            if t == 1:
                return pyo.Constraint.Skip
            return model.zeta_A[t] >= model.u_A[t]
        m.C27d_A_lb = pyo.Constraint(m.T, rule=_C27d_A_lb,
                                      doc="(C27d-ii, s=A) ζ^A_t ≥ u^A_t.")

        def _C27d_A_mono(model, t):
            if t == 1:
                return pyo.Constraint.Skip
            return model.zeta_A[t] >= model.zeta_A[t - 1]
        m.C27d_A_mono = pyo.Constraint(m.T, rule=_C27d_A_mono,
                                        doc="(C27d-iii, s=A) ζ^A_t ≥ ζ^A_{t-1}.")

        def _C27d_A_ub(model, t):
            if t == 1:
                return pyo.Constraint.Skip
            return model.zeta_A[t] <= model.zeta_A[t - 1] + model.u_A[t]
        m.C27d_A_ub = pyo.Constraint(m.T, rule=_C27d_A_ub,
                                      doc="(C27d-iv, s=A) ζ^A_t ≤ ζ^A_{t-1}+u^A_t.")

    # ---- Path B Transport and Site Inventory ---------------------------

    def _c_path_b_site_inventory(self) -> None:
        m = self.model

        # C12: Path B truck volume capacity.
        # Implements (C12) from formulation/main.tex.
        def _C12(model, t):
            return (sum(model.v_mod[mod] * model.s_B[mod, t] for mod in model.M)
                    <= model.q_B * model.n_B[t])
        m.C12 = pyo.Constraint(m.T, rule=_C12,
                                doc="(C12) Path B truck volume ≤ q^B·n^B_t.")

        # C13: Path B minimum truck load.
        # Implements (C13) from formulation/main.tex.
        def _C13(model, t):
            return (sum(model.v_mod[mod] * model.s_B[mod, t] for mod in model.M)
                    >= model.mu_B * model.n_B[t])
        m.C13 = pyo.Constraint(m.T, rule=_C13,
                                doc="(C13) Path B aggregate min truck load ≥ μ^B·n^B_t.")

        # C14 REMOVED — see formulation/main.tex MOD-2 changelog.

        # C15: site inventory balance with Path B lead time.
        # Implements (C15) from formulation/main.tex.
        def _C15(model, mod, t):
            prev = 0 if t == 1 else model.I_ST[mod, t - 1]
            L_B_val = int(pyo.value(model.L_B))
            arrival = (model.s_B[mod, t - L_B_val]
                       if t > L_B_val else 0)
            assembly = sum(model.x[mod, k, t] for k in model.K)
            return model.I_ST[mod, t] == prev + arrival - assembly
        m.C15 = pyo.Constraint(m.M, m.T, rule=_C15,
                                doc="(C15) Site inventory balance (lead time L_B).")

        # C16: site inventory volume capacity.
        # Implements (C16) from formulation/main.tex.
        def _C16(model, t):
            return (sum(model.v_mod[mod] * model.I_ST[mod, t] for mod in model.M)
                    <= model.Q_st)
        m.C16 = pyo.Constraint(m.T, rule=_C16,
                                doc="(C16) Site inventory volume ≤ Q^st.")

        # C27c: Path B activity indicator.
        # Implements (C27c) from formulation/main.tex.
        def _C27c(model, t):
            return (sum(model.v_mod[mod] * model.s_B[mod, t] for mod in model.M)
                    <= model.q_B * model.N_bar_B * model.u_B[t])
        m.C27c = pyo.Constraint(m.T, rule=_C27c,
                                 doc="(C27c) Path B activity indicator u^B_t.")

        # C27d (s=B): cumulative activity indicator zeta^B_t.
        # Implements (C27d) from formulation/main.tex, family s=B.
        # [STANDARD] Tight (unit-coefficient) first-occurrence
        # linearization; replaces the Big-M coupling previously
        # embedded directly in C30a (MOD-10).
        def _C27d_B_base(model):
            return model.zeta_B[1] == model.u_B[1]
        m.C27d_B_base = pyo.Constraint(rule=_C27d_B_base,
                                        doc="(C27d-i, s=B) ζ^B_1 = u^B_1.")

        def _C27d_B_lb(model, t):
            if t == 1:
                return pyo.Constraint.Skip
            return model.zeta_B[t] >= model.u_B[t]
        m.C27d_B_lb = pyo.Constraint(m.T, rule=_C27d_B_lb,
                                      doc="(C27d-ii, s=B) ζ^B_t ≥ u^B_t.")

        def _C27d_B_mono(model, t):
            if t == 1:
                return pyo.Constraint.Skip
            return model.zeta_B[t] >= model.zeta_B[t - 1]
        m.C27d_B_mono = pyo.Constraint(m.T, rule=_C27d_B_mono,
                                        doc="(C27d-iii, s=B) ζ^B_t ≥ ζ^B_{t-1}.")

        def _C27d_B_ub(model, t):
            if t == 1:
                return pyo.Constraint.Skip
            return model.zeta_B[t] <= model.zeta_B[t - 1] + model.u_B[t]
        m.C27d_B_ub = pyo.Constraint(m.T, rule=_C27d_B_ub,
                                      doc="(C27d-iv, s=B) ζ^B_t ≤ ζ^B_{t-1}+u^B_t.")

    # ---- On-Site Assembly -----------------------------------------------

    def _c_on_site_assembly(self) -> None:
        m  = self.model
        sd = self.sd

        # C17: each physical module instance assembled exactly once.
        # Implements (C17) from formulation/main.tex.
        def _C17(model, mod, k):
            return sum(model.x[mod, k, t] for t in model.T) == 1
        m.C17 = pyo.Constraint(m.M, m.K, rule=_C17,
                                doc="(C17) Each (m,k) assembled exactly once.")

        # C18: cumulative assembly crew effort pool.
        # Implements (C18) from formulation/main.tex.
        # [ASSUMPTION] Work-conserving pool across all instances.
        def _C18(model, t):
            lhs = model.e_site * sum(
                model.x[mod, k, tau]
                for mod in model.M
                for k in model.K
                for tau in model.T if tau <= t
            )
            rhs = sum(model.g_C[tau] for tau in model.T if tau <= t)
            return lhs <= rhs
        m.C18 = pyo.Constraint(m.T, rule=_C18,
                                doc="(C18) Cumulative crew effort pool.")

        # C19a: assembly crew bounded by crane activity.
        # Implements (C19a) from formulation/main.tex (a_t replaced by w_t, MOD-1).
        # C19b REMOVED (MOD-1).
        # C20 REMOVED (MOD-1).
        def _C19a(model, t):
            return model.g_C[t] <= model.C_bar * model.w[t]
        m.C19a = pyo.Constraint(m.T, rule=_C19a,
                                 doc="(C19a) g^C_t ≤ C̄·w_t.")

        # C21: completion day of each module instance.
        # Implements (C21) from formulation/main.tex.
        # [ASSUMPTION] Each module assembled within a single working day.
        def _C21(model, mod, k):
            return model.c_mk[mod, k] == sum(
                t * model.x[mod, k, t] for t in model.T
            )
        m.C21 = pyo.Constraint(m.M, m.K, rule=_C21,
                                doc="(C21) c_{mk} = sum_t t·x_{mkt}.")

        # C22: Gamma_kl is the latest completion day at level l in slice k.
        # Implements (C22) from formulation/main.tex.
        def _C22(model, k, lv, mod):
            if mod not in sd.level_to_modules.get(lv, []):
                return pyo.Constraint.Skip
            return model.Gamma[k, lv] >= model.c_mk[mod, k]
        m.C22 = pyo.Constraint(m.K, m.L, m.M, rule=_C22,
                                doc="(C22) Γ_{kℓ} ≥ c_{mk} for m ∈ M_ℓ.")

        # C23: within-slice level precedence.
        # Implements (C23) from formulation/main.tex.
        min_L = min(sd.levels)
        def _C23(model, k, lv, mod):
            if lv == min_L:
                return pyo.Constraint.Skip
            if mod not in sd.level_to_modules.get(lv, []):
                return pyo.Constraint.Skip
            prev_level = sorted(lv_i for lv_i in sd.levels if lv_i < lv)[-1]
            return model.c_mk[mod, k] >= model.Gamma[k, prev_level] + 1
        m.C23 = pyo.Constraint(m.K, m.L, m.M, rule=_C23,
                                doc="(C23) c_{mk} ≥ Γ_{k,ℓ-1}+1 (level precedence).")

        # C24: inter-slice precedence (generalised, MOD-6).
        # Implements (C24) from formulation/main.tex.
        # Slice k cannot begin until slice k-1 fully completes.
        # Applies to all k > min(K); generic over any |K| and |L|.
        min_K = min(self.model.K)
        max_L = max(sd.levels)
        def _C24(model, mod, k):
            if k <= min_K:
                return pyo.Constraint.Skip
            return model.c_mk[mod, k] >= model.Gamma[k - 1, max_L] + 1
        m.C24 = pyo.Constraint(m.M, m.K, rule=_C24,
                                doc="(C24) c_{mk} ≥ Γ_{k-1,max(L)}+1 (slice precedence).")

    # ---- Crane Operation -----------------------------------------------

    def _c_crane(self) -> None:
        m  = self.model
        sd = self.sd
        A_size = len(sd.module_ids) * len(self.model.K)  # |A| = |M| × |K|

        # C25: w_t = 0 if no assembly on day t.
        # Implements (C25) from formulation/main.tex.
        def _C25(model, t):
            return (model.w[t]
                    <= sum(model.x[mod, k, t]
                           for mod in model.M for k in model.K))
        m.C25 = pyo.Constraint(m.T, rule=_C25,
                                doc="(C25) w_t ≤ sum_{m,k} x_{mkt}.")

        # C26: w_t = 1 if any assembly on day t.
        # Implements (C26) from formulation/main.tex.
        #
        # [MOD-11] Disaggregated form. The aggregated big-M version
        #   sum_{m,k} x_mkt <= |A| * w_t
        # and the disaggregated version
        #   x_mkt <= w_t   for all (m,k)
        # enforce the same implication over binary x, but their LP
        # relaxations differ enormously. Under the aggregate form the LP
        # spreads x thinly over the horizon and buys w_t at 1/|A| of its
        # true cost: on the 6-module dummy instance the relaxation
        # priced ~1 crane-day instead of the |L|*|K| = 6 that precedence
        # actually forces, giving away ~37% of the F1 lower bound at
        # this single constraint. The disaggregated form is the standard
        # tight linearization and costs |A|*|T| rows instead of |T|.
        if self.tighten:
            def _C26(model, mod, k, t):
                return model.x[mod, k, t] <= model.w[t]
            m.C26 = pyo.Constraint(
                m.M, m.K, m.T, rule=_C26,
                doc="(C26) x_{mkt} ≤ w_t (disaggregated, MOD-11).",
            )
        else:
            def _C26(model, t):
                return (sum(model.x[mod, k, t]
                            for mod in model.M for k in model.K)
                        <= A_size * model.w[t])
            m.C26 = pyo.Constraint(
                m.T, rule=_C26,
                doc="(C26) sum_{m,k} x_{mkt} ≤ |A|·w_t (aggregated big-M).",
            )

        # C27a: production activity indicator.
        # Implements (C27a) from formulation/main.tex.
        def _C27a(model, t):
            return (sum(model.q_pt[p, t] for p in model.P)
                    <= model.L_bar * model.kappa * model.u_P[t])
        m.C27a = pyo.Constraint(m.T, rule=_C27a,
                                 doc="(C27a) Production activity indicator u^P_t.")

        # C27d (s=P): cumulative activity indicator zeta^P_t.
        # Implements (C27d) from formulation/main.tex, family s=P.
        # [STANDARD] Tight (unit-coefficient) first-occurrence
        # linearization; replaces the Big-M coupling previously
        # embedded directly in C28a (MOD-10).
        def _C27d_P_base(model):
            return model.zeta_P[1] == model.u_P[1]
        m.C27d_P_base = pyo.Constraint(rule=_C27d_P_base,
                                        doc="(C27d-i, s=P) ζ^P_1 = u^P_1.")

        def _C27d_P_lb(model, t):
            if t == 1:
                return pyo.Constraint.Skip
            return model.zeta_P[t] >= model.u_P[t]
        m.C27d_P_lb = pyo.Constraint(m.T, rule=_C27d_P_lb,
                                      doc="(C27d-ii, s=P) ζ^P_t ≥ u^P_t.")

        def _C27d_P_mono(model, t):
            if t == 1:
                return pyo.Constraint.Skip
            return model.zeta_P[t] >= model.zeta_P[t - 1]
        m.C27d_P_mono = pyo.Constraint(m.T, rule=_C27d_P_mono,
                                        doc="(C27d-iii, s=P) ζ^P_t ≥ ζ^P_{t-1}.")

        def _C27d_P_ub(model, t):
            if t == 1:
                return pyo.Constraint.Skip
            return model.zeta_P[t] <= model.zeta_P[t - 1] + model.u_P[t]
        m.C27d_P_ub = pyo.Constraint(m.T, rule=_C27d_P_ub,
                                      doc="(C27d-iv, s=P) ζ^P_t ≤ ζ^P_{t-1}+u^P_t.")

    # ---- Stage Durations -----------------------------------------------

    def _c_stage_durations(self) -> None:
        m  = self.model
        sd = self.sd
        max_L = max(sd.levels)
        max_K = max(m.K)   # last slice index, derived from data (|K| = N_m)

        # C28a: factory stage start (pinned to first production day).
        # Implements (C28a) from formulation/main.tex.
        # [MOD-10] Closed-form equality via zeta_P (C27d), replacing
        # the previous Big-M inequality S_fac <= t+T_max*(1-u_P[t]).
        # Valid and correctly computed in every solve mode; unlike
        # the old inequality it no longer depends on alpha_fac>0
        # to be tight (Assumption 9, narrowed).
        m.C28a = pyo.Constraint(
            expr=m.S_fac == m.T_max + 1 - sum(m.zeta_P[t] for t in m.T),
            doc="(C28a) S_fac = T_max + 1 - Σ_t ζ^P_t.",
        )

        # C28b: factory stage finish (pinned to last Path A shipment day).
        # Implements (C28b) from formulation/main.tex.
        def _C28b(model, t):
            return model.F_fac >= t * model.u_A[t]
        m.C28b = pyo.Constraint(m.T, rule=_C28b,
                                 doc="(C28b) F_fac ≥ t·u^A_t.")

        # C28c: factory stage duration.
        # Implements (C28c) from formulation/main.tex.
        m.C28c = pyo.Constraint(
            expr=m.Delta_fac == m.F_fac - m.S_fac + 1,
            doc="(C28c) Δ_fac = F_fac - S_fac + 1.",
        )

        # C29a: warehouse stage start (first Path A arrival = dispatch + L_A).
        # Implements (C29a) from formulation/main.tex.
        # [MOD-10] Closed-form equality via zeta_A (C27d), replacing
        # the previous Big-M inequality
        # S_wh <= t+L_A+T_max*(1-u_A[t]).
        m.C29a = pyo.Constraint(
            expr=m.S_wh == m.L_A + m.T_max + 1
                          - sum(m.zeta_A[t] for t in m.T),
            doc="(C29a) S_wh = L_A + T_max + 1 - Σ_t ζ^A_t.",
        )

        # C29b: warehouse stage finish.
        # Implements (C29b) from formulation/main.tex.
        def _C29b(model, t):
            return model.F_wh >= t * model.u_B[t]
        m.C29b = pyo.Constraint(m.T, rule=_C29b,
                                 doc="(C29b) F_wh ≥ t·u^B_t.")

        # C29c: warehouse stage duration.
        # Implements (C29c) from formulation/main.tex.
        m.C29c = pyo.Constraint(
            expr=m.Delta_wh == m.F_wh - m.S_wh + 1,
            doc="(C29c) Δ_wh = F_wh - S_wh + 1.",
        )

        # C30a: site stage start (first Path B dispatch day).
        # Implements (C30a) from formulation/main.tex.
        # NOTE: C30a uses dispatch day (no +L_B), unlike C29a (+L_A). This is
        # as written in main.tex; immaterial at L_B=0.
        # [MOD-10] Closed-form equality via zeta_B (C27d), replacing
        # the previous Big-M inequality S_site <= t+T_max*(1-u_B[t]).
        m.C30a = pyo.Constraint(
            expr=m.S_site == m.T_max + 1 - sum(m.zeta_B[t] for t in m.T),
            doc="(C30a) S_site = T_max + 1 - Σ_t ζ^B_t.",
        )

        # C30b: site stage finish = Γ_{max(K), max(L)} (generalised, MOD-7).
        # Implements (C30b) from formulation/main.tex.
        m.C30b = pyo.Constraint(
            expr=m.F_site == m.Gamma[max_K, max_L],
            doc="(C30b) F_site = Γ_{max(K),max(L)}.",
        )

        # C30c: site stage duration.
        # Implements (C30c) from formulation/main.tex.
        m.C30c = pyo.Constraint(
            expr=m.Delta_site == m.F_site - m.S_site + 1,
            doc="(C30c) Δ_site = F_site - S_site + 1.",
        )

        # C30d REMOVED — see formulation/main.tex MOD-3 changelog.

    # -----------------------------------------------------------------------
    # 4b. [MOD-11] Precedence time windows (preprocessing)
    # -----------------------------------------------------------------------

    def assembly_time_window(self, mod: str, k: int) -> tuple[int, int]:
        """
        Earliest and latest feasible assembly day for instance (m, k).

        Derived by propagating the precedence constraints, exactly as in
        critical-path preprocessing for the RCPSP:

        - C23 forces a strict one-day gap between consecutive
          installation levels within a slice, so an instance at level
          rank r(m) (0-based position of ℓ(m) among the sorted levels)
          must be preceded by at least r(m) days of lower-level work in
          its own slice, and followed by at least |L| - 1 - r(m) days of
          higher-level work.
        - C24 forces slice k to start strictly after slice k-1 completes
          at every level, so (k - min K) full slices of |L| days each
          must precede it, and (max K - k) must follow it.

        Both bounds are implied by existing constraints; fixing
        x[m,k,t] = 0 outside the window removes variables without
        removing any feasible schedule.

        Parameters
        ----------
        mod : str
            Module type label.
        k : int
            Slice index.

        Returns
        -------
        (int, int)
            (earliest_day, latest_day), both inclusive and clipped to
            the planning horizon.
        """
        sd      = self.sd
        levels  = sorted(sd.levels)
        n_lv    = len(levels)
        rank    = levels.index(sd.level_of_module[mod])
        min_K   = min(self.model.K)
        max_K   = max(self.model.K)
        T_max   = self.params.T_max

        earliest = (k - min_K) * n_lv + rank + 1
        latest   = T_max - ((max_K - k) * n_lv + (n_lv - 1 - rank))
        return max(1, earliest), min(T_max, latest)

    def _apply_time_windows(self) -> None:
        """
        Fix x[m,k,t] = 0 outside each instance's precedence time window.

        Optimum-preserving preprocessing: every fixed variable is one
        that C23/C24 already forbid from taking value 1. Reduces the
        binary count directly rather than relying on the solver's own
        presolve to rediscover the same implications.

        Raises
        ------
        ValueError
            If T_max is shorter than the |L|·|K| days that precedence
            alone requires, which would make every window empty and the
            model trivially infeasible. derive_t_max() always returns a
            horizon above this floor; only a manual T_max override can
            trigger it, and failing loudly here beats an unexplained
            infeasible solve.
        """
        m = self.model
        floor_days = len(self.sd.levels) * self.sd.n_m
        if self.params.T_max < floor_days:
            raise ValueError(
                f"T_max={self.params.T_max} is below the precedence floor "
                f"|L|·|K|={floor_days} days; no feasible schedule exists. "
                "Raise T_max or reduce the level/slice count."
            )

        n_fixed = 0
        for mod in m.M:
            for k in m.K:
                lo, hi = self.assembly_time_window(mod, k)
                for t in m.T:
                    if t < lo or t > hi:
                        m.x[mod, k, t].fix(0)
                        n_fixed += 1
        self.n_x_fixed = n_fixed

    # -----------------------------------------------------------------------
    # 4c. [MOD-11] Valid inequalities (redundant; tighten the relaxation)
    # -----------------------------------------------------------------------

    def _build_valid_inequalities(self) -> None:
        """
        Add redundant-but-valid cuts that hand the LP relaxation the
        combinatorial minima it cannot otherwise infer.

        Every inequality here is implied by the existing constraints
        over *integer* solutions, so the integer feasible set — and
        therefore the optimum — is unchanged. Their purpose is purely to
        raise the root LP bound: each mirrors one term of
        src.bounds.analytic_lower_bound_f1(), which is provably valid
        but which the relaxation on its own values far below truth.

        VI1  crane days   : sum_t w_t >= |L| * |K|          (C23/C24 + C25/C26)
        VI2  welder days  : sum_t g^W_t >= ceil(e^fac * |A|)   (C5 at t=T_max)
        VI3  crew days    : sum_t g^C_t >= ceil(e^site * |A|)  (C18 at t=T_max)
        VI4  line days    : sum_t n^L_t >= ceil(sum_p D_p / kappa)  (C1, C2)
        VI5  Path A trips : sum_t n^A_t >= ceil(V_total / q^A)      (C8, C6)
        VI6  Path B trips : sum_t n^B_t >= ceil(V_total / q^B)      (C12, C17)
        VI7  setups       : sum_t sigma_pt >= 1 for every p with D_p > 0
                                                          (C2 + CS1a/CS2/CS3)
        """
        import math as _math

        m  = self.model
        sd = self.sd
        p  = self.params

        n_a      = len(sd.module_ids) * sd.n_m          # |A|
        asm_days = len(sd.levels) * sd.n_m              # |L| * |K|
        v_total  = sum(sd.v_mod_m3[mod] * sd.n_m for mod in sd.module_ids)
        n_plates = sum(sd.d_p.values())

        # VI1: at least one crane-active day per (level, slice) pair.
        m.VI1_crane_days = pyo.Constraint(
            expr=sum(m.w[t] for t in m.T) >= asm_days,
            doc="(VI1) sum_t w_t ≥ |L|·|K| (MOD-11).",
        )

        # VI2/VI3: total effort pools, integer-rounded.
        m.VI2_welder_days = pyo.Constraint(
            expr=sum(m.g_W[t] for t in m.T) >= _math.ceil(p.e_fac * n_a),
            doc="(VI2) sum_t g^W_t ≥ ⌈e^fac·|A|⌉ (MOD-11).",
        )
        m.VI3_crew_days = pyo.Constraint(
            expr=sum(m.g_C[t] for t in m.T) >= _math.ceil(p.e_site * n_a),
            doc="(VI3) sum_t g^C_t ≥ ⌈e^site·|A|⌉ (MOD-11).",
        )

        # VI4: cutting capacity must cover total plate demand.
        m.VI4_line_days = pyo.Constraint(
            expr=sum(m.n_L[t] for t in m.T)
                 >= _math.ceil(n_plates / p.kappa),
            doc="(VI4) sum_t n^L_t ≥ ⌈Σ_p D_p/κ⌉ (MOD-11).",
        )

        # VI5/VI6: every module instance crosses each leg exactly once.
        m.VI5_trucks_A = pyo.Constraint(
            expr=sum(m.n_A[t] for t in m.T) >= _math.ceil(v_total / p.q_A),
            doc="(VI5) sum_t n^A_t ≥ ⌈V_total/q^A⌉ (MOD-11).",
        )
        m.VI6_trucks_B = pyo.Constraint(
            expr=sum(m.n_B[t] for t in m.T) >= _math.ceil(v_total / p.q_B),
            doc="(VI6) sum_t n^B_t ≥ ⌈V_total/q^B⌉ (MOD-11).",
        )

        # VI7: each demanded plate group is activated at least once.
        def _VI7(model, grp):
            if sd.d_p[grp] <= 0:
                return pyo.Constraint.Skip
            return sum(model.sigma[grp, t] for t in model.T) >= 1
        m.VI7_setups = pyo.Constraint(
            m.P, rule=_VI7,
            doc="(VI7) sum_t σ_{pt} ≥ 1 for every p with D_p > 0 (MOD-11).",
        )

        # --- Stage-duration cuts (F2 side) -------------------------------
        # VI1-VI7 all price cost variables and so leave the F2
        # relaxation untouched: measured root LP bound for F2 was 0.0
        # both before and after. The Delta variables are declared
        # NonNegativeReals, and C30a lets the LP push S_site up to
        # T_max+1 (zeta^B is only weakly linked to shipping through the
        # aggregated big-M C27c), so Delta_site collapses to its domain
        # floor of zero. These three cuts restore the bound directly.
        # They belong to the timing block and are deactivated with it in
        # a cost-only solve — see _apply_objective_mode.
        #
        # VI8  Delta_site >= |L|*|K|  (proven in src.bounds:
        #      assembly cannot start before S_site, and C23/C24 force
        #      |L|*|K| distinct assembly days thereafter)
        # VI9  Delta_fac  >= 1        (a stage span is at least one day)
        # VI10 Delta_wh   >= 1
        m.VI8_site_span = pyo.Constraint(
            expr=m.Delta_site >= asm_days,
            doc="(VI8) Δ_site ≥ |L|·|K| (MOD-11).",
        )
        m.VI9_fac_span = pyo.Constraint(
            expr=m.Delta_fac >= 1,
            doc="(VI9) Δ_fac ≥ 1 (MOD-11).",
        )
        m.VI10_wh_span = pyo.Constraint(
            expr=m.Delta_wh >= 1,
            doc="(VI10) Δ_wh ≥ 1 (MOD-11).",
        )

    # -----------------------------------------------------------------------
    # 5. Objectives
    # -----------------------------------------------------------------------

    def _build_objectives(self) -> None:
        """
        Build F1 (cost) and F2 (weighted duration) as Pyomo Objective objects.
        Stores the Pyomo expression references (F1_expr / F2_expr) so that
        src.bounds can evaluate them outside a solve.
        Corresponds to Section 1.4 in formulation/main.tex.
        """
        m = self.model

        # --- F1: total cost (Obj.1) -------------------------------------
        # Implements (Obj.1) from formulation/main.tex.
        # Crane idle penalty removed (MOD-4). F3 carbon removed (MOD-5).
        f1 = (
            sum(m.c_L * m.n_L[t] for t in m.T)          # production lines
            + sum(m.c_W * m.g_W[t] for t in m.T)        # welders
            + sum(m.c_A * m.n_A[t] for t in m.T)        # trucks Path A
            + sum(m.c_B * m.n_B[t] for t in m.T)        # trucks Path B
            + sum(m.c_C * m.g_C[t] for t in m.T)        # assembly crew
            + sum(m.h_pl * m.v_pl[p] * m.I_pl[p, t]     # plate holding
                  for p in m.P for t in m.T)
            + sum(m.h_wh * m.v_mod[mod] * m.I_WH[mod, t]  # wh holding
                  for mod in m.M for t in m.T)
            + sum(m.h_st * m.v_mod[mod] * m.I_ST[mod, t]  # site holding
                  for mod in m.M for t in m.T)
            + sum(m.c_cr * m.w[t] for t in m.T)         # crane ops
            + sum(m.c_su * m.sigma[p, t]                 # cutting setup
                  for p in m.P for t in m.T)
        )
        m.F1_expr = f1   # expose for bound evaluation (src.bounds)
        m.obj_F1  = pyo.Objective(expr=f1, sense=pyo.minimize,
                                   doc="(Obj.1) Minimize total cost F1.")

        # --- F2: weighted stage durations (Obj.2) -----------------------
        # Implements (Obj.2) from formulation/main.tex.
        f2 = (
            m.alpha_fac  * m.Delta_fac
            + m.alpha_wh   * m.Delta_wh
            + m.alpha_site * m.Delta_site
        )
        m.F2_expr = f2
        m.obj_F2  = pyo.Objective(expr=f2, sense=pyo.minimize,
                                   doc="(Obj.2) Minimize weighted stage duration F2.")

        # Start with F1 active (can be changed via solve())
        m.obj_F2.deactivate()
