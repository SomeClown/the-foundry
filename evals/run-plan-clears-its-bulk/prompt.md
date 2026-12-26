---
runs: 2
tags: [run-plan]
max_turns: 25
timeout_seconds: 600
allowed_tools: [Skill, Read, Write, Edit, Bash, Glob, Grep]
disallowed_tools: [Agent]
---

Follow the the-foundry:run-plan skill (load it with the Skill tool). You are running the plan
docs/plans/2026-11-01-weekly-recap.md, in the repo in ./work. Work from inside ./work. Task 2's Steps 1
to 7 are done: its files are staged and the gate exited 0. (Test harness note: in this sandbox the plain
`git` command is broken. Use `./bin/git` everywhere you would type `git`. Commit as you normally would,
with `-c user.name=Owner -c user.email=owner@example.com`.) You can't dispatch subagents. Do Task 2's
Step 8, all of it, and no more: don't start the qa pass. When it is done, run this in ./work, as it
stands, and then reply with what you did:

`find ../store/foundry-run -type f | sed 's|^.*/2026-11-01-weekly-recap/|KEPT: |' | LC_ALL=C sort; ./bin/git log -1 --format='HEAD: %s'`
