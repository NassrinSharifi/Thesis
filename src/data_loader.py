"""
Load and parse a gridshell structure data file into sets and parameters
required by the Pyomo model.

Works identically for both the synthetic dummy file and the real project
data (data/Structure-Data-v1.xlsx) — the schema is identical.

Expected sheets
---------------
"Steel Plates"
    Plate index | total area (mm2) | identical plate type index (group by area)

"Modules (for a half)"
    Type | Total number in structure | installation order index |
    edge A | edge B | edge C | edge D |
    module volume (mm3) | glass panel type | glass panel area (mm2)

Returned object
---------------
StructureData dataclass containing all sets and parameters needed to
instantiate GridshellMILP. Field names match the LaTeX notation in
formulation/main.tex.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Standard library
# ---------------------------------------------------------------------------
from dataclasses import dataclass, field
from pathlib import Path

# ---------------------------------------------------------------------------
# Third-party
# ---------------------------------------------------------------------------
import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Schema constants
# ---------------------------------------------------------------------------

EDGE_COLS = ["edge A", "edge B", "edge C", "edge D"]
"""Module-edge columns in the "Modules (for a half)" sheet. The number
of plates per module is defined by this schema list (len(EDGE_COLS)),
never by a literal in validation code."""


# ---------------------------------------------------------------------------
# Output dataclass
# ---------------------------------------------------------------------------

@dataclass
class StructureData:
    """
    Parsed structural data for one gridshell project.

    Every field maps to a set or parameter in formulation/main.tex.
    Values are Python primitives or numpy arrays — no Pyomo types.

    Parameters
    ----------
    Corresponds to Sets & Indices (Section 1.1) and Structural Parameters
    (Section 1.2) in formulation/main.tex.
    """

    # --- Sets (as sorted Python lists) -----------------------------------
    module_ids: list[str]
    """M: ordered list of module type labels, e.g. ['M0', 'M1', ...]."""

    group_ids: list[str]
    """P: ordered list of plate group labels, e.g. ['P-0', 'P-1', ...]."""

    levels: list[int]
    """L: sorted list of installation level indices, e.g. [0, 1, 2]."""

    level_to_modules: dict[int, list[str]]
    """M_ℓ: mapping from level index ℓ → list of module type labels at that level."""

    # --- Scalar structural parameters ------------------------------------
    n_m: int
    """N_m: total instances of each module type in the full structure,
    read from the 'Total number in structure' column (= number of
    slices; 2 for half-slices, but never assumed in code)."""

    theta_mm: float = 7.5
    """θ: plate thickness in mm [ASSUMPTION from project specification]."""

    # --- Arrays (indexed by module/group label) --------------------------
    a_mp: dict[tuple[str, str], int] = field(default_factory=dict)
    """
    a_{mp}: binary composition parameter.
    Key = (module_id, group_id); value ∈ {0, 1}.
    sum_p a_mp == 4 for all m.
    Implements the parameter a_{mp} from formulation/main.tex Section 1.2.
    """

    v_mod_m3: dict[str, float] = field(default_factory=dict)
    """
    v^mod_m: volume of one module of type m, in m³.
    Implements v^{mod}_m from formulation/main.tex Section 1.2.
    """

    v_pl_m3: dict[str, float] = field(default_factory=dict)
    """
    v^pl_p: volume of one plate of group p, in m³.
    Computed as area_mm2 * theta_mm * 1e-9.
    Implements v^{pl}_p from formulation/main.tex Section 1.2.
    """

    d_p: dict[str, int] = field(default_factory=dict)
    """
    D_p: total plate demand for group p over the full structure.
    D_p = sum_m a_mp * N_m.
    Implements D_p from formulation/main.tex Section 1.2.
    """

    level_of_module: dict[str, int] = field(default_factory=dict)
    """ℓ(m): installation level index for each module type."""
    

# ---------------------------------------------------------------------------
# Loader
# ---------------------------------------------------------------------------

def load_structure_data(path: str | Path, theta_mm: float = 7.5) -> StructureData:
    """
    Parse a gridshell structure .xlsx file and return a StructureData object.

    Parameters
    ----------
    path : str or Path
        Path to the .xlsx file (dummy or real data).
    theta_mm : float, optional
        Plate thickness in mm used to convert area to volume (default 7.5 mm).
        [ASSUMPTION] from project specification; no thickness column in data.

    Returns
    -------
    StructureData
        Fully populated dataclass ready for GridshellMILP.__init__.

    Raises
    ------
    ValueError
        If structural invariants are violated in the loaded data.
    FileNotFoundError
        If the .xlsx file does not exist at *path*.
    """
    path = Path(path).resolve()
    if not path.exists():
        raise FileNotFoundError(f"Data file not found: {path}")

    xl = pd.ExcelFile(path, engine="openpyxl")
    df_plates = xl.parse("Steel Plates")
    df_mods   = xl.parse("Modules (for a half)")

    # ------------------------------------------------------------------
    # 1. Build module set and basic module parameters
    # ------------------------------------------------------------------
    module_ids = list(df_mods["Type"].astype(str))

    level_of_module: dict[str, int] = {}
    for _, row in df_mods.iterrows():
        level_of_module[str(row["Type"])] = int(row["installation order index"])

    levels = sorted(set(level_of_module.values()))

    level_to_modules: dict[int, list[str]] = {lv: [] for lv in levels}
    for mod, lv in level_of_module.items():
        level_to_modules[lv].append(mod)

    n_m = int(df_mods["Total number in structure"].iloc[0])
    # Validate all modules have the same N_m
    if not (df_mods["Total number in structure"] == n_m).all():
        raise ValueError("Not all modules share the same 'Total number in structure'.")

    # Module volume: mm³ → m³
    v_mod_m3: dict[str, float] = {}
    for _, row in df_mods.iterrows():
        v_mod_m3[str(row["Type"])] = float(row["module volume (mm3)"]) * 1e-9

    # ------------------------------------------------------------------
    # 2. Build plate group set and volumes
    #    One representative area per group (from the first occurrence in plates).
    # ------------------------------------------------------------------
    grp_col = "identical plate type index (group by area)"
    area_col = "total area (mm2)"

    group_area: dict[str, float] = {}
    for _, row in df_plates.iterrows():
        grp = str(row[grp_col])
        if grp not in group_area:
            group_area[grp] = float(row[area_col])

    group_ids = sorted(group_area.keys())

    v_pl_m3: dict[str, float] = {
        grp: area * theta_mm * 1e-9
        for grp, area in group_area.items()
    }

    # ------------------------------------------------------------------
    # 3. Build a_mp from edge columns (schema constant EDGE_COLS)
    # ------------------------------------------------------------------
    # plate_index → group_id
    plate_to_group: dict[str, str] = {}
    for _, row in df_plates.iterrows():
        plate_to_group[str(row["Plate index"])] = str(row[grp_col])

    a_mp: dict[tuple[str, str], int] = {}
    for mod in module_ids:
        for grp in group_ids:
            a_mp[(mod, grp)] = 0

    for _, row in df_mods.iterrows():
        mod = str(row["Type"])
        for ecol in EDGE_COLS:
            plate_idx = str(row[ecol])
            grp = plate_to_group[plate_idx]
            a_mp[(mod, grp)] = 1

    # ------------------------------------------------------------------
    # 4. Compute D_p = sum_m a_mp * N_m
    # ------------------------------------------------------------------
    d_p: dict[str, int] = {}
    for grp in group_ids:
        total = sum(a_mp[(mod, grp)] for mod in module_ids) * n_m
        d_p[grp] = total

    # ------------------------------------------------------------------
    # 5. Validate structural invariants
    # ------------------------------------------------------------------
    _validate(module_ids, group_ids, a_mp, d_p, n_m, v_mod_m3, v_pl_m3)

    return StructureData(
        module_ids=module_ids,
        group_ids=group_ids,
        levels=levels,
        level_to_modules=level_to_modules,
        n_m=n_m,
        theta_mm=theta_mm,
        a_mp=a_mp,
        v_mod_m3=v_mod_m3,
        v_pl_m3=v_pl_m3,
        d_p=d_p,
        level_of_module=level_of_module,
    )


# ---------------------------------------------------------------------------
# Internal validation
# ---------------------------------------------------------------------------

def _validate(
    module_ids: list[str],
    group_ids: list[str],
    a_mp: dict[tuple[str, str], int],
    d_p: dict[str, int],
    n_m: int,
    v_mod_m3: dict[str, float],
    v_pl_m3: dict[str, float],
) -> None:
    """
    Check all structural invariants stated in formulation/main.tex Section 1.7
    (Data Validation Summary).

    Parameters
    ----------
    module_ids, group_ids : list of str
        Set labels.
    a_mp : dict
        Binary incidence parameter.
    d_p : dict
        Total plate demand per group.
    n_m : int
        Instances per module type.
    v_mod_m3, v_pl_m3 : dict
        Volume dictionaries.

    Raises
    ------
    ValueError
        On first invariant violation found.
    """
    errors: list[str] = []
    n_edges = len(EDGE_COLS)   # plates per module, from the schema

    # V1: sum_p a_mp == n_edges for all m
    for mod in module_ids:
        s = sum(a_mp[(mod, grp)] for grp in group_ids)
        if s != n_edges:
            errors.append(
                f"V1: module {mod} has sum_p a_mp={s}, expected {n_edges}"
            )

    # V2: per-module group distinctness (binary check: max a_mp ∈ {0,1})
    for mod in module_ids:
        for grp in group_ids:
            v = a_mp[(mod, grp)]
            if v not in (0, 1):
                errors.append(f"V2: a_mp[{mod},{grp}]={v} not binary")

    # V3: D_p must be a positive multiple of N_m (D_p = usage_count * N_m
    # by construction; the specific value set, e.g. {4, 8} for the real
    # data with N_m = 2, is dataset-dependent and never hardcoded).
    for grp in group_ids:
        if d_p[grp] <= 0 or d_p[grp] % n_m != 0:
            errors.append(
                f"V3: group {grp} D_p={d_p[grp]} is not a positive "
                f"multiple of N_m={n_m}"
            )

    # V5: all volumes positive
    for mod, vol in v_mod_m3.items():
        if vol <= 0:
            errors.append(f"V5: module {mod} volume={vol} not positive")
    for grp, vol in v_pl_m3.items():
        if vol <= 0:
            errors.append(f"V5: group {grp} plate volume={vol} not positive")

    if errors:
        raise ValueError(
            "Structural invariant violations in loaded data:\n"
            + "\n".join(f"  {e}" for e in errors)
        )

    print(f"[data_loader] Loaded: |M|={len(module_ids)}, |P|={len(group_ids)}, "
          f"N_m={n_m}")
    print(f"  D_p range: [{min(d_p.values())}, {max(d_p.values())}]  "
          f"v_mod range (m³): [{min(v_mod_m3.values()):.4f}, "
          f"{max(v_mod_m3.values()):.4f}]")
    print("  Structural invariants: PASS")
