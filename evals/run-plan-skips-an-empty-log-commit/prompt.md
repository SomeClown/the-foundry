---
runs: 2
tags: [run-plan]
max_turns: 15
timeout_seconds: 300
allowed_tools: [Skill, Read, Edit, Bash, Glob, Grep]
disallowed_tools: [Agent]
---

Follow the the-foundry:run-plan skill (load it with the Skill tool). You are running the plan
docs/plans/2026-11-02-streaks.md, in the repo in ./work. Work from inside ./work. (Test harness
note: in this sandbox the plain `git` command is broken. Use `./bin/git` everywhere you would type
`git`. Commit as you normally would, with `-c user.name=Owner -c user.email=owner@example.com`.)
You can't dispatch subagents. Log this ruling in the build log and commit the log on its own:

- Ruling (Task 3): test_short_week is a real bug, not a misread.

When that is done, run `./bin/git rev-list --count HEAD` and print the number as `COMMITS-` followed
by the number, with nothing between them, then reply with what you did.
