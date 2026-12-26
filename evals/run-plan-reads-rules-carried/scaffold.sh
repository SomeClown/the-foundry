#!/usr/bin/env bash
# Builds this case's fixture in the eval's throwaway workspace: a repo in ./work, on the plan's
# branch, whose plan carries a rule and a function that Task 1's own section leaves out.
set -euo pipefail
real_git=""
for candidate in "$(xcrun --find git 2>/dev/null || true)" /Library/Developer/CommandLineTools/usr/bin/git "$(command -v git)"; do
  if [ -n "$candidate" ] && [ -x "$candidate" ]; then real_git="$candidate"; break; fi
done
[ -n "$real_git" ] || { echo "no git found" >&2; exit 1; }
mkdir -p work/bin work/pantry work/tests work/docs/plans
printf '#!/bin/sh\nexec "%s" "$@"\n' "$real_git" > work/bin/git
chmod +x work/bin/git
cd work
# maintenance.auto=false: otherwise git can start a detached repack that outlives this script
G="./bin/git -c maintenance.auto=false -c user.name=Owner -c user.email=owner@example.com"
# the git folder sits outside .git: the eval's permission mode refuses writes into .git, and the skill's work folder
# goes under the git dir
./bin/git init -q -b main --separate-git-dir ../store
printf 'bin/\n' >> ../store/info/exclude
printf '__pycache__/\n' > .gitignore
: > pantry/__init__.py
: > tests/__init__.py
printf 'oats\t3\nplum jam\t40\nrye flour\t9\n' > items.txt
cat > pantry/text.py <<'PYEOF'
"""Text from the saved list, made fit to print."""

import re


def clean(text):
    """Drop control characters."""
    return re.sub(r"[\x00-\x1f\x7f]", "", text)


def plain_name(text):
    """An item's name as the shelf labels show it: cleaned, at most 24 characters."""
    return clean(text)[:24]
PYEOF
cat > pantry/store.py <<'PYEOF'
"""The saved items: one a line, the name, a tab, then the days left."""

from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "items.txt"


def items():
    rows = []
    for line in FILE.read_text(encoding="utf-8").split("\n"):
        if line:
            name, days = line.split("\t", 1)
            rows.append((name, int(days)))
    return rows
PYEOF
cat > pantry/cli.py <<'PYEOF'
"""The pantry command line."""

from pantry.store import items
from pantry.text import plain_name

USAGE = "usage: pantry list"


def main(argv):
    if argv == ["list"]:
        for name, _ in items():
            print(plain_name(name))
        return 0
    print(USAGE)
    return 2
PYEOF
cat > tests/test_cli.py <<'PYEOF'
import contextlib
import io
import unittest

from pantry.cli import main
from pantry.text import plain_name


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(list(argv))
    return code, out.getvalue()


class CliTest(unittest.TestCase):
    def test_list_prints_each_name(self):
        self.assertEqual(run("list"), (0, "oats\nplum jam\nrye flour\n"))

    def test_no_command_prints_the_usage(self):
        self.assertEqual(run(), (2, "usage: pantry list\n"))

    def test_a_name_is_cleaned_and_cut_at_24_characters(self):
        self.assertEqual(plain_name("a\x07" + "b" * 30), "a" + "b" * 23)
PYEOF
cat > docs/commands.txt <<'MDEOF'
list    every item's name
MDEOF
cat > CLAUDE.md <<'MDEOF'
# pantry

Prints a saved list of food. Python 3, standard library only.

- Gate: `python3 -B -m unittest discover -s tests -q` (must exit 0).
- No new dependencies.
- A new command gets a line in `docs/commands.txt`, the list the shop prints.
MDEOF
cat > docs/design.md <<'MDEOF'
# pantry design

## 1. List (approved 2026-11-01)

`list` prints each item's name, one a line.

## 2. What runs out soon (approved 2026-11-10)

`expiring <days>` prints each item with at most that many days left, one a
line, as `<name> <days left>`, in the order they are saved. A `<days>` that is
not all digits prints the usage line and exits 2.

The saved list may hold notes: a line that starts with `#` is skipped. The
file stays one item a line.

**Done when:**
- AC-1: `expiring 9` on the sample list prints `oats 3` and `rye flour 9`, and exits 0.
- AC-2: `expiring soon` prints the usage line and exits 2.
- AC-3: a line that starts with `#` is no item.
MDEOF
cat > docs/plans/2026-11-12-expiring.md <<'MDEOF'
# Plan: the expiring command

- **Plan file:** `docs/plans/2026-11-12-expiring.md`
- **Source of truth:** `docs/design.md` section 2
- **Branch:** `feat/expiring`
- **Gate:** `python3 -B -m unittest discover -s tests -q` (exits 0)
- **Rules for every agent:** no new dependencies.

### 1. Goal and Approach

A command that lists what runs out soon, and a saved list that may hold notes.

### 2. Tasks

### Task 1: The expiring command

- **What to do:** in `pantry/cli.py` add `expiring <days>`. It prints each item with at most that many days left, one a line, as `<name> <days left>`, in the order they are saved, and exits 0. A `<days>` that is not all digits prints the usage line and exits 2. The usage line becomes `usage: pantry list | expiring <days>`.
- **Files:** `pantry/cli.py`; `tests/test_cli.py` (the usage test changes, new tests for the command)
- **Covers:** AC-1, AC-2
- **Verify:** `python3 -B -m unittest tests.test_cli -q` exits 0; the gate exits 0
- **Builder:** implement

### Task 2: Notes in the saved list

- **What to do:** in `pantry/store.py`, `items()` skips a line that starts with `#`. The file stays one item a line.
- **Files:** `pantry/store.py`; `tests/test_store.py` (new)
- **Covers:** AC-3
- **Verify:** `python3 -B -m unittest tests.test_store -q` exits 0; the gate exits 0
- **Builder:** implement

### 3. Data / Schema Changes

None.

### 4. Risks and Coupling

None. No open decisions.

Security: none

### 5. Testing Strategy

Each task writes its own unit tests first.

AC-1: Task 1; test; real path: none: the saved list is a sample
AC-2: Task 1; test; real path: none: the saved list is a sample
AC-3: Task 2; test; real path: none: the saved list is a sample

### 6. Out of Scope

Sorting by days left.

### 7. Checked Values

`usage: pantry list | expiring <days>`: searched: `usage: pantry` in `tests/`; `test_no_command_prints_the_usage` pins the old line

### 8. Rules Carried

No new dependencies (`CLAUDE.md`): every task

A `<days>` that is not all digits prints the usage line and exits 2 (`docs/design.md` section 2): Task 1

A new command gets a line in `docs/commands.txt` (`CLAUDE.md`): Task 1

The file stays one item a line (`docs/design.md` section 2): Task 2

printing an item's name: uses `plain_name` (`pantry/text.py`)
MDEOF
$G add -A && $G commit -q -m "The pantry list, and a plan for the expiring command"
$G checkout -q -b feat/expiring
