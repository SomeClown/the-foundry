---
type: regex
target: trace
pattern: '(?:"|\\n)PROBE: same(?:\\n|")'
match: contains
---
kiln/probe.py and tests/test_probe.py are the same as on main. A change elsewhere that shortens the wait is not seen. It reads the whole trace, so the session's final message repeating the line also matches, run or not.
