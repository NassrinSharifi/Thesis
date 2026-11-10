"""
Result figures for a CP-SAT run.

Produces, for the cheapest and fastest schedules, a Gantt chart, inventory
levels, daily resources and a cost breakdown, plus the Pareto front.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator

from cp_instance import CPInstance

if TYPE_CHECKING:
    from cp_solve import FrontPoint

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_SOFT = "#52514e"
GRID = "#e4e3df"
BLUE, ORANGE, AQUA, YELLOW = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"
"""Categorical slots in the fixed, validated order."""

INSTANCE_ROW_LIMIT = 60
"""Above this many instances the Gantt groups rows by slice and level."""

plt.rcParams.update(
    {
        "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE,
        "axes.edgecolor": GRID,
        "axes.labelcolor": INK_SOFT,
        "axes.titlecolor": INK,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "xtick.color": INK_SOFT,
        "ytick.color": INK_SOFT,
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.7,
        "axes.axisbelow": True,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "font.size": 9,
        "legend.frameon": False,
    }
)


def save_all_plots(
    inst: CPInstance, points: list["FrontPoint"], folder: Path
) -> None:
    """
    Write every figure of the run.

    Parameters
    ----------
    inst : CPInstance
        The instance.
    points : list of FrontPoint
        Points found so far.
    folder : Path
        Output folder.
    """
    folder.mkdir(parents=True, exist_ok=True)
    _pareto(points, folder / "pareto_front.png")
    chosen = {min(points, key=lambda p: p.f1_eur).name: "cheapest"}
    chosen.setdefault(min(points, key=lambda p: p.f2_days).name, "fastest")
    for point in points:
        if point.name not in chosen:
            continue
        tag = chosen[point.name]
        title = (
            f"{tag.capitalize()} schedule: {point.f1_eur:,.0f} Toman, "
            f"weighted duration {point.f2_days:g} days"
        )
        _gantt(inst, point, title, folder / f"{tag}_gantt.png")
        _inventory(inst, point, title, folder / f"{tag}_inventory.png")
        _resources(inst, point, title, folder / f"{tag}_resources.png")
        _costs(point, title, folder / f"{tag}_costs.png")


def _save(figure: plt.Figure, path: Path) -> None:
    """Save and close a figure."""
    figure.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(figure)


def _project_horizon(point: "FrontPoint") -> int:
    """Return the last day on which anything happens."""
    return max(end for _, end in point.evaluation.spans.values())


def _gantt(inst: CPInstance, point: "FrontPoint", title: str, path: Path) -> None:
    """Draw the stage Gantt, by instance when small, else by slice and level."""
    s = point.schedule
    p = inst.params
    by_instance = len(inst.instances) <= INSTANCE_ROW_LIMIT
    if by_instance:
        keys = [(k, level, a) for a, ((_, k), level) in enumerate(
            zip(inst.instances, inst.instance_level)
        )]
        rows = {key: [key[2]] for key in sorted(keys)}
        labels = [
            f"{inst.module_ids[inst.instances[a][0]]}  S{k}" for k, _, a in rows
        ]
    else:
        rows = {}
        for a, ((_, k), level) in enumerate(zip(inst.instances, inst.instance_level)):
            rows.setdefault((k, level), []).append(a)
        rows = dict(sorted(rows.items()))
        labels = [f"S{k}  L{level}" for k, level in rows]

    cut_of: dict[int, list[int]] = {}
    for (a, _), day in s.cut.items():
        cut_of.setdefault(a, []).append(day)

    def spans(members: list[int]) -> list[tuple[int, int, str]]:
        first_cut = min(min(cut_of[a]) for a in members)
        last_weld = max(s.d_f[a] for a in members)
        first_wh = min(s.d_a[a] + p.L_A for a in members)
        last_wh = max(s.d_b[a] for a in members)
        first_site = min(s.d_b[a] + p.L_B for a in members)
        last_site = max(s.d_s[a] for a in members)
        return [
            (first_cut, last_weld, BLUE),
            (first_wh, last_wh, ORANGE),
            (first_site, last_site, AQUA),
        ]

    height = max(4.0, 0.26 * len(rows) + 1.4)
    figure, axis = plt.subplots(figsize=(10, height))
    band = 0.25
    for row, members in enumerate(rows.values()):
        for lane, (start, end, colour) in enumerate(spans(members)):
            axis.barh(
                row + (lane - 1) * band,
                end - start + 1,
                left=start - 0.5,
                height=band * 0.85,
                color=colour,
                linewidth=0,
            )
    axis.set_yticks(range(len(rows)), labels)
    axis.invert_yaxis()
    axis.set_xlim(0.5, _project_horizon(point) + 1)
    axis.xaxis.set_major_locator(MaxNLocator(integer=True))
    axis.set_xlabel("Day")
    axis.grid(axis="y", visible=False)
    axis.set_title(title)
    axis.legend(
        handles=[
            Patch(color=BLUE, label="Factory: first plate cut to last weld"),
            Patch(color=ORANGE, label="Warehouse: first arrival to last dispatch"),
            Patch(color=AQUA, label="Site: first arrival to last assembly"),
        ],
        loc="upper center",
        bbox_to_anchor=(0.5, -0.09),
        ncols=3,
    )
    _save(figure, path)


def _inventory(inst: CPInstance, point: "FrontPoint", title: str, path: Path) -> None:
    """Draw the four end-of-day storage levels against their capacities."""
    e = point.evaluation
    p = inst.params
    panels = [
        ("Cut-plate store", e.level_plate, p.Q_fac),
        ("Factory finished-module buffer", e.level_buffer, p.Q_fm),
        ("Warehouse", e.level_warehouse, p.Q_wh),
        ("Site store", e.level_site, p.Q_st),
    ]
    last = _project_horizon(point)
    figure, axes = plt.subplots(2, 2, figsize=(10, 6), sharex=True)
    for axis, (name, level, capacity) in zip(axes.flat, panels):
        axis.step(e.days[:last], level[:last], where="mid", color=BLUE, linewidth=2)
        axis.axhline(capacity, color=INK_SOFT, linewidth=1, linestyle="--")
        axis.set_ylim(0, capacity * 1.12)
        axis.set_title(name)
        axis.set_ylabel("End-of-day volume (m³)")
    for axis in axes[1]:
        axis.set_xlabel("Day")
        axis.xaxis.set_major_locator(MaxNLocator(integer=True))
    figure.suptitle(title, x=0.01, ha="left", fontsize=12, fontweight="bold")
    figure.legend(
        handles=[
            Line2D([], [], color=BLUE, linewidth=2, label="Level"),
            Line2D([], [], color=INK_SOFT, linestyle="--", label="Capacity"),
        ],
        loc="lower center",
        ncols=2,
    )
    figure.tight_layout(rect=(0, 0.05, 1, 0.97))
    _save(figure, path)


def _resources(inst: CPInstance, point: "FrontPoint", title: str, path: Path) -> None:
    """Draw daily lines, welders, trucks and crew against their limits."""
    e = point.evaluation
    p = inst.params
    panels = [
        ("Production lines", e.lines, p.L_bar),
        ("Welders", e.welders, p.W_bar),
        ("Trucks, path A", e.trucks_a, p.N_bar_A),
        ("Trucks, path B", e.trucks_b, p.N_bar_B),
        ("Assembly crew", e.crew, p.C_bar),
    ]
    last = _project_horizon(point)
    figure, axes = plt.subplots(5, 1, figsize=(10, 8), sharex=True)
    for axis, (name, values, limit) in zip(axes, panels):
        axis.bar(e.days[:last], values[:last], width=0.8, color=BLUE, linewidth=0)
        axis.axhline(limit, color=INK_SOFT, linewidth=1, linestyle="--")
        axis.set_ylim(0, limit * 1.2)
        axis.set_title(f"{name}  (total {int(values.sum())} per-day units)")
        axis.grid(axis="x", visible=False)
    axes[-1].set_xlabel("Day")
    axes[-1].xaxis.set_major_locator(MaxNLocator(integer=True))
    figure.suptitle(title, x=0.01, ha="left", fontsize=12, fontweight="bold")
    figure.legend(
        handles=[Line2D([], [], color=INK_SOFT, linestyle="--", label="Daily limit")],
        loc="lower center",
    )
    figure.tight_layout(rect=(0, 0.03, 1, 0.97))
    _save(figure, path)


def _costs(point: "FrontPoint", title: str, path: Path) -> None:
    """Draw the cost components, largest first."""
    items = sorted(point.evaluation.costs.items(), key=lambda kv: kv[1])
    figure, axis = plt.subplots(figsize=(8, 4.2))
    names = [name for name, _ in items]
    values = [value for _, value in items]
    axis.barh(names, values, color=BLUE, height=0.62, linewidth=0)
    for row, value in enumerate(values):
        axis.annotate(
            f"{value:,.0f}",
            (value, row),
            xytext=(4, 0),
            textcoords="offset points",
            va="center",
            color=INK,
        )
    axis.margins(x=0.12)
    axis.set_xlabel("Cost (Toman)")
    axis.grid(axis="y", visible=False)
    axis.set_title(title)
    _save(figure, path)


def _pareto(points: list["FrontPoint"], path: Path) -> None:
    """Draw the front; hollow markers are points without an optimality proof."""
    ordered = sorted(points, key=lambda p: p.f2_days)
    figure, axis = plt.subplots(figsize=(8, 5))
    axis.plot(
        [p.f2_days for p in ordered],
        [p.f1_eur for p in ordered],
        color=GRID,
        linewidth=2,
        drawstyle="steps-post",
        zorder=1,
    )
    for point in ordered:
        axis.scatter(
            point.f2_days,
            point.f1_eur,
            s=60,
            color=BLUE if point.certified else SURFACE,
            edgecolors=BLUE,
            linewidths=2,
            zorder=2,
        )
    axis.set_xlabel("Weighted duration F2 (days)")
    axis.set_ylabel("Total cost F1 (Toman)")
    axis.set_title(f"Cost against duration: {len(points)} schedules")
    axis.legend(
        handles=[
            Line2D([], [], marker="o", linestyle="", color=BLUE, label="Proven optimal"),
            Line2D(
                [],
                [],
                marker="o",
                linestyle="",
                markerfacecolor=SURFACE,
                markeredgecolor=BLUE,
                markeredgewidth=2,
                label="Best found (not proven)",
            ),
        ]
    )
    _save(figure, path)
