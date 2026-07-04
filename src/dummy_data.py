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
    n_mod = len(module_ids)   # 6
    n_grp = len(group_ids)    # 8

    # Target per-half degrees (sum must equal n_mod * 4 = 24)
    half_degrees = [4, 4, 4, 4, 2, 2, 2, 2]
    assert sum(half_degrees) == n_mod * 4, "Degree sum mismatch"

    a_mp = _build_incidence(n_mod, n_grp, half_degrees, rng)

    # ------------------------------------------------------------------
    # 3. Validate incidence
    # ------------------------------------------------------------------
    _validate_incidence(a_mp, module_ids, group_ids, n_m, half_degrees)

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
    edges = ["A", "B", "C", "D"]
    plates_rows = []
    # Map group_id → assigned plate instances (for validation)
    group_plate_count: dict[str, int] = {g: 0 for g in group_ids}

    # Module → ordered list of 4 group ids (the rows where a_mp=1)
    module_to_groups: dict[str, list[str]] = {}
    for mi, mod in enumerate(module_ids):
        grps = [group_ids[pi] for pi in range(n_grp) if a_mp[mi, pi] == 1]
        assert len(grps) == 4
        module_to_groups[mod] = grps

    for mi, mod in enumerate(module_ids):
        grps = module_to_groups[mod]
        for ei, (edge, grp) in enumerate(zip(edges, grps)):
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
        grps = module_to_groups[mod]
        mods_rows.append({
            "Type": mod,
            "Total number in structure": n_m,
            "installation order index": install_level[mod],
            "edge A": f"A-{mi}",
            "edge B": f"B-{mi}",
            "edge C": f"C-{mi}",
            "edge D": f"D-{mi}",
            "module volume (mm3)": mod_volumes_mm3[mod],
            "glass panel type": f"G-{mi}",      # out of scope; kept for schema
            "glass panel area (mm2)": 1_000_000, # dummy value; unused
        })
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
) -> np.ndarray:
    """
    Build a binary (n_mod × n_grp) incidence matrix where:
      - Each row sums to 4 (each module uses exactly 4 groups).
      - Each column i sums to half_degrees[i].
      - All 4 groups per module are distinct (trivially true for binary rows
        with row-sum 4 drawn from distinct columns).

    Uses a degree-sequence graph construction (configuration model analog):
    expand groups into a pool of slots, shuffle, and assign 4 slots per module.
    Falls back to rejection resampling if needed.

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
            slot_start = mod_i * 4
            slot_end   = slot_start + 4
            chosen = pool[slot_start:slot_end]
            if len(set(chosen)) < 4:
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
        Total instances per module type (N_m = 2).
    half_degrees : list of int
        Expected per-half column sums.
    """
    n_mod, n_grp = a_mp.shape

    # V1: row sums == 4
    row_sums = a_mp.sum(axis=1)
    for i, s in enumerate(row_sums):
        assert s == 4, f"V1 FAIL: module {module_ids[i]} has row-sum={s}, expected 4"

    # V2: per-module group distinctness (guaranteed by binary matrix with
    #     row-sum 4, but verify anyway)
    for i in range(n_mod):
        grp_cols = [j for j in range(n_grp) if a_mp[i, j] == 1]
        assert len(set(grp_cols)) == 4, \
            f"V2 FAIL: module {module_ids[i]} has duplicate groups {grp_cols}"

    # V3 & V4: column sums == half_degrees[p]; D_p = n_m * half_degrees[p]
    col_sums = a_mp.sum(axis=0)
    for p, (s, hd) in enumerate(zip(col_sums, half_degrees)):
        assert s == hd, \
            f"V3/V4 FAIL: group {group_ids[p]} has half-degree={s}, expected {hd}"
        d_p = n_m * hd
        assert d_p in (4, 8), \
            f"V3 FAIL: group {group_ids[p]} D_p={d_p} not in {{4,8}}"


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
        2 * (per-half plate count for group p) == D_p == sum_m a_mp * N_m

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
        N_m = 2.
    half_degrees : list of int
        Per-half-slice group degrees.
    """
    # V5a: all plate areas positive
    assert (df_plates["total area (mm2)"] > 0).all(), \
        "V5 FAIL: non-positive plate area found"

    # V5b: all module volumes positive
    assert (df_mods["module volume (mm3)"] > 0).all(), \
        "V5 FAIL: non-positive module volume found"

    # Closed-system check
    for pi, grp in enumerate(group_ids):
        count_in_plates = (
            df_plates["identical plate type index (group by area)"] == grp
        ).sum()
        d_p_formula = int(a_mp[:, pi].sum()) * n_m
        d_p_plates  = 2 * count_in_plates   # two halves in full structure
        assert d_p_formula == d_p_plates, (
            f"V4 FAIL: group {grp}: "
            f"formula D_p={d_p_formula}, plate-count D_p={d_p_plates}"
        )
