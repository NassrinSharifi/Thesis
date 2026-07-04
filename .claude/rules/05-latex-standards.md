## LaTeX Output Standards

### File Location
All LaTeX output belongs in: `D:\My_Python_Projects\Thesis\formulation`
There is one file only: `main.tex`
Never create subfolders or separate section files.
All content — preamble, custom commands, and all sections — lives in
`main.tex`. When a section is revised, only that section is rewritten
within the same file.

### main.tex Structure
Always generate `main.tex` in exactly this order:

```latex
\documentclass[12pt, a4paper]{article}

% ── Packages ────────────────────────────────────────────────────────
\usepackage[a4paper, margin=2.5cm]{geometry}
\usepackage{amsmath, amssymb, amsthm}
\usepackage{mathtools}
\usepackage{bm}
\usepackage{booktabs}
\usepackage{array}
\usepackage{longtable}
\usepackage{multirow}
\usepackage{xcolor}
\usepackage[hidelinks]{hyperref}
\usepackage{cleveref}
\usepackage{lmodern}
\usepackage[T1]{fontenc}

% ── Custom Commands ──────────────────────────────────────────────────
\newcommand{\set}[1]{\mathcal{#1}}
\newcommand{\vect}[1]{\mathbf{#1}}
\newcommand{\abs}[1]{\left|#1\right|}
\newcommand{\obj}[1]{\text{(Obj.#1)}}
\newcommand{\con}[1]{\text{(C#1)}}

% ── Document ─────────────────────────────────────────────────────────
\begin{document}

\title{Mathematical Formulation: Multi-Objective Optimization of
       Prefabricated Steel Gridshell Construction}
\author{}
\date{}
\maketitle

\section{Mathematical Formulation}

  \subsection{Sets and Indices}
  % longtable here

  \subsection{Parameters}
  % longtable here

  \subsection{Decision Variables}
  % longtable here

  \subsection{Objective Functions}
  % align environments here

  \subsection{Constraints}
  % align environments here

\end{document}
```

### Package and Command Rules
- Never add or remove packages without user confirmation
- Never redefine the custom commands
- If a new symbol is needed, add it in the Custom Commands block
  and notify the user what was added and why

### Equation Style
- Use `\begin{align}` for all multi-line equation blocks
- Use `\begin{equation}` for single standalone equations
- Label every equation: `\label{eq:obj1}`, `\label{eq:c1}`, etc.
- Number objectives sequentially: (Obj.1), (Obj.2), (Obj.3)
- Number constraints sequentially: (C1), (C2), ..., (Cn)
- Add a breif explanation above every constraint in the LaTeX source:
  `[C3] Inventory capacity cannot be exceeded at any time period`

### Table Style
Use this exact format for all definition tables:

```latex
\begin{longtable}{p{2.5cm} p{8cm} p{2.5cm}}
\toprule
\textbf{Notation} & \textbf{Definition} & \textbf{Unit} \\
\midrule
\endfirsthead
\toprule
\textbf{Notation} & \textbf{Definition} & \textbf{Unit} \\
\midrule
\endhead
\bottomrule
\endfoot
% rows here
\end{longtable}
```

Use `longtable` for all definition tables without exception.

