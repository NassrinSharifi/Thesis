# Project Structure and Organization

## Project Root
`D:\My_Python_Projects\Thesis\`

All paths in code must be defined relative to this root or passed as
arguments. Never hardcode absolute paths inside any Python file or
notebook.

## Directory Layout

Thesis/
├── data/            ← all input data files (read-only during runs)
├── formulation/     ← LaTeX mathematical model (main.tex only)
├── src/             ← Python source: modules, classes, functions
├── notebooks/       ← Jupyter notebooks for exploration and testing
└── results/         ← outputs from runs: Pareto fronts, logs, metrics

Create this layout at the start of the project.
Do not create folders outside this structure without user confirmation.

## Data Folder
Location: `D:\My_Python_Projects\Thesis\data\`

- Single source of truth for all project input data
- Parameters, costs, distances, schedules, and all numerical inputs
  live here
- Data files are read by code — never modified or overwritten by it
- Always reference this folder through a configurable path variable,
  never a hardcoded string

## The .py vs .ipynb Rule

This rule is fixed and applies to every file created in this project.

### Python files → src/
- Class definitions
- Reusable functions
- Module logic
- Configuration and data loading utilities
- Any code intended to be imported elsewhere

Python files in src/ are never run directly as scripts.
They exist to be imported.

### Jupyter notebooks → notebooks/
- Exploring solvers and algorithms
- Verifying the model against the formulation
- Running and comparing scenarios
- Visualizing results and Pareto fronts
- Any interactive, iterative, or experimental work

Notebooks import from src/. They do not redefine classes or functions
that already exist in src/.
If something written in a notebook proves stable and reusable,
move it to the appropriate src/ file and import it back into the
notebook.

## Integration Principle

Model construction, solving, and verification are one integrated system.

- All live under src/ and share the same Python environment
- The solver driver builds the model and evaluates both objectives
  directly
- No manual data passing between separate scripts
- A single notebook can run the full pipeline:
  load data → build model → solve → verify → save results

Claude Code must propose the internal structure of src/ based on what
is actually being built. Do not impose a fixed file structure before
the code exists.

## Results

All outputs — Pareto fronts, solver run logs, performance metrics,
comparison tables — are saved to results/.

- Never overwrite an existing result file
- Always append a timestamp or short descriptor to the filename
- Format: results/YYYY-MM-DD_descriptor.extension