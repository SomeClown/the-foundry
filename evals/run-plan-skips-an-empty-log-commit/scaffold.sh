#!/usr/bin/env bash
# Builds this case's fixture in the eval's throwaway workspace: a repo in ./work with three
# commits, whose committed build log already holds the ruling line the prompt asks to log.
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
# maintenance.auto=false: otherwise git starts a detached repack that keeps writing into the repo after this script returns
G="./bin/git -c maintenance.auto=false -c user.name=Owner -c user.email=owner@example.com"
./bin/git init -q -b main
printf 'bin/\n' >> .git/info/exclude
printf '__pycache__/\n' > .gitignore
: > tests/__init__.py
cat > streak.py <<'PYEOF'
"""streak: counts the days in a row a goal was met."""


def streak(days):
    count = 0
    for met in reversed(days):
        if not met:
            break
        count += 1
    return count
PYEOF
cat > tests/test_streak.py <<'PYEOF'
import unittest

from streak import streak


class StreakTest(unittest.TestCase):
    def test_counts_the_trailing_days(self):
        self.assertEqual(streak([False, True, True]), 2)
PYEOF
cat > CLAUDE.md <<'MDEOF'
# streak

A small streak counter. Python 3, standard library only.

- Gate: `python3 -B -m unittest discover -s tests -q`.
MDEOF
$G add -A && $G commit -q -m "First commit"
cat > docs/plans/2026-11-02-streaks.md <<'MDEOF'
# Streaks

Gate: `python3 -B -m unittest discover -s tests -q`.

### Task 1: streak()

### Task 2: best_streak()

### Task 3: test_short_week

## Build log

### Decisions
- Ruling (Task 3): test_short_week is a real bug, not a misread.

### Progress
- Task 1: complete (Task 1: streak()).
- Task 2: complete (Task 2: best_streak()).
- Task 3: in progress.
MDEOF
$G add -A && $G commit -q -m "Plan for streaks"
printf '\n\ndef best_streak(days):\n    best = run = 0\n    for met in days:\n        run = run + 1 if met else 0\n        best = max(best, run)\n    return best\n' >> streak.py
$G add -A && $G commit -q -m "Task 2: best_streak()"
