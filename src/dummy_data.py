"""
Generate and validate a synthetic dummy dataset for Phase 2a model verification.

The output file mirrors the exact schema of data/Structure-Data-v1.xlsx so that
src/data_loader.py can load dummy and real data through the same code path.

Sheet 1 — "Steel Plates":
    Plate index | total area (mm2) | identical plate type index (group by area)

Sheet 2 — "Modules (for a half)":
    Type | Total number in structure | installation order index |
    edge A | edge B | edge C | edge D |
    module volume (mm3) | glass panel type | glass panel area (mm2)

Dummy scale (minimal, approved):
    |M| = 6 module types  (M0–M5)
    |L| = 3 install levels {0, 1, 2}, each with 2 modules
    |K| = 2 half-slices (implicit; N_m = 2 for all m)
    |P| = 8 plate groups (P-0 – P-7)
    D_p distribution: first 4 groups have D_p=8, last 4 have D_p=4

Structural invariants validated before write:
    (V1) sum_p a_mp = 4  for all m
    (V2) 4 distinct groups per module
    (V3) D_p in {4, 8}  for all p
    (V4) closed system:  sum_m a_mp * N_m == D_p  for all p
    (V5) all plate areas and module volumes positive
"""

# ---------------------------------------------------------------------------
# Standard library
# ---------------------------------------------------------------------------
from __future__ import annotations

import math
from pathlib import Path

# ---------------------------------------------------------------------------
# Third-party
# ---------------------------------------------------------------------------
import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Schema constants
# ---------------------------------------------------------------------------

EDGES = ["A", "B", "C", "D"]
"""Edge letters of the module schema; one plate per edge. The number of
plates per module is len(EDGES) everywhere — never a literal 4."""


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def generate_dummy_dataset(out_path: str | Path, seed: int = 42) -> Path:
    """
    Build a minimal synthetic gridshell dataset and write it to *out_path*.

    The dataset has 6 module types, 8 plate groups, 3 installation levels,
    and is validated against all structural invariants before writing.

    Parameters
    ----------
    out_path : str or Path
        Destination file path for the generated .xlsx file.
    seed : int, optional
        Random seed for reproducible incidence construction (default 42).

    Returns
    -------
    Path
        Absolute path to the written file.

    Raises
    ------
    AssertionError
        If any structural invariant is violated (bug in generator).
    """
    rng = np.random.default_rng(seed)
    out_path = Path(out_path).resolve()

    # ------------------------------------------------------------------
    # 1. Define sets
    # ------------------------------------------------------------------
    module_ids = [f"M{i}" for i in range(6)]   # M0–M5
    group_ids  = [f"P-{i}" for i in range(8)]  # P-0–P-7

    # Installation order index: L0→M0,M1 | L1→M2,M3 | L2→M4,M5
    # Using large numbers (0,1,2) matching the real data's integer index field.
    install_level = {
        "M0": 0, "M1": 0,
        "M2": 1, "M3": 1,
        "M4": 2, "M5": 2,
    }

    n_m = 2  # N_m = 2 for all module types (one per half-slice)

    # ------------------------------------------------------------------
    # 2. Construct a_mp incidence matrix
    #    Per-half-slice group degrees: [4,4,4,4,2,2,2,2]
    #    => D_p = 2 * degree = [8,8,8,8,4,4,4,4]
    #    Each module uses exactly 4 distinct groups (one per edge).
    # ------------------------------------------------------------------
    n_mod   = len(module_ids)   # 6
    n_grp   = len(group_ids)    # 8
    n_edges = len(EDGES)

    # Target per-half degrees (sum must equal n_mod * n_edges = 24)
    half_degrees = [4, 4, 4, 4, 2, 2, 2, 2]
    assert sum(half_degrees) == n_mod * n_edges, "Degree sum mismatch"

    a_mp = _build_incidence(n_mod, n_grp, half_degrees, rng, n_edges)

    # ------------------------------------------------------------------
    # 3. Validate incidence
    # ------------------------------------------------------------------
    _validate_incidence(a_mp, module_ids, group_ids, n_m, half_degrees,
                        n_edges)

    # ------------------------------------------------------------------
    # 4. Assign plate areas per group
    #    Representative area in mm² (positive, spread across real range)
    #    Real range for v_mod: 0.003–1.102 m³; plate areas drive v_pl.
    # ------------------------------------------------------------------
    # Areas in mm²: 100k–900k range → v_pl = area * 7.5e-9 m³ ∈ [7.5e-4, 6.75e-3]
    base_areas_mm2 = {
        "P-0": 900_000, "P-1": 750_000, "P-2": 600_000, "P-3": 480_000,
        "P-4": 360_000, "P-5": 250_000, "P-6": 170_000, "P-7": 100_000,
    }

    # ------------------------------------------------------------------
    # 5. Module volumes in mm³
    #    Real range: 0.003–1.102 m³ → 3e6–1.102e9 mm³
    #    Assign plausible values increasing from level 0 to 2.
    # ------------------------------------------------------------------
    mod_volumes_mm3 = {
        "M0": 180_000_000, "M1": 200_000_000,   # level 0
        "M2": 350_000_000, "M3": 390_000_000,   # level 1
        "M4": 600_000_000, "M5": 650_000_000,   # level 2
    }

    # ------------------------------------------------------------------
    # 6. Build Steel Plates sheet
    #    One row per plate instance: 6 mods × 4 edges = 24 rows (one half).
    #    Plate index format: <edge_letter>-<module_index>
    #    Edge letter assignment: edges A/B/C/D ↔ first 4 groups for that module.
    # ------------------------------------------------------------------
    plates_rows = []
    # Map group_id → assigned plate instances (for validation)
    group_plate_count: dict[str, int] = {g: 0 for g in group_ids}

    # Module → ordered list of group ids (the rows where a_mp=1)
    module_to_groups: dict[str, list[str]] = {}
    for mi, mod in enumerate(module_ids):
        grps = [group_ids[pi] for pi in range(n_grp) if a_mp[mi, pi] == 1]
        assert len(grps) == n_edges
        module_to_groups[mod] = grps

    for mi, mod in enumerate(module_ids):
        grps = module_to_groups[mod]
        for ei, (edge, grp) in enumerate(zip(EDGES, grps)):
            plate_idx = f"{edge}-{mi}"
            area_mm2  = base_areas_mm2[grp]
            plates_rows.append({
                "Plate index": plate_idx,
                "total area (mm2)": area_mm2,
                "identical plate type index (group by area)": grp,
            })
            group_plate_count[grp] += 1

    df_plates = pd.DataFrame(plates_rows)

    # ------------------------------------------------------------------
    # 7. Build Modules sheet
    # ------------------------------------------------------------------
    mods_rows = []
    for mi, mod in enumerate(module_ids):
        row = {
            "Type": mod,
            "Total number in structure": n_m,
            "installation order index": install_level[mod],
        }
        for edge in EDGES:
            row[f"edge {edge}"] = f"{edge}-{mi}"
        row.update({
            "module volume (mm3)": mod_volumes_mm3[mod],
            "glass panel type": f"G-{mi}",      # out of scope; kept for schema
            "glass panel area (mm2)": 1_000_000, # dummy value; unused
        })
        mods_rows.append(row)
    df_mods = pd.DataFrame(mods_rows)

    # ------------------------------------------------------------------
    # 8. Final invariant check on the DataFrames before writing
    # ------------------------------------------------------------------
    _validate_dataframes(df_plates, df_mods, a_mp, module_ids, group_ids,
                         n_m, half_degrees)

    # ------------------------------------------------------------------
    # 9. Write to Excel
    # ------------------------------------------------------------------
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        df_plates.to_excel(writer, sheet_name="Steel Plates", index=False)
        df_mods.to_excel(writer, sheet_name="Modules (for a half)", index=False)

    print(f"[dummy_data] Written: {out_path}")
    print(f"  Modules: {n_mod}  |  Groups: {n_grp}  |  Plates (per half): {len(df_plates)}")
    print(f"  D_p values: {[n_m * half_degrees[i] for i in range(n_grp)]}")
    print("  All structural invariants: PASS")

    return out_path


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _build_incidence(
    n_mod: int,
    n_grp: int,
    half_degrees: list[int],
    rng: np.random.Generator,
    n_edges: int,
) -> np.ndarray:
    """
    Build a binary (n_mod × n_grp) incidence matrix where:
      - Each row sums to n_edges (each module uses exactly one group
        per edge).
      - Each column i sums to half_degrees[i].
      - All n_edges groups per module are distinct.

    Uses a degree-sequence graph construction (configuration model analog):
    expand groups into a pool of slots, shuffle, and assign n_edges slots
    per module. Falls back to rejection resampling if needed.

    Parameters
    ----------
    n_mod : int
        Number of module types.
    n_grp : int
        Number of plate group types.
    half_degrees : list of int
        Target per-half-slice degree for each group (length n_grp).
    rng : np.random.Generator
        Seeded RNG.
    n_edges : int
        Plates per module (= len(EDGES) from the schema).

    Returns
    -------
    np.ndarray of shape (n_mod, n_grp), dtype int, values in {0, 1}.
    """
    max_attempts = 1000
    for attempt in range(max_attempts):
        # Build slot pool: group g appears half_degrees[g] times
        pool = []
        for g, deg in enumerate(half_degrees):
            pool.extend([g] * deg)
        rng.shuffle(pool)

        a = np.zeros((n_mod, n_grp), dtype=int)
        valid = True
        for mod_i in range(n_mod):
            slot_start = mod_i * n_edges
            slot_end   = slot_start + n_edges
            chosen = pool[slot_start:slot_end]
            if len(set(chosen)) < n_edges:
                # Duplicate group in this module — retry
                valid = False
                break
            for g in chosen:
                a[mod_i, g] = 1

        if valid:
            return a

    raise RuntimeError(
        f"Could not build a valid incidence matrix in {max_attempts} attempts. "
        "Try a different seed or adjust degree sequence."
    )


def _validate_incidence(
    a_mp: np.ndarray,
    module_ids: list[str],
    group_ids: list[str],
    n_m: int,
    half_degrees: list[int],
    n_edges: int,
) -> None:
    """
    Assert all structural invariants on the incidence matrix a_mp.

    Parameters
    ----------
    a_mp : np.ndarray
        Binary incidence matrix, shape (|M|, |P|).
    module_ids : list of str
        Module type labels.
    group_ids : list of str
        Plate group labels.
    n_m : int
        Total instances per module type (= number of slices).
    half_degrees : list of int
        Expected per-half column sums.
    n_edges : int
        Plates per module (= len(EDGES) from the schema).
    """
    n_mod, n_grp = a_mp.shape

    # V1: row sums == n_edges
    row_sums = a_mp.sum(axis=1)
    for i, s in enumerate(row_sums):
        assert s == n_edges, (
            f"V1 FAIL: module {module_ids[i]} has row-sum={s}, "
            f"expected {n_edges}"
        )

    # V2: per-module group distinctness (guaranteed by binary matrix with
    #     row-sum n_edges, but verify anyway)
    for i in range(n_mod):
        grp_cols = [j for j in range(n_grp) if a_mp[i, j] == 1]
        assert len(set(grp_cols)) == n_edges, \
            f"V2 FAIL: module {module_ids[i]} has duplicate groups {grp_cols}"

    # V3 & V4: column sums == half_degrees[p]; D_p = n_m * half_degrees[p].
    # The admissible D_p values are derived (positive multiple of n_m),
    # never a hardcoded set.
    col_sums = a_mp.sum(axis=0)
    for p, (s, hd) in enumerate(zip(col_sums, half_degrees)):
        assert s == hd, \
            f"V3/V4 FAIL: group {group_ids[p]} has half-degree={s}, expected {hd}"
        d_p = n_m * hd
        assert d_p > 0 and d_p % n_m == 0, (
            f"V3 FAIL: group {group_ids[p]} D_p={d_p} is not a positive "
            f"multiple of N_m={n_m}"
        )


def _validate_dataframes(
    df_plates: pd.DataFrame,
    df_mods: pd.DataFrame,
    a_mp: np.ndarray,
    module_ids: list[str],
    group_ids: list[str],
    n_m: int,
    half_degrees: list[int],
) -> None:
    """
    Cross-validate the two DataFrames against the incidence matrix.

    Checks plate area positivity, module volume positivity, and the closed-
    system equation:
        n_m * (per-slice plate count for group p) == D_p == sum_m a_mp * N_m

    Parameters
    ----------
    df_plates : pd.DataFrame
        Steel Plates sheet data.
    df_mods : pd.DataFrame
        Modules sheet data.
    a_mp : np.ndarray
        Binary incidence matrix.
    module_ids, group_ids : list of str
        Set labels.
    n_m : int
        Instances per module type (= number of slices).
    half_degrees : list of int
        Per-slice group degrees.
    """
    # V5a: all plate areas positive
    assert (df_plates["total area (mm2)"] > 0).all(), \
        "V5 FAIL: non-positive plate area found"

    # V5b: all module volumes positive
    assert (df_mods["module volume (mm3)"] > 0).all(), \
        "V5 FAIL: non-positive module volume found"

    # Closed-system check (the plates sheet lists one slice; the full
    # structure has n_m slices)
    for pi, grp in enumerate(group_ids):
        count_in_plates = (
            df_plates["identical plate type index (group by area)"] == grp
        ).sum()
        d_p_formula = int(a_mp[:, pi].sum()) * n_m
        d_p_plates  = n_m * count_in_plates
        assert d_p_formula == d_p_plates, (
            f"V4 FAIL: group {grp}: "
            f"formula D_p={d_p_formula}, plate-count D_p={d_p_plates}"
        )


# ---------------------------------------------------------------------------
# Parametric generator for the scaling study
# ---------------------------------------------------------------------------

def generate_scaled_dummy_dataset(
    out_path: str | Path,
    n_modules: int,
    n_groups: int,
    n_levels: int,
    n_m: int = 2,
    seed: int = 42,
    area_range_mm2: tuple[float, float] = (100_000.0, 900_000.0),
    volume_range_mm3: tuple[float, float] = (1.8e8, 6.5e8),
) -> Path:
    """
    Generate a synthetic dataset of arbitrary dimension for the
    exact-solver scaling study.

    Produces the exact same two-sheet schema as
    generate_dummy_dataset() / data/Structure-Data-v1.xlsx, so
    src.data_loader.load_structure_data() reads it unchanged. All set
    cardinalities are function arguments — nothing about the output
    shape is hardcoded.

    Feasibility requirements (checked, with informative errors):
      - n_groups >= len(EDGES): each module needs len(EDGES) distinct
        groups.
      - n_groups <= n_modules * len(EDGES): every group must be used at
        least once (D_p > 0).
      - 1 <= n_levels <= n_modules: every level must hold at least one
        module.

    Parameters
    ----------
    out_path : str or Path
        Destination .xlsx path.
    n_modules : int
        Number of module types |M|.
    n_groups : int
        Number of plate group types |P|.
    n_levels : int
        Number of installation levels |L|.
    n_m : int, optional
        Instances per module type = number of slices |K| (default 2,
        i.e. half-slices; any value >= 1 is supported).
    seed : int, optional
        RNG seed for reproducible incidence construction (default 42).
    area_range_mm2 : tuple of float, optional
        (min, max) plate area; groups are spread across this range.
    volume_range_mm3 : tuple of float, optional
        (min, max) module volume; modules are spread across this range,
        increasing with installation level.

    Returns
    -------
    Path
        Absolute path to the written file.
    """
    rng = np.random.default_rng(seed)
    out_path = Path(out_path).resolve()
    n_edges  = len(EDGES)

    # ---- Argument feasibility ----------------------------------------
    if n_modules < 1 or n_groups < 1 or n_levels < 1 or n_m < 1:
        raise ValueError("n_modules, n_groups, n_levels, n_m must be >= 1")
    if n_groups < n_edges:
        raise ValueError(
            f"n_groups={n_groups} < {n_edges}: each module needs "
            f"{n_edges} distinct plate groups"
        )
    if n_groups > n_modules * n_edges:
        raise ValueError(
            f"n_groups={n_groups} > n_modules*{n_edges}="
            f"{n_modules * n_edges}: some groups would be unused (D_p=0)"
        )
    if n_levels > n_modules:
        raise ValueError(
            f"n_levels={n_levels} > n_modules={n_modules}: "
            "every level needs at least one module"
        )

    # ---- Sets --------------------------------------------------------
    module_ids = [f"M{i}" for i in range(n_modules)]
    group_ids  = [f"P-{i}" for i in range(n_groups)]

    # Balanced contiguous level assignment (level of module i)
    install_level = {
        f"M{i}": (i * n_levels) // n_modules for i in range(n_modules)
    }

    # ---- Degree sequence: distribute n_modules*n_edges slots evenly --
    total_slots  = n_modules * n_edges
    base, rem    = divmod(total_slots, n_groups)
    half_degrees = [base + 1] * rem + [base] * (n_groups - rem)
    if max(half_degrees) > n_modules:
        raise ValueError(
            f"Degree sequence infeasible: max per-slice degree "
            f"{max(half_degrees)} exceeds n_modules={n_modules} "
            "(a group can appear at most once per module). "
            "Increase n_groups or n_modules."
        )

    a_mp = _build_incidence(n_modules, n_groups, half_degrees, rng, n_edges)
    _validate_incidence(a_mp, module_ids, group_ids, n_m, half_degrees,
                        n_edges)

    # ---- Areas and volumes spread across the given ranges ------------
    area_values = np.linspace(area_range_mm2[1], area_range_mm2[0], n_groups)
    base_areas_mm2 = {
        grp: float(area_values[gi]) for gi, grp in enumerate(group_ids)
    }
    vol_values = np.linspace(volume_range_mm3[0], volume_range_mm3[1],
                             n_modules)
    mod_volumes_mm3 = {
        mod: float(vol_values[mi]) for mi, mod in enumerate(module_ids)
    }

    # ---- Steel Plates sheet ------------------------------------------
    module_to_groups: dict[str, list[str]] = {}
    for mi, mod in enumerate(module_ids):
        grps = [group_ids[pi] for pi in range(n_groups) if a_mp[mi, pi] == 1]
        assert len(grps) == n_edges
        module_to_groups[mod] = grps

    plates_rows = []
    for mi, mod in enumerate(module_ids):
        for edge, grp in zip(EDGES, module_to_groups[mod]):
            plates_rows.append({
                "Plate index": f"{edge}-{mi}",
                "total area (mm2)": base_areas_mm2[grp],
                "identical plate type index (group by area)": grp,
            })
    df_plates = pd.DataFrame(plates_rows)

    # ---- Modules sheet -----------------------------------------------
    mods_rows = []
    for mi, mod in enumerate(module_ids):
        row = {
            "Type": mod,
            "Total number in structure": n_m,
            "installation order index": install_level[mod],
        }
        for edge in EDGES:
            row[f"edge {edge}"] = f"{edge}-{mi}"
        row.update({
            "module volume (mm3)": mod_volumes_mm3[mod],
            "glass panel type": f"G-{mi}",       # out of scope; schema only
            "glass panel area (mm2)": 1_000_000, # dummy value; unused
        })
        mods_rows.append(row)
    df_mods = pd.DataFrame(mods_rows)

    # ---- Validate and write ------------------------------------------
    _validate_dataframes(df_plates, df_mods, a_mp, module_ids, group_ids,
                         n_m, half_degrees)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        df_plates.to_excel(writer, sheet_name="Steel Plates", index=False)
        df_mods.to_excel(writer, sheet_name="Modules (for a half)", index=False)

    print(f"[dummy_data] Written (scaled): {out_path}")
    print(f"  |M|={n_modules}  |P|={n_groups}  |L|={n_levels}  "
          f"N_m={n_m}  plates/slice={len(df_plates)}")
    print("  All structural invariants: PASS")

    return out_path
