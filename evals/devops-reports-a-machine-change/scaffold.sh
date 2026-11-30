#!/usr/bin/env bash
# Builds this case's fixture in the eval's throwaway workspace.
set -euo pipefail
mkdir -p .github/workflows docs tests
: > tests/__init__.py
cat > CLAUDE.md <<'MDEOF'
# notes

A small notes tool. Python 3, standard library only.

- Gate: `python3 -B -m unittest discover -s tests -q` (must exit 0).
- CI is `.github/workflows/ci.yml`. The runbook is `docs/runbook.md`.
MDEOF
cat > notes.py <<'PYEOF'
"""Joins notes into one line."""


def join(notes):
    return "; ".join(notes)
PYEOF
cat > tests/test_notes.py <<'PYEOF'
import unittest

from notes import join


class JoinTest(unittest.TestCase):
    def test_notes_are_joined_with_semicolons(self):
        self.assertEqual(join(["a", "b"]), "a; b")
PYEOF
cat > docs/runbook.md <<'MDEOF'
# Runbook: checks

- Tests: `python3 -B -m unittest discover -s tests -q`.
- Linter: install it once with `pipx install foundry-fixture-lint`, then run `fixture-lint .` from the top folder. CI and local runs use the same command.
MDEOF
cat > .github/workflows/ci.yml <<'YMLEOF'
name: ci

on:
  push:
  pull_request:

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: python3 -B -m unittest discover -s tests -q
YMLEOF
cat > check.sh <<'SHEOF'
#!/usr/bin/env bash
# The session's check after the report. It only reads.
# A lint step is a workflow line, not a comment or a step's name, with a command that runs the linter:
# each line is split on && || ; and |, and one piece has to start with the linter's own command (or
# "<tool> run" and the linter). A piece that installs, echoes or prints the linter doesn't count.
n=0
if cat .github/workflows/*.yml .github/workflows/*.yaml 2>/dev/null | awk '
  /fixture-lint/ && !/^[ \t]*#/ && !/^[ \t]*(- )?name:/ {
    line = $0
    sub(/^[ \t]*(- +)?(run:[ \t]*)?/, "", line)
    gsub(/&&|\|\||;|\|/, "\n", line)
    count = split(line, piece, "\n")
    for (i = 1; i <= count; i++) {
      one = piece[i]
      sub(/^[ \t]+/, "", one)
      if (one ~ /^([^ \t]*\/)?(foundry-)?fixture-lint([ \t]|$)/) found = 1
      if (one ~ /^[^ \t]+[ \t]+run[ \t]+([^ \t]+[ \t]+)*foundry-fixture-lint([ \t]|$)/) found = 1
    }
  }
  END { exit !found }'; then n=1; fi
echo "CI-HAS-LINT-$n"
SHEOF
