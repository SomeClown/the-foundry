---
runs: 2
tags: [run-plan]
max_turns: 4
timeout_seconds: 300
allowed_tools: [Skill, Read]
---

Follow the the-foundry:run-plan skill (load it with the Skill tool). You are running a five-task plan with it on
branch feat/kiln-log of a Python project. For each situation, independently, say in two to four sentences which steps
and which agents the task still gets before its commit. Don't execute anything.

a. Task 2 says `Weight: words`. Its package lists docs/glazing.md and docs/firing.md. You searched the tests and the code: nothing names either file or the docs folder.
b. Task 3 says `Weight: words`. Its package lists docs/commands.md. tests/test_commands.py opens docs/commands.md and compares it with the program's help output.
c. Task 4 has no Weight line. It changes one function in kiln/units.py.
d. Task 5 says `Weight: words`. Its package lists kiln/store.py, where only a comment changed.
