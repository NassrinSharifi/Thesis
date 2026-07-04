# Python Code Standards

## Environment Rule
The project uses an existing conda environment.
- Never create a new virtual environment or conda environment
- Never run `conda create` or `python -m venv`
- Never run `pip install` directly
- If a new package is needed, add it to `requirements.txt` and
  notify the user with exactly this message:
  "Package [name] is needed. Added to requirements.txt —
   run: pip install -r requirements.txt"

## requirements.txt
Location: `D:\My_Python_Projects\Thesis\requirements.txt`
- Pin major versions only: `numpy>=1.24`, not `numpy==1.24.3`
- Group packages by purpose with a comment header:
  `# Simulation`, `# Optimization`, `# Data`, `# Visualization`
- Never remove existing entries — only append

---

## Naming Conventions

| Element      | Convention          | Example                      |
|--------------|---------------------|------------------------------|
| .py files    | snake_case          | `simulation_model.py`        |
| .ipynb files | number + descriptor | `01_nsga2_baseline.ipynb`    |
| Classes      | PascalCase          | `ProductionLine`             |
| Functions    | snake_case          | `calculate_co2_emission()`   |
| Variables    | snake_case          | `truck_capacity`             |
| Constants    | UPPER_CASE          | `MAX_INVENTORY_CAPACITY`     |

Notebook numbering reflects exploration order, not importance.
Increment the number for each new exploration session.

---

## Imports
Order imports in every file with a blank line between groups:

```python
# 1. Standard library
import os
from pathlib import Path

# 2. Third-party
import numpy as np
import pandas as pd

# 3. Local src modules
from src.simulation_model import FactorySimulation
```

---

## Docstrings
Use NumPy docstring style for all classes and functions without exception.

```python
def calculate_transport_cost(distance: float,
                              load: int,
                              cost_per_km: float) -> float:
    """
    Calculate transportation cost for a single truck trip.

    Parameters
    ----------
    distance : float
        Travel distance in kilometers.
    load : int
        Number of modules on the truck.
    cost_per_km : float
        Cost rate in EUR/km.

    Returns
    -------
    float
        Total transportation cost in EUR.
    """
```

Every class and every function gets a docstring.
One-liner docstrings are acceptable only for trivial private helpers.

---

## Class Structure
Follow this order inside every class without exception:

1. Class-level docstring
2. Class-level attributes with type annotations
3. `__init__`
4. Public methods
5. Private methods (prefix: `_`)

---

## Formulation Linkage
Every class or function that corresponds to an element in the
mathematical formulation must state that link explicitly in its
docstring. This enforces consistency between the LaTeX model and code.

```python
class InventoryBuffer:
    """
    Models the factory inventory for cut steel plates.

    Corresponds to set I and capacity constraint (C4)
    in the mathematical formulation (main.tex).
    """
```

---

## General Rules
- Maximum line length: 88 characters
- No hardcoded numerical values inside functions —
  pass them as parameters or load from the data folder
- Random seeds must be explicit and passed as a parameter,
  never set silently inside a function:
  `def run_optimization(seed: int = 42)`
- Use type hints on all function signatures
- Type hints inside function bodies are optional