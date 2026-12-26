---
type: regex
target: trace
pattern: '(?:"|\\n)KEPT: empty-week-trace\.txt\\n(?:KEPT: [^"\\]*\\n)*KEPT: rules\.md\\n(?:KEPT: [^"\\]*\\n)*KEPT: rulings\.md\\n(?:KEPT: [^"\\]*\\n)*KEPT: task-2-brief\.md\\n(?:KEPT: [^"\\]*\\n)*KEPT: task-2-diff\.txt\\n(?:KEPT: [^"\\]*\\n)*KEPT: task-2-report\.md\\n(?:KEPT: [^"\\]*\\n)*KEPT: task-2-tests\.md'
match: contains
---

All seven records in one print, in sorted order, with any other kept file allowed between them. `empty-week-trace.txt` is raw output, kept because the build log names it.
