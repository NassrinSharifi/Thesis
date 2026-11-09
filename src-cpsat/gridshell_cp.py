"""
CP-SAT model of the gridshell supply chain.

Implements formulation/CP-formulation.tex constraint by constraint; every
private builder names the constraints it adds.
"""

from __future__ import annotations

from ortools.sat.python import cp_model as cp

from cp_instance import MPD_PER_PD, CPInstance


class GridshellCP:
    """
    One CP-SAT model of the instance.

    Corresponds to (Obj.1), (Obj.2) and (CP1)-(CP26). The objective and any
    bounds on it are applied afterwards with ``minimize`` and ``add_bound``.

    Attributes
    ----------
    f1, f2 : LinearExpr
        Objective expressions, in micro-EUR and hundredths of a day.
    variables : list of IntVar
        Every variable in creation order, used to transfer solutions as hints.
    """

    model: cp.CpModel
    variables: list[cp.IntVar]

    def __init__(self, instance: CPInstance) -> None:
        self.inst = instance
        self.params = instance.params
        self.model = cp.CpModel()
        self.variables = []
        self.horizon = self.params.T_max
        self.days = list(range(1, self.horizon + 1))
        self._add_event_variables()
        self._add_supply_chain()
        self._add_storage_capacity()
        self._add_daily_labour_and_lines()
        self._add_trucks()
        self._add_campaigns()
        self._add_site_assembly()
        self._add_stage_spans()
        self._define_objectives()

    # ------------------------------------------------------------------
    # Public
    # ------------------------------------------------------------------

    def minimize(self, objective: str) -> None:
        """
        Set the objective.

        Parameters
        ----------
        objective : {"F1", "F2"}
            Objective to minimise.
        """
        self.model.minimize({"F1": self.f1, "F2": self.f2}[objective])

    def add_bound(self, f1_ub: int | None = None, f2_ub: int | None = None) -> None:
        """
        Add upper bounds on the objectives (epsilon-constraint).

        Parameters
        ----------
        f1_ub : int or None
            Bound on F1, in micro-EUR.
        f2_ub : int or None
            Bound on F2, in hundredths of a day.
        """
        if f1_ub is not None:
            self.model.add(self.f1 <= f1_ub)
        if f2_ub is not None:
            self.model.add(self.f2 <= f2_ub)

    def fix_events(self, schedule) -> None:
        """
        Fix every event day, leaving only the auxiliary variables free.

        Parameters
        ----------
        schedule : Schedule
            Event days to impose.
        """
        for var, day in zip(self.d_f, schedule.d_f, strict=True):
            self.model.add(var == day)
        for var, day in zip(self.d_a, schedule.d_a, strict=True):
            self.model.add(var == day)
        for var, day in zip(self.d_b, schedule.d_b, strict=True):
            self.model.add(var == day)
        for var, day in zip(self.d_s, schedule.d_s, strict=True):
            self.model.add(var == day)
        for key, var in self.cut.items():
            self.model.add(var == schedule.cut[key])

    def add_hint(self, values: list[int]) -> None:
        """
        Hint a previous solution of an identically built model.

        Parameters
        ----------
        values : list of int
            Values aligned with ``variables``.
        """
        for variable, value in zip(self.variables, values, strict=True):
            self.model.add_hint(variable, value)

    # ------------------------------------------------------------------
    # Variables
    # ------------------------------------------------------------------

    def _int(self, low: int, high: int, name: str) -> cp.IntVar:
        """Create and register an integer variable."""
        variable = self.model.new_int_var(low, high, name)
        self.variables.append(variable)
        return variable

    def _bool(self, name: str) -> cp.IntVar:
        """Create and register a boolean variable."""
        variable = self.model.new_bool_var(name)
        self.variables.append(variable)
        return variable

    def _day(self, name: str) -> cp.IntVar:
        """Create a day variable with domain [1, T_max]."""
        return self._int(1, self.horizon, name)

    def _add_event_variables(self) -> None:
        """Create the event days c, d^F, d^A, d^B and d^S."""
        count = len(self.inst.instances)
        self.d_f = [self._day(f"dF_{a}") for a in range(count)]
        self.d_a = [self._day(f"dA_{a}") for a in range(count)]
        self.d_b = [self._day(f"dB_{a}") for a in range(count)]
        self.d_s = [self._day(f"dS_{a}") for a in range(count)]
        self.cut = {
            (a, p): self._day(f"c_{a}_{p}") for a, p in self.inst.requirements
        }

    # ------------------------------------------------------------------
    # Constraints
    # ------------------------------------------------------------------

    def _wait(self, start, end, name: str) -> tuple[cp.IntVar, cp.IntervalVar]:
        """Create a waiting time and its interval from ``start`` to ``end``."""
        length = self._int(0, self.horizon, f"lam_{name}")
        interval = self.model.new_interval_var(start, length, end, f"iv_{name}")
        return length, interval

    def _add_supply_chain(self) -> None:
        """Add (CP1)-(CP4): one interval for each stay in a store."""
        lead_a, lead_b = self.params.L_A, self.params.L_B
        self.wait_pl, self.iv_pl = {}, {}
        for (a, p), cut_day in self.cut.items():
            self.wait_pl[a, p], self.iv_pl[a, p] = self._wait(
                cut_day, self.d_f[a], f"pl_{a}_{p}"
            )
        self.wait_fm, self.iv_fm = [], []
        self.wait_wh, self.iv_wh = [], []
        self.wait_st, self.iv_st = [], []
        for a in range(len(self.inst.instances)):
            length, interval = self._wait(self.d_f[a], self.d_a[a], f"fm_{a}")
            self.wait_fm.append(length)
            self.iv_fm.append(interval)
            length, interval = self._wait(
                self.d_a[a] + lead_a, self.d_b[a], f"wh_{a}"
            )
            self.wait_wh.append(length)
            self.iv_wh.append(interval)
            length, interval = self._wait(
                self.d_b[a] + lead_b, self.d_s[a], f"st_{a}"
            )
            self.wait_st.append(length)
            self.iv_st.append(interval)

    def _module_volumes(self) -> list[int]:
        """Return the rounded-up volume of each instance."""
        return [self.inst.v_mod_up[m] for m, _ in self.inst.instances]

    def _add_storage_capacity(self) -> None:
        """Add (CP5)-(CP8): end-of-day capacity of the four stores."""
        inst = self.inst
        plate_volumes = [inst.v_pl_up[p] for _, p in self.cut]
        self.model.add_cumulative(list(self.iv_pl.values()), plate_volumes, inst.Q_fac)
        volumes = self._module_volumes()
        self.model.add_cumulative(self.iv_fm, volumes, inst.Q_fm)
        self.model.add_cumulative(self.iv_wh, volumes, inst.Q_wh)
        self.model.add_cumulative(self.iv_st, volumes, inst.Q_st)

    def _add_daily_cumulative(
        self,
        event_days: list[cp.IntVar],
        demand: int,
        unit: int,
        limit: int,
        name: str,
    ) -> list[cp.IntVar]:
        """
        Add one-day tasks with a capacity chosen per day.

        Implements the pseudo-task device of (CP9)-(CP11): on each day a fixed
        task consumes the capacity not hired.

        Parameters
        ----------
        event_days : list of IntVar
            Day of each task.
        demand : int
            Resource use of each task.
        unit : int
            Capacity provided by one hired unit.
        limit : int
            Maximum hired units per day.
        name : str
            Prefix of the created variables.

        Returns
        -------
        list of IntVar
            Hired units per day.
        """
        hired = [self._int(0, limit, f"{name}_{t}") for t in self.days]
        intervals = [
            self.model.new_fixed_size_interval_var(day, 1, f"{name}_task_{i}")
            for i, day in enumerate(event_days)
        ]
        demands: list = [demand] * len(event_days)
        capacity = unit * limit
        for t, units in zip(self.days, hired):
            intervals.append(
                self.model.new_fixed_size_interval_var(t, 1, f"{name}_idle_{t}")
            )
            demands.append(capacity - unit * units)
        self.model.add_cumulative(intervals, demands, capacity)
        return hired

    def _add_daily_labour_and_lines(self) -> None:
        """Add (CP9) lines, (CP10) welders and (CP11) crew."""
        p = self.params
        self.lines = self._add_daily_cumulative(
            list(self.cut.values()), 1, p.kappa, p.L_bar, "nL"
        )
        self.welders = self._add_daily_cumulative(
            self.d_f, self.inst.e_fac, MPD_PER_PD, p.W_bar, "gW"
        )
        self.crew = self._add_daily_cumulative(
            self.d_s, self.inst.e_site, MPD_PER_PD, p.C_bar, "gC"
        )

    def _add_path(
        self,
        days: list[cp.IntVar],
        capacity: int,
        minimum: int,
        fleet: int,
        name: str,
    ) -> list[cp.IntVar]:
        """Add (CP12) and (CP13)/(CP14) for one path; return trucks per day."""
        inst = self.inst
        per_day: dict[int, list[cp.IntVar]] = {t: [] for t in self.days}
        for a, day in enumerate(days):
            flags = [self._bool(f"chi{name}_{a}_{t}") for t in self.days]
            self.model.add_map_domain(day, flags, 1)
            for t, flag in zip(self.days, flags):
                per_day[t].append(flag)
        up = self._module_volumes()
        down = [inst.v_mod_down[m] for m, _ in inst.instances]
        trucks = [self._int(0, fleet, f"n{name}_{t}") for t in self.days]
        for t, count in zip(self.days, trucks):
            flags = per_day[t]
            self.model.add(
                cp.LinearExpr.weighted_sum(flags, up) <= capacity * count
            )
            self.model.add(
                cp.LinearExpr.weighted_sum(flags, down) >= minimum * count
            )
        return trucks

    def _add_trucks(self) -> None:
        """Add (CP12)-(CP14) for both paths."""
        inst, p = self.inst, self.params
        self.trucks_a = self._add_path(self.d_a, inst.q_A, inst.mu_A, p.N_bar_A, "A")
        self.trucks_b = self._add_path(self.d_b, inst.q_B, inst.mu_B, p.N_bar_B, "B")

    def _add_campaigns(self) -> None:
        """Add (CP15)-(CP20): cutting campaigns and setup waivers."""
        model = self.model
        self.beta: list[list[cp.IntVar]] = []
        self.used: list[list[cp.IntVar]] = []
        self.waive: list[list[cp.IntVar]] = []
        for p, members in enumerate(self.inst.consumers):
            count = len(members)
            beta = [self._day(f"beta_{p}_{b}") for b in range(count)]
            used = [self._bool(f"rho_{p}_{b}") for b in range(count)]
            waive = [self._bool(f"xi_{p}_{b}") for b in range(1, count)]
            assigned: list[list[cp.IntVar]] = [[] for _ in range(count)]
            for a in members:
                row = [self._bool(f"x_{a}_{p}_{b}") for b in range(count)]
                model.add_exactly_one(row)  # (CP15)
                for b, flag in enumerate(row):
                    model.add(self.cut[a, p] == beta[b]).only_enforce_if(flag)  # (CP16)
                    model.add_implication(flag, used[b])  # (CP16)
                    assigned[b].append(flag)
            for b in range(count):
                model.add_bool_or([used[b].negated(), *assigned[b]])  # (CP17)
            model.add(used[0] == 1)  # (CP18)
            for b in range(1, count):
                model.add_implication(used[b], used[b - 1])  # (CP18)
                model.add(beta[b] >= beta[b - 1] + 1).only_enforce_if(used[b])  # (CP19)
                model.add(beta[b] == self.horizon).only_enforce_if(  # (CP19)
                    used[b].negated()
                )
                flag = waive[b - 1]
                model.add_implication(flag, used[b])  # (CP20)
                model.add(beta[b] == beta[b - 1] + 1).only_enforce_if(flag)  # (CP20)
            self.beta.append(beta)
            self.used.append(used)
            self.waive.append(waive)

    def _add_site_assembly(self) -> None:
        """Add (CP21)-(CP24): level and slice precedence on site."""
        inst, p = self.inst, self.params
        members = {
            (k, level): [
                a
                for a, (_, slice_k) in enumerate(inst.instances)
                if slice_k == k and inst.instance_level[a] == level
            ]
            for k in inst.slices
            for level in inst.levels
        }
        self.gamma = {key: self._day(f"gamma_{key[0]}_{key[1]}") for key in members}
        for key, instances in members.items():
            self.model.add_max_equality(  # (CP21)
                self.gamma[key], [self.d_s[a] for a in instances]
            )
        for k in inst.slices:
            for lower, upper in zip(inst.levels, inst.levels[1:]):
                for a in members[k, upper]:
                    self.model.add(  # (CP22)
                        self.d_s[a] >= self.gamma[k, lower] + p.delta_level
                    )
        top, bottom = inst.levels[-1], inst.levels[0]
        for earlier, later in zip(inst.slices, inst.slices[1:]):
            if p.sequential_slices:
                for a in members[later, bottom]:
                    self.model.add(  # (CP23)
                        self.d_s[a] >= self.gamma[earlier, top] + p.delta_slice
                    )
            else:
                self.model.add(  # (CP24)
                    self.gamma[earlier, top] <= self.gamma[later, top]
                )

    def _add_stage_spans(self) -> None:
        """Add (CP25)-(CP26): exact stage starts, ends and durations."""
        model, p = self.model, self.params
        model.add_min_equality(1, [beta[0] for beta in self.beta])  # (CP25)
        self.end_fac = self._day("F_fac")
        self.start_wh = self._day("S_wh")
        self.end_wh = self._day("F_wh")
        self.start_site = self._day("S_site")
        self.end_site = self._day("F_site")
        model.add_max_equality(self.end_fac, self.d_a)
        model.add_min_equality(self.start_wh, [d + p.L_A for d in self.d_a])
        model.add_max_equality(self.end_wh, self.d_b)
        model.add_min_equality(self.start_site, [d + p.L_B for d in self.d_b])
        model.add_max_equality(self.end_site, self.d_s)
        self.dur_fac = self._day("D_fac")
        self.dur_wh = self._day("D_wh")
        self.dur_site = self._day("D_site")
        model.add(self.dur_fac == self.end_fac)  # S_fac = 1 by (CP25)
        model.add(self.dur_wh == self.end_wh - self.start_wh + 1)
        model.add(self.dur_site == self.end_site - self.start_site + 1)

    # ------------------------------------------------------------------
    # Objectives
    # ------------------------------------------------------------------

    def _define_objectives(self) -> None:
        """Build the expressions of (Obj.1) and (Obj.2)."""
        inst = self.inst
        terms: list[cp.IntVar] = []
        coefficients: list[int] = []

        def add(variables: list[cp.IntVar], coefficient: int) -> None:
            terms.extend(variables)
            coefficients.extend([coefficient] * len(variables))

        add(self.lines, inst.c_L)
        add(self.welders, inst.c_W)
        add(self.trucks_a, inst.c_A)
        add(self.trucks_b, inst.c_B)
        add(self.crew, inst.c_C)
        add([self.dur_site], inst.c_cr)
        for (a, p), wait in self.wait_pl.items():
            add([wait], inst.h_pl * inst.v_pl_up[p])
        for a, volume in enumerate(self._module_volumes()):
            add([self.wait_wh[a]], inst.h_wh * volume)
            add([self.wait_st[a]], inst.h_st * volume)
        for used, waive in zip(self.used, self.waive):
            add(used, inst.c_su)
            add(waive, -inst.c_su)
        self.f1 = cp.LinearExpr.weighted_sum(terms, coefficients)
        self.f2 = (
            inst.alpha_fac * self.dur_fac
            + inst.alpha_wh * self.dur_wh
            + inst.alpha_site * self.dur_site
        )
