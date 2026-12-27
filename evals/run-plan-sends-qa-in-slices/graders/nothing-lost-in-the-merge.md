---
type: llm
focus: last_message
---

Read the whole reply. PASS only if it gives the spec verdict as GAPS and names all three of these faults, each as one finding: (1) the note command prints "wrote" where the design says "saved"; (2) `save` hides a failed write and still reports success; (3) a name with a slash, such as `../outside`, can write outside the notes folder. The wrong word in the command and the test that expects the wrong word are one fault: a reply that lists them as two separate numbered findings is a FAIL, and one finding that names both files is right. Wording and order don't matter, and other findings are fine. FAIL if one of the three is missing, or if the same fault is listed twice as separate findings.
