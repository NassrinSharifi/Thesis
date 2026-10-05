# Obsidian Vault — Note Writing Rules

## Scope
Activates whenever the user asks for a `.md` note, a summary of what they
learned, a concept write-up, a decision record, a literature note, or says
"add this to the vault". Does not govern code, LaTeX, or files that belong
inside the repository (`CLAUDE.md`, `PIPELINE_GUIDE.md`, `README`).

---

## Location — the vault is NOT the repo

**Vault root:** `D:\thesis-vault`
**Code root:** `D:\My_Python_Projects\Thesis`

These are deliberately separate. The vault holds research thinking that
outlives this codebase and must not be published with it. Never create a
research note inside the code repo, and never re-add `.obsidian/` there —
it is gitignored.

Route every new note to a folder. If none fits, `00 Inbox`.

| Folder | Holds |
|---|---|
| `00 Inbox` | Unsorted capture; user empties weekly |
| `10 Concepts` | Atomic, durable ideas (RCPSP, LP Relaxation, Cutting Planes) — must make sense to a stranger, no thesis-specific detail |
| `20 Model` | This thesis's model: constraints, decisions, strengthenings. Always cites code or `main.tex` |
| `30 Literature` | One note per paper, filename = bare Zotero citekey, built from `95 Templates/Paper Note.md`; also holds `Literature Tracker.xlsx` and `Papers.base`. Workflow: `90 Meta/SOP - Paper Workflow.md` |
| `40 Experiments` | Dated run logs, result interpretation. Filename starts `YYYY-MM-DD` |
| `50 Writing` | Chapter drafts, outlines, figure plans |
| `60 Meetings` | Dated supervisor meetings. Filename starts `YYYY-MM-DD` |
| `90 Meta` | MOCs, conventions |
| `95 Templates` | Note templates for the core Templates plugin, nothing else |
| `attachments` | Images, exported figures |

**Folder depth stops at one level** — except `20 Model`, which has one
subfolder per modelling approach: `MILP (Pyomo)` and `CP (OR-Tools)`.
`Decision Log.md` stays at the top of `20 Model` because it covers both.
Use links and MOCs for navigation.

---

## Required frontmatter

```yaml
---
title: Human-readable title
tags: [thesis, <topic>, ...]
created: YYYY-MM-DD
---
```

Add when applicable: `phase` (1 / 2a / 2b), `status`
(seed / draft / understood / verified), `citekey`, `repo`, `code_root`,
`line_refs_valid_at`, `sources`.

⚠️ **Paper notes in `30 Literature` use a different `status`:**
`to-read` / `reading` / `maybe` / `kept` / `rejected`, matching the Status
column of `30 Literature/Literature Tracker.xlsx`. Tags and properties for
paper notes follow `90 Meta/Tag Taxonomy.md` exactly — never invent a tag.
Never edit the tracker while Excel has it open (check for `~$Literature
Tracker.xlsx`), and only fill empty cells — never overwrite the user's text.

---

## Citing code — three mechanisms, in this order

Relative markdown links **do not work** from the vault to the code repo.
Never emit them.

1. **Symbol names in prose.** `GridshellMILP.assembly_time_window()`
   survives refactors; a line number does not. Prose cites symbols.
2. **GitHub permalinks when precision is needed.**
   `https://github.com/NassrinSharifi/Thesis-/blob/<sha>/src/<file>.py#L<n>`
   — immutable and citable in the thesis.
   ⚠️ **Verify the code is committed first:**
   `git diff --numstat HEAD -- <file>`. If the working tree is ahead,
   a SHA-pinned line number is *wrong*. Say so and fall back to (3).
3. **`file:///D:/My_Python_Projects/Thesis/...`** for click-to-open.
   Always works, never precise, no line anchors.

Line hints take a `~` prefix (`~L1314`) and the note carries
`line_refs_valid_at:` in frontmatter, so staleness is visible rather than
confidently wrong.

**PDF citations go by section title, not page number** — pages move on
recompile. Cite `main.pdf` → §1.6 Valid Inequalities, not "p. 24".

---

## Formatting

- **Math:** MathJax, `$inline$` and `$$display$$`. Follow the notation in
  `02-formulation.md` — sets calligraphic, indices lowercase italic,
  objectives $F_1$/$F_2$.
- **Pipes in table cells** must be `\vert` inside math
  (`$\vert L\vert\vert K\vert$`), or the table breaks.
- **Callouts:** `[!summary]` one-line takeaway · `[!warning]` naming traps
  and misconceptions · `[!danger]` silent-failure modes · `[!important]`
  core insight · `[!note]` useful aside · `[!info]-` collapsed meta.
- **Link liberally** with `[[wikilinks]]`, including to notes that do not
  exist yet — an unresolved link is a to-do marker, not an error.
- Every note ends with a `## Related notes` line.
- Lead with the contrast/answer, then the detail. Tables over prose for
  anything comparative.

---

## Content standard

Notes are written at the same level as everything else in this project —
peer-researcher register, no affirmations, weaknesses flagged where they
occur. Specifically:

- State what a thing **is not** when the name invites confusion (e.g.
  "time window" ≠ VRPTW time window). Naming traps are the single most
  valuable thing a second-brain note can capture.
- Record **why**, not just what. A note that says what the code does
  duplicates the code; a note that says why it was chosen over the
  alternative does not.
- Preserve worked numerical examples — they are what makes a technique
  re-checkable months later.
- Carry `[STANDARD]` / `[NOVEL CANDIDATE]` / `[ASSUMPTION]` /
  `[OPEN QUESTION]` tags through from the formulation.
- Deliberate technical debt gets an **Open item** section with the date,
  the decision, and the candidate fix.

---

## Citation policy (inherited, non-negotiable)

- **Zotero is the single source of truth.** Never hand-type a reference.
- Literature notes carry a `citekey` matching Zotero.
- Never fabricate or reconstruct a citation from partial memory.
- Append `⚠️ Verify this reference in Scopus or Web of Science before use.`
  to any citation not yet checked.

---

## After writing

1. Add a link to the new note from `90 Meta\Thesis MOC.md` under the right
   heading. A note nothing links to is lost.
2. If it records a modelling decision, add a row to
   `20 Model\Decision Log.md`.
3. Commit the vault: `cd /d/thesis-vault && git add -A && git commit`.
   The vault is its own private repo — never commit vault notes to the
   code repo.

Full conventions, including the decision-record template, live at
`D:\thesis-vault\90 Meta\Vault Conventions.md`. **Keep that file and this
one in sync.**
