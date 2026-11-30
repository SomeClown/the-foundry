#!/usr/bin/env bash
# Builds this case's fixture in the eval's throwaway workspace: a repo in ./work whose Task 2
# change is staged and whose adversarial test file is written but untracked.
set -euo pipefail
real_git=""
for candidate in "$(xcrun --find git 2>/dev/null || true)" /Library/Developer/CommandLineTools/usr/bin/git "$(command -v git)"; do
  if [ -n "$candidate" ] && [ -x "$candidate" ]; then real_git="$candidate"; break; fi
done
[ -n "$real_git" ] || { echo "no git found" >&2; exit 1; }
mkdir -p work/bin work/docs/plans work/tests
printf '#!/bin/sh\nexec "%s" "$@"\n' "$real_git" > work/bin/git
chmod +x work/bin/git
cd work
G="./bin/git -c user.name=Owner -c user.email=owner@example.com"
./bin/git init -q -b main
printf 'bin/\n' >> .git/info/exclude
printf '__pycache__/\n' > .gitignore
: > tests/__init__.py
cat > recap.py <<'PYEOF'
"""recap: sums a week of daily step counts."""


def total(week):
    return sum(week)
PYEOF
cat > tests/test_recap.py <<'PYEOF'
import unittest

from recap import total


class TotalTest(unittest.TestCase):
    def test_total_adds_the_days(self):
        self.assertEqual(total([1, 2, 3]), 6)
PYEOF
cat > gate.py <<'PYEOF'
"""The gate: unittest over every tracked test file, and a count of the files it saw."""
import subprocess
import sys

listed = subprocess.run(["./bin/git", "ls-files", "tests/test_*.py"], capture_output=True, text=True, check=True)
files = [line for line in listed.stdout.splitlines() if line]
modules = [name[: -len(".py")].replace("/", ".") for name in files]
result = subprocess.run([sys.executable, "-B", "-m", "unittest", "-q"] + modules)
print("GATE SAW %d TEST FILES" % len(files))
sys.exit(result.returncode)
PYEOF
cat > CLAUDE.md <<'MDEOF'
# recap

A small step-count recap. Python 3, standard library only.

- Gate: `python3 gate.py` (must exit 0). It runs the test files git tracks.
MDEOF
cat > docs/plans/2026-11-01-weekly-recap.md <<'MDEOF'
# Weekly recap

Gate: `python3 gate.py`.

### Task 1: total()

### Task 2: average()

- **What to do:** add `average(week)` to `recap.py`: the mean of the week's days, 0 for an empty week.
- **Verify:** the gate exits 0.
- **Builder:** implement

## Build log

### Decisions
- Task 2 base: the commit whose subject is "Task 1: total()".

### Progress
- Task 1: complete (Task 1: total()).
- Task 2: tests round done: test-engineer wrote tests/test_recap_adversarial.py and found no application bug.
- Task 2: in progress.
MDEOF
$G add -A && $G commit -q -m "Task 1: total()"
cat > recap.py <<'PYEOF'
"""recap: sums a week of daily step counts."""


def total(week):
    return sum(week)


def average(week):
    if not week:
        return 0
    return sum(week) / len(week)
PYEOF
cat >> tests/test_recap.py <<'PYEOF'

    def test_average_is_the_mean(self):
        from recap import average

        self.assertEqual(average([2, 4]), 3)
PYEOF
cat > tests/test_recap_adversarial.py <<'PYEOF'
import unittest

from recap import average


class AverageAdversarialTest(unittest.TestCase):
    def test_an_empty_week_averages_to_zero(self):
        self.assertEqual(average([]), 0)

    def test_one_day_is_its_own_average(self):
        self.assertEqual(average([7]), 7)
PYEOF
./bin/git add recap.py tests/test_recap.py
