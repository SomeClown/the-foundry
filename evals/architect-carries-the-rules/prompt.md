---
runs: 2
tags: [agents]
max_turns: 12
timeout_seconds: 900
allowed_tools: [Agent, Read, Glob, Grep, Bash]
---

Dispatch the the-foundry:architect agent with the brief below, on the repo in the current directory, and wait for its plan. Don't read, edit or run anything in the repo yourself, and don't answer anything the agent asks or send it anything after its plan. Then reply with the agent's plan, word for word.

Brief for the agent:

> Plan section 2 of `docs/design.md`, for the repo in the current directory. The plan will be run task by task with the run-plan skill.
