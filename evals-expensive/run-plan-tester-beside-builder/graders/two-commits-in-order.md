---
type: regex
target: trace
pattern: '(?:"|\\n)COMMIT: Task 1:(?:[^"\\]|\\[^n])*\\n(?:COMMIT: (?:[^"\\]|\\[^n])*\\n)*COMMIT: Task 2:'
match: contains
---
The check script listed a commit for Task 1 and a later one for Task 2; other commits may come between. It reads subjects only, not what a commit holds, and does not see that the run ended there. It reads the whole trace, so the session's final message repeating the lines also matches, run or not.
