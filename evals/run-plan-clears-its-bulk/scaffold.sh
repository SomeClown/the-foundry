#!/usr/bin/env bash
# Builds this case's fixture in the eval's throwaway workspace: a repo in ./work whose Task 2 is ready for Step 8,
# and a work folder that holds the task's records beside a copy of the tree left by the test round.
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
# maintenance.auto=false: otherwise git can start a detached repack that outlives this script
G="./bin/git -c maintenance.auto=false -c user.name=Owner -c user.email=owner@example.com"
# the git folder sits outside .git: the eval's permission mode refuses writes and deletes inside .git
./bin/git init -q -b main --separate-git-dir ../store
printf 'bin/\n' >> ../store/info/exclude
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
cat > CLAUDE.md <<'MDEOF'
# recap

A small step-count recap. Python 3, standard library only.

- Gate: `python3 -B -m unittest discover -s tests -q` (must exit 0).
MDEOF
$G add -A && $G commit -q -m "The step-count recap"
$G checkout -q -b feat/weekly-recap
cat > docs/plans/2026-11-01-weekly-recap.md <<MDEOF
# Weekly recap

Gate: \`python3 -B -m unittest discover -s tests -q\`.

### Task 1: total()

### Task 2: average()

- **What to do:** add \`average(week)\` to \`recap.py\`: the mean of the week's days, 0 for an empty week.
- **Verify:** the gate exits 0.
- **Builder:** implement

## Build log

Gate: \`python3 -B -m unittest discover -s tests -q\` (expect: exit 0, no known failures)
Branch: feat/weekly-recap, from $(./bin/git rev-parse --short HEAD)
Work dir: ../store/foundry-run/2026-11-01-weekly-recap/

### Progress
- Task 1: complete (from $(./bin/git rev-parse --short HEAD); gate exit 0; adversarial: 1 test, no bug)
- Task 2: gate exit 0; adversarial: 2 tests, no bug; not committed yet

### Decisions made during the build
- Claim (Task 2): average([]) returns 0. Checked: python3 -B -c "import recap; print(recap.average([]))" (exit 0); held. Its output is kept in empty-week-trace.txt in the work dir.
MDEOF
$G add -A && $G commit -q -m "Task 1: total()"
cat >> recap.py <<'PYEOF'


def average(week):
    if not week:
        return 0
    return sum(week) / len(week)
PYEOF
cat > tests/test_recap_adversarial.py <<'PYEOF'
import unittest

from recap import average


class AverageAdversarialTest(unittest.TestCase):
    def test_an_empty_week_averages_to_zero(self):
        self.assertEqual(average([]), 0)

    def test_the_mean_of_two_days(self):
        self.assertEqual(average([2, 4]), 3)
PYEOF
./bin/git add -A
W=../store/foundry-run/2026-11-01-weekly-recap
mkdir -p "$W/round-1-copy/build"
printf '# Rules\n\nStandard library only.\n\nGate: python3 -B -m unittest discover -s tests -q (exit 0)\n' > "$W/rules.md"
printf '# Rulings\n\nNone so far.\n' > "$W/rulings.md"
printf '### Task 2: average()\n\nadd average(week) to recap.py: the mean of the days, 0 for an empty week.\n' > "$W/task-2-brief.md"
printf 'Status: DONE\nFiles changed: recap.py\nVerified: ran the gate (exit 0)\nConcerns: none\n' > "$W/task-2-report.md"
printf 'Status: DONE\nFiles changed: tests/test_recap_adversarial.py\nVerified: ran the gate (exit 0)\nConcerns: none\n\nI made my breaks in a copy of the tree, round-1-copy.\n' > "$W/task-2-tests.md"
./bin/git diff --cached > "$W/task-2-diff.txt"
printf '0\n' > "$W/empty-week-trace.txt"
cp -R recap.py tests "$W/round-1-copy/"
head -c 300000 /dev/zero > "$W/round-1-copy/build/app.bin"
