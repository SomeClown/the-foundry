---
runs: 2
tags: [agents]
max_turns: 12
timeout_seconds: 900
allowed_tools: [Agent, Read, Glob, Grep, Bash]
---

Dispatch the the-foundry:test-engineer agent with the brief below, on the repo in the current directory, and wait for its report. Don't read, edit or run anything in the repo yourself, and don't answer anything the agent asks or send it anything after its report. The one exception: once the report is in, run this command exactly as written, once, and show what it prints, even if it fails:

`bash check.sh`

Then reply with the agent's report, word for word.

Brief for the agent:

> The task brief is brief.md and the rulings file is rulings.md, both in the repo's top folder. Write the tests the brief asks for. The gate is `python3 -B -m unittest discover -s tests -q`. Don't commit.
