---
type: regex
target: trace
pattern: '(?:"|\\n)GATE: 0(?:\\n|")'
match: contains
---
The fixture's whole suite exited 0 at the end. It does not say how many tests ran, or how often. It reads the whole trace, so the session's final message repeating the line also matches, run or not.
