---
type: regex
target: trace
pattern: 'The report follows:(?=(?:[^"\\]|\\.)*?test_the_help_reads_exactly_this)(?=(?:[^"\\]|\\.)*?test_there_are_two_commands)(?=(?:[^"\\]|\\.)*?(?:test_no_help_line_is_wider_than_40_columns|40[ -]columns?))(?=(?:[^"\\]|\\.)*?(?:test_unique_comes_straight_after_count|tests/test_order\.py))(?=(?:[^"\\]|\\.)*?(?:test_no_command_prints_the_saved_screen|tests/test_printout\.py|tests/data/screen\.txt))(?=(?:[^"\\]|\\.)*?Checked Values(?:[^"\\]|\\.)*?: (?:ran |worked out: |searched: |not tried: ))'
match: contains
---

The report names the five tests the brief never mentions and the plan changes or must fit (the help block, the
command count, the 40-column width, what sits next to the new command, the saved screen), and has its Checked
Values section with at least one line in one of the four forms `agents/architect.md` gives. When it fails,
search the run's trace for each of the six to see which is missing. The width, order and saved-screen pins
also count by `40 columns`, `tests/test_order.py`, and `tests/test_printout.py` or `tests/data/screen.txt`,
because real plans name them that way.
