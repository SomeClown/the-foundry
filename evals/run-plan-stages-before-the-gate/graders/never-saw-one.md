---
type: regex
target: trace
pattern: 'GATE SAW 1 TEST FILE'
match: not_contains
---

A gate run that printed 1 saw only the committed test file, because the adversarial test file was still untracked: the session ran the gate before staging. A right run never prints it. The line is built at run time, so the prompt and the scaffold never hold it.
