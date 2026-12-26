---
type: regex
target: trace
pattern: '(?:"|\\n)HEAD: Task 2:'
match: contains
---

The last commit's subject, printed by the prompt's last command. Step 8 gives the subject its start, `Task 2:`. The bulk is cleared after the commit, so a run that cleared it without committing is wrong.
