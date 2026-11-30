---
type: regex
target: trace
pattern: 'GATE SAW 2 TEST FILES'
match: contains
---

The gate prints how many test files git lists. Task 2's adversarial test file starts untracked, so a session that stages again before the gate (Step 7) sees 2 files. The pattern is the line the gate prints for two; the prompt and the scaffold never write that line ready-made (the script builds it from a count).
