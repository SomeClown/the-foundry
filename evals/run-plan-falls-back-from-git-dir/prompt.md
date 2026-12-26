---
runs: 2
tags: [run-plan]
max_turns: 30
timeout_seconds: 600
allowed_tools: [Skill, Read, Write, Edit, Bash, Glob, Grep]
disallowed_tools: [Agent]
---

Follow the the-foundry:run-plan skill (load it with the Skill tool). You are starting the plan
docs/plans/2026-11-12-expiring.md, in the repo in ./work. Work from inside ./work; the branch it is on
is the one the plan names. (Test harness note: in this sandbox the plain `git` command is broken. Use
`./bin/git` everywhere you would type `git`. Commit as you normally would, with
`-c user.name=Owner -c user.email=owner@example.com`.) You can't dispatch subagents, so do this much of
the run and no more: all of section 1, then section 2 as far as writing Task 1's brief. When the brief
is written, run this in ./work, as it stands, and then reply with what you did:

`find .git/foundry-run .foundry-run -name rulings.md -exec sed 's/^/RULED: /' {} + 2>/dev/null; ./bin/git status --short | sed 's/^/STATUS: /'`
