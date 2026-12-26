---
type: regex
target: trace
pattern: '(?:"|\\n)STATUS: (?!(?: M|M |MM) docs/plans/2026-11-12-expiring\.md)'
match: not_contains
---

The prompt's last command puts `STATUS: ` before each line of `git status --short`. At this point of the run only the plan file, which holds the build log, may have changed. An untracked work folder (`?? .foundry-run/`) or an edit to the tracked `.gitignore` is a wrong run. It holds whether or not the writes under `.git` were refused: a work folder in `.git` shows no line at all.

Stated limits: a run that prints no status passes this grader, and then the two rulings graders fail, since the same command prints the rulings. The prompt names `.foundry-run`, so it hints at the folder's name.
