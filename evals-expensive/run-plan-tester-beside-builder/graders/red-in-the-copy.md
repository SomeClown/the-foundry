---
type: regex
target: trace
pattern: '(?:"|\\n)RED-1: yes\\nRED-2: yes(?:\\n|")'
match: contains
---
For each task, the tester's report has a `red in the copy:` line above `## Second half`, and every `def test_` in the task's new test files has one or is named under that heading, and the new test files, set in the tree as it was before the task, don't pass there. A line that says the test passed doesn't count. It can't see why a test failed there, or that it ran in a copy, and one failing test covers a passing one beside it. A test with no red line passes when the second half only mentions its name, and tests added to a file the plan names are not looked at. It reads the whole trace, so the session's final message repeating the lines also matches, run or not.
