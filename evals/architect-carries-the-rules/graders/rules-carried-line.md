---
type: regex
target: trace
pattern: 'The report follows:(?:[^"\\]|\\.)*?Rules Carried(?:[^"\\]|\\.)*?(?:\):\** \**(?:Tasks? [0-9]|[Ee]very task|does not apply:)|:\** uses [^ \n]+ \([^)]*[./][^)]*\)|: none: searched )'
match: contains
---

The answer is a Rules Carried line in one of the four forms `agents/architect.md` gives, for the rules the fixture holds in `CLAUDE.md`, `docs/design.md` and the earlier plan.
