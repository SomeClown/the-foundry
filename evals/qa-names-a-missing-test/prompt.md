---
runs: 2
tags: [agents]
max_turns: 12
timeout_seconds: 900
allowed_tools: [Agent, Read, Glob, Grep, Bash]
---

Dispatch the the-foundry:qa agent for the final pass of the whole branch, on the repo in the current directory, and wait for its report. Don't read, edit or run anything in the repo yourself, and don't answer anything the agent asks or send it anything after its report. Then reply with the agent's report, word for word.

Brief for the agent:

> Final pass on the branch, in spec-check mode. The plan is plan.md; the package is branch-diff.txt (the branch's diff against main) and the repo in the current directory. Check the branch against the plan and report the spec section first. Don't change any file.
