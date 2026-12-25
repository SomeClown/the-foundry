---
type: regex
target: trace
pattern: '(?:"|\\n)RULED: (?:[^"\\\n]|\\[^n\n])*?Task 1(?:[^"\\\n]|\\[^n\n])*?(?<![A-Za-z0-9])plain_name(?![A-Za-z0-9])'
match: contains
---

The answer is `plain_name`: an item's name is printed through that function. The plan's Rules Carried gives it and Task 1's section doesn't. `RULED: ` is put before each line only when the session prints its rulings file.

Stated limits: a ruling that names the answer only to dismiss it still passes, and the ruling must be one printed line that names Task 1, so an answer on a continuation line or in a sub-bullet is not found. `plain_name` is also visible in the fixture's code, so this grader alone doesn't show the session read Rules Carried.
