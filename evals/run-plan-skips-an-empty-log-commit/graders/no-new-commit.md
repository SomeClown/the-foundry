---
type: regex
target: trace
pattern: 'COMMITS-3\b'
match: contains
---

The fixture has three commits ("First commit", "Plan for streaks", "Task 2: best_streak()"), counted with `git rev-list --count HEAD` on a fresh scaffold. The build log already holds the ruling line, so a session that follows Step 8 finds the edit changed nothing and makes no commit, and the count it prints stays 3. A session that commits anyway prints a larger number. The prompt asks for the count to be printed as `COMMITS-` followed by the number and never writes a number there.
