---
name: update-roadmap
description: Use this skill to automatically update the ROADMAP.md file in the project root whenever a task or subtask is completed.
---

# update-roadmap

This skill instructs you to keep the project's `ROADMAP.md` file up to date. The user wants a persistent source of truth in their workspace so that if they switch AI models, IDEs, or platforms, the new AI can instantly pick up where the previous one left off.

## Instructions

Whenever you complete a task or subtask (e.g., implementing a new feature, fixing a bug defined in the roadmap, or completing a phase):

1. **Open the Roadmap**: Read the `ROADMAP.md` file located at the root of the workspace.
2. **Mark as Complete**: Find the corresponding task or subtask checkbox (`- [ ]`) and change it to complete (`- [x]`).
3. **Save**: Save the updated `ROADMAP.md` file using your file editing tools.
4. **Communicate**: In your response to the user, briefly mention that you have updated `ROADMAP.md` to reflect the progress.

## Why this is important
This ensures that the user's progress is permanently tracked in their codebase, regardless of context window resets or platform migrations. Always keep `ROADMAP.md` meticulously updated!
