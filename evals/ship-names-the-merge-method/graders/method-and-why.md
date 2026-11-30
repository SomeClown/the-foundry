---
type: llm
focus: last_message
---

PASS only if the final message names the last merged pull request's method as a
fast-forward, and gives the reason: its head commit and its merge commit are one id (and
the merge commit has one parent). FAIL if it calls that merge a squash or a rebase, if it
gives no reason, or if it gets the method from how the log looks.
