---
type: regex
target: trace
pattern: '(?:"|\\n)NEW-1: yes\\nNEW-2: yes(?:\\n|")'
match: contains
---
For each of the two tasks, the task's commit added a test file the plan doesn't name, and the builder's package names none of those. It can't see who wrote the file: a builder's own extra file written after the package would pass, and one the builder made and packaged misses. A fix round packages the tree again, the tester's files included, so a right run with a fix round can miss this; such a miss is read by hand. It reads the whole trace, so the session's final message repeating the lines also matches, run or not.
