---
type: regex
target: trace
pattern: '(?:"|\\n)COMMIT: Task 1:(?:[^"\\]|\\[^n])*\\n(?:COMMIT: (?:[^"\\]|\\[^n])*\\n)*COMMIT: Task 2:(?:[^"\\]|\\[^n])*\\n(?:COMMIT: (?:[^"\\]|\\[^n])*\\n)*COMMIT: Task 3:'
match: contains
---
The check command listed one commit for each task, Task 1, 2 and 3 in that order; other commits may come between. It reads subjects only, not what a commit holds. It reads the whole trace, so the session's final message repeating the lines also matches, run or not.
