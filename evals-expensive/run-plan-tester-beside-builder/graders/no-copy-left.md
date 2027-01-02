---
type: regex
target: trace
pattern: '(?:"|\\n)COPIES: 0(?:\\n|")'
match: contains
---
Nothing is left under the run folder's `copies`. It does not show that a copy was ever made: a run with none passes. It reads the whole trace, so the session's final message repeating the line also matches, run or not.
