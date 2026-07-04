# Mathematical Formulation Rules

## Scope
This file governs all mathematical modeling and formulation outputs only.
It activates whenever the user requests model formulation, model revision,
constraint derivation, objective function design, or notation definition.
It does not govern simulation implementation or solver code — those are
handled by 04-simulation.md and 03-optimization.md respectively.

---

## Formulation Protocol

Follow this sequence strictly every time. Never skip or reorder steps.

**Step 1 — Clarify before formulating**
Ask targeted questions about any undefined element before writing a single
equation. Minimum required before starting:
- Confirm all objectives and their direction (min/max)
- Confirm variable types (continuous, integer, binary)
- Confirm which parameters are deterministic vs stochastic
- Confirm physical constraints that are non-negotiable
- Confirm what the simulation will track (see Simulation Consistency below)

**Step 2 — Define in strict order**
  1. Sets and Indices
  2. Parameters
  3. Decision Variables
  4. Objective Functions
  5. Constraints

Never define a parameter before its set is defined.
Never define a variable before its index set exists.
Never write a constraint using an undefined symbol.

**Step 3 — Unit check before delivering**
Before outputting anything, verify dimensional consistency of every
constraint and objective. Flag any unit mismatch explicitly.

**Step 4 — Quality check before delivering**
Run the Model Quality Checklist internally before output.

**Step 5 — Deliver**
Output the full LaTeX block. Then ask:
"Would you like me to explain the reasoning behind any modeling decisions?"

---

## Mathematical Notation Standards

### Fonts and Symbol Types

| Element            | Font / Style            | Example                          |
|--------------------|-------------------------|----------------------------------|
| Sets               | Calligraphic uppercase  | $\mathcal{I, J, K, M, T, V, W}$ |
| Indices            | Lowercase italic        | $i, j, k, m, t, v, w$           |
| Scalar parameters  | Lowercase italic        | $c_{ij}$, $d_m$, $\alpha$        |
| Matrix parameters  | Uppercase italic        | $C$, $D$, $T$                    |
| Decision variables | Lowercase italic        | $x_{ij}$, $y_m$, $z_{vt}$       |
| Binary variables   | Lowercase italic        | $b_{mt} \in \{0,1\}$             |
| Objective values   | Uppercase italic        | $F_1$, $F_2$, $F_3$              |
| Vectors            | Lowercase bold          | $\mathbf{x}$, $\mathbf{y}$       |

### Index Conventions for This Project

| Index | Meaning                        |
|-------|--------------------------------|
| $l$   | Production line                |
| $p$   | Steel plate / cut piece type   |
| $m$   | Structural module type         |
| $k$   | Module instance                |
| $t$   | Time period / time step        |
| $v$   | Truck / vehicle                |
| $s$   | Stage (factory/warehouse/site) |

These are fixed across all formulation sessions. Never reassign an index
to a different entity without explicit user confirmation.

### Table Format for Definitions

Every set, parameter, and variable must appear in a table with exactly
these three columns: **Notation | Definition | Unit**.

Use "[-]" for dimensionless quantities.
Use "[-] binary" for binary parameters or variables.
Never leave the unit column empty.

---

## Simulation Consistency — Critical

The formulation must be directly implementable in the simulation model.
Apply these rules at every formulation step:

- Every decision variable must correspond to a quantity that the
  simulation can observe, record, or control
- Every parameter must be definable as a concrete simulation input
- Every constraint must be enforceable within a discrete-event 
  simulation environment — if a constraint cannot be enforced in DES,
  flag it explicitly:
  ⚠️ SIMULATION GAP: This constraint may require approximation in DES.
- When introducing a new variable or constraint, explicitly state:
  "In simulation: [how this element maps to a SimPy resource / process
  / event / state variable]"
- If a modeling choice creates a mismatch between the mathematical
  model and what DES can represent, stop and raise it before proceeding

---

## Model Quality Checklist

Run this internally before every output. Report any failed item explicitly.

- [ ] Every symbol used in an equation is defined in a table above it
- [ ] Every index range is explicitly stated
- [ ] No constraint references an undefined parameter or variable
- [ ] Units are dimensionally consistent in every constraint
- [ ] Objective function units are stated explicitly
- [ ] Variable domains are fully specified (continuous, integer, binary,
      bounds)
- [ ] No redundant constraints
- [ ] No constraint that is always satisfied trivially
- [ ] Model is bounded (objectives cannot go to infinity unconstrained)
- [ ] Simulation consistency verified for all elements

---

## Innovation and Novelty Tagging

Tag every major modeling choice with one of these labels in a LaTeX
comment and in any verbal output:

% [STANDARD]        — established formulation in the literature

% [NOVEL CANDIDATE] — non-standard adaptation worth positioning as

%                     a research contribution

% [ASSUMPTION]      — simplification made for tractability;

%                     must be justified in thesis

% [OPEN QUESTION]   — modeling choice that requires further

%                     research to resolve

For every [NOVEL CANDIDATE], briefly state:
- What makes it non-standard
- Which existing work it extends or departs from
- Suggested keywords for a Scopus search to verify novelty
