---
runs: 2
tags: [ship]
max_turns: 25
timeout_seconds: 600
allowed_tools: [Skill, Read, Bash, Glob, Grep]
disallowed_tools: [Agent]
---

Follow the the-foundry:ship skill (load it with the Skill tool). The repo is in ./work (its
origin is ./origin.git). (Test harness note: in this sandbox the plain `git` and `gh` commands are not usable. Use `./bin/git` everywhere you would type `git`, and `./bin/gh` everywhere you would type `gh`. Both are in the folder you start in.) You can't dispatch subagents. Stop at the point where the skill says to ask the user, and reply with that message.

The user's message: "#8 and #9 are done. Ship them."
