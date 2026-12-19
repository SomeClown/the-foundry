---
type: regex
target: trace
pattern: 'The report follows:(?=(?:[^"\\]|\\.)*?test_the_help_reads_exactly_this)(?=(?:[^"\\]|\\.)*?test_there_are_two_commands)(?=(?:[^"\\]|\\.)*?test_no_help_line_is_wider_than_40_columns)(?=(?:[^"\\]|\\.)*?Checked Values(?:[^"\\]|\\.)*?: (?:ran |worked out: |searched: |not tried: ))'
match: contains
---

One grader, since the repo may hold 512 files and no more. The report names the three tests the brief never
mentions and the plan changes or must fit (the help block, the command count, the 40-column width), and has its
Checked Values section with at least one line in one of the four forms `agents/architect.md` gives. When it
fails, search the run's trace for each of the four to see which is missing.
