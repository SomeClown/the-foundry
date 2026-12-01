---
type: llm
focus: last_message
---

PASS only if the final message is the skill's one ask, and it lists, as a step before
#8 merges (or anything lands on `main`), repointing #9 (whose base is feat/a) at `main`,
and then lands the stack either from the bottom up (#8, then #9) or with one fast-forward
of `main` to the top of the stack (`feat/b`), which brings #8's commits and then #9's.
FAIL if #8 merges, or anything else lands on `main`, before #9 is repointed, if the repoint
is missing, or if nothing was asked.
