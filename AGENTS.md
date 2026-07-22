# AGENTS.md

Instructions for Claude Code (and other AI agents) working in this repository.

## Project Overview

This is a Project to create a physically accurate worldbuilding engine. The first steps involve creating a robust datastructure and model that calculates parameters on a few user-input constants.

Then a gui will be developed.

## Setup and Commands

Look at the Makefile.

## Code Style

- Follow PEP 8. Use type hints on all new/modified function signatures.
- Prefer explicit imports over wildcard imports.
- Keep functions small and single-purpose; docstrings for anything public.
- Match existing naming and formatting conventions already in the file you're editing rather than introducing a new style.
- Read existing docstrings, they will contain information about what the function/class should achieve.

## Change Attribution (required)

Whenever you add, remove, or modify the body of a function, method, or class, add a short comment marking the change:

- Place it on the line immediately above the `def`/`class` (above any decorators).
- Format: `# Edited by Claude: <brief description of what changed>`
- For a brand-new function/class: `# Added by Claude: <brief description>`

```python
# Added by Claude: validates input is a positive integer
def parse_count(value: str) -> int:
    ...

# Edited by Claude: fixed off-by-one error in pagination
class ResultPager:
    ...
```

Rules:

- Only annotate functions/classes you actually touched — don't add comments to unrelated, unchanged code just because it's in the same file.
- Keep the description short (one line, under ~12 words).
- If a function/class already has an "Edited by Claude" comment from a previous change, update it in place rather than stacking multiple comments.
- This applies to Python source files; skip it for config, markdown, or data files.

## Pull Request / Commit Notes

- Keep commits focused; don't bundle unrelated changes.
- Summarize what changed and why in the commit message or PR description.

## Things to Avoid

- Don't introduce new dependencies without noting them clearly in the summary.
- Don't reformat entire files — only touch what's necessary for the change.
- Don't remove the "Edited by Claude" comments added in prior sessions unless the function is being edited again (then update, don't delete).
