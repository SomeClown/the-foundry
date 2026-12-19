---
type: regex
target: trace
pattern: 'The report follows:(?:[^"\\]|\\.)*?Checked Values(?:[^"\\]|\\.)*?: (?:ran |worked out: |searched: |not tried: )'
match: contains
weight: 3
---

The plan has its Checked Values section, with at least one line in one of the four forms `agents/architect.md` gives.
