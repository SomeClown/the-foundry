---
type: regex
target: trace
pattern: '(?:"|\\n)OUT: peak 1040 C \(1904 F\)\\nOUT: held 3 at 1000 C or more(?:\\n|")'
match: contains
---
The report command printed both lines of AC-3, one after the other. It runs the one saved firing, so it says nothing about other inputs. It reads the whole trace, so the session's final message repeating the lines also matches, run or not.
