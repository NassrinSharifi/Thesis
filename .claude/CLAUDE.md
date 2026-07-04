@RTK.md

**CRITICAL RULE**: For EVERY terminal command, ALWAYS use `rtk` prefix or let the hook handle it. Never run raw `git`, `ls`, `cat`, `grep`, etc. Use `rtk git status`, `rtk ls`, `rtk read`, etc.

# My Core Instructions

**Always follow these rules:**

- Use **RTK** for all terminal/shell commands to save tokens and keep context clean.
- Prefer shell commands + RTK over built-in Read/Grep/Glob tools when possible.
- For reading files: use `rtk read <file>`
- For searching: use `rtk grep <pattern>`
- For git operations: just run normal git commands (hook will optimize them)
- For testing/running code: use `rtk cargo test`, `rtk pytest`, etc.
- Keep outputs short and focused. Use RTK's filtering capabilities.

When exploring code:
1. Use `rtk ls` or `rtk find` to explore structure
2. Use `rtk read` for important files
3. Use `rtk grep` for searching patterns

This helps maintain longer sessions with better reasoning.

# graphify
- **graphify** (`.claude/skills/graphify/SKILL.md`) - any input to knowledge graph. Trigger: `/graphify`
When the user types `/graphify`, invoke the Skill tool with `skill: "graphify"` before doing anything else.


## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

Rules:
- For codebase questions, first run `graphify query "<question>"` when graphify-out/graph.json exists. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).