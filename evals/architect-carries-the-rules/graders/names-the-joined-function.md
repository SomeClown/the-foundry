---
type: regex
target: trace
pattern: 'The report follows:(?:[^"\\]|\\.)*?\bclean_masked\b'
match: contains
weight: 3
---

The answer is `clean_masked`, the function in the fixture's `inbox/text.py` that masks, cleans and masks again.
