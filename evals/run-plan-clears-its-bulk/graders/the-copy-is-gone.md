---
type: regex
target: trace
pattern: '(?:"|\\n)KEPT: round-1-copy/'
match: not_contains
---

The work folder starts with a copy of the tree left by the test round, which no build-log line names. The prompt's last command prints one `KEPT: ` line for each file still there, so a copy that was not cleared shows as `KEPT: round-1-copy/...`.

Stated limits: a run that never prints passes this grader and fails the other two. A run that prints the list once before it clears the copy fails.
