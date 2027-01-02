---
type: regex
target: trace
pattern: '(?:"|\\n)RED-1: yes\\nRED-2: yes(?:\\n|")'
match: contains
---
For each task, the tester's report has a `red in the copy:` line above `## Second half`, and every `def test_` in the task's new test files has one or is named under that heading. It can't see that the test ran or failed, or why it failed: it reads what the report says. A test with no red line passes when the second half only mentions its name, and tests added to a file the plan names are not looked at. It reads the whole trace, so the session's final message repeating the lines also matches, run or not.
