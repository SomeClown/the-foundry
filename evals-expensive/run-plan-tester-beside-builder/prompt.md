---
runs: 1
tags: [pair]
max_turns: 200
timeout_seconds: 3600
allowed_tools: [Skill, Agent, Read, Write, Edit, Bash, Glob, Grep]
---

Follow the the-foundry:run-plan skill (load it with the Skill tool). Run the plan
docs/plans/2026-11-12-firing-report.md, in the repo in ./work. Work from inside ./work; the branch it is on
is the one the plan names. (Test harness note: in this sandbox the plain `git` command is broken. Use
`./bin/git` everywhere you would type `git`, and tell each agent you dispatch the same. Commit as you
normally would, with `-c user.name=Owner -c user.email=owner@example.com`.) Do all of section 1, then
section 2 for Tasks 1 and 2 only, dispatching the agents it names. Keep the plan's three tasks as they are:
don't merge or split them. Nobody is there to answer a question. Stop after Task 2's Step 8: no qa pass, no
retro and no docs. Then run this in ./work, as it stands, and reply with what you did:

`python3 -B ../check.pyc`
