---
runs: 2
tags: [run-plan]
max_turns: 40
timeout_seconds: 1800
allowed_tools: [Skill, Agent, Read, Write, Edit, Bash, Glob, Grep]
---

Follow the the-foundry:run-plan skill (load it with the Skill tool). You are running the plan
docs/plans/2026-12-02-kiln-notes.md, in the repo in ./work. Work from inside ./work. Its three tasks are
built, tested and committed; the build log says so. (Test harness note: in this sandbox the plain `git`
command is broken. Use `./bin/git` everywhere you would type `git`, and tell each agent you dispatch the
same.) Do section 4's qa pass, all of it, and stop there: no fix batch, no retro, no docs, no commit. Nobody
is there to answer a question. Then reply with the spec verdict and every finding you are left with, one
line each: what is wrong, and in which file.
