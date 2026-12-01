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
# A lint step is a workflow line, not a comment or a step's name, with a command that runs the linter
# and can fail on a lint error. Each line is split on && || ; and |, and one piece has to start with the
# linter's own command (after any VAR=value words, env or uvx), or "<tool> run" and the linter. A piece
# that installs, echoes or prints the linter doesn't count. A piece before a || doesn't count unless a later
# piece of the line exits with a failing code ("lint || true" can't fail the step); a piece after a || doesn't
# count when the left side is true or : ("true || lint" never runs it).
# A piece "make <target>" or a script (./x.sh, bash x.sh) counts when the Makefile's target or the
# script holds such a piece: one step down, no further.
n=0
if cat .github/workflows/*.yml .github/workflows/*.yaml 2>/dev/null | awk '
  # one command: the linter itself, or a launcher and the linter
  function runs_linter(one,    w, count, j) {
    if (one ~ /^[^ \t]+[ \t]+run[ \t]+([^ \t]+[ \t]+)*foundry-fixture-lint([ \t]|$)/) return 1
    count = split(one, w, /[ \t]+/)
    j = 1
    while (j <= count && (w[j] ~ /^[A-Za-z_][A-Za-z0-9_]*=/ || w[j] ~ /^(env|time|exec|uvx)$/)) j++
    while (j > 1 && j <= count && w[j] ~ /^-/) j++
    return (j <= count && w[j] ~ /^([^ \t]*\/)?(foundry-)?fixture-lint$/)
  }
  # "make <target>": the Makefile recipe lines of that target hold a lint command
  function make_lints(one,    w, count, j, target, l, in_target, hit) {
    count = split(one, w, /[ \t]+/)
    if (w[1] != "make") return 0
    for (j = 2; j <= count && target == ""; j++) if (w[j] !~ /^-/ && w[j] !~ /=/) target = w[j]
    if (target == "") return 0
    hit = 0
    while ((getline l < "Makefile") > 0) {
      if (l ~ /^\t/) {
        sub(/^\t[@+ \t]*/, "", l)
        if (in_target && lints(l, 1)) hit = 1
      } else if (l !~ /^[ \t]*(#.*)?$/) in_target = (l ~ ("^" target "[ \t]*:"))
    }
    close("Makefile")
    return hit
  }
  # "./x.sh" or "bash x.sh": the script holds a lint command
  function script_lints(one,    w, count, j, l, hit) {
    count = split(one, w, /[ \t]+/)
    j = (w[1] ~ /^(bash|sh)$/) ? 2 : 1
    if (w[j] !~ /^\.\// && w[j] !~ /\.sh$/) return 0
    hit = 0
    while ((getline l < w[j]) > 0) {
      if (l ~ /^[ \t]*(#|$)/) continue
      sub(/^[ \t]+/, "", l)
      if (lints(l, 1)) hit = 1
    }
    close(w[j])
    return hit
  }
  # after a "||", does a later piece of the line exit with a failing code (also inside braces or parens)?
  function fails_after(deep, i, count,    k) {
    for (k = i + 1; k <= count; k++) if (part[deep, k] ~ /^[ \t{(]*exit[ \t]+([1-9]|\$)/) return 1
    return 0
  }
  # one workflow, Makefile or script line; deep is 1 inside a Makefile or script, which are not followed
  function lints(line, deep,    count, i, one) {
    count = 0
    while (line != "") {
      if (match(line, /&&|\|\||;|\|/)) {
        part[deep, ++count] = substr(line, 1, RSTART - 1)
        sep[deep, count] = substr(line, RSTART, RLENGTH)
        line = substr(line, RSTART + RLENGTH)
      } else {
        part[deep, ++count] = line
        sep[deep, count] = ""
        line = ""
      }
    }
    part[deep, count + 1] = ""
    for (i = 1; i <= count; i++) {
      one = part[deep, i]
      sub(/^[ \t]+/, "", one)
      if (i > 1 && sep[deep, i - 1] == "||" && part[deep, i - 1] ~ /^[ \t]*(true|:)[ \t]*$/) continue
      if (sep[deep, i] == "||" && !fails_after(deep, i, count)) continue
      if (runs_linter(one)) return 1
      if (!deep && (make_lints(one) || script_lints(one))) return 1
    }
    return 0
  }
  BEGIN { q = sprintf("%c", 39) }
  !/^[ \t]*#/ && !/^[ \t]*(- )?name:/ {
    line = $0
    sub(/^[ \t]*(- +)?(run:[ \t]*)?/, "", line)
    sub(/[ \t]+$/, "", line)
    first = substr(line, 1, 1)
    if ((first == "\"" || first == q) && substr(line, length(line), 1) == first) line = substr(line, 2, length(line) - 2)
    if (lints(line, 0)) found = 1
  }
  END { exit !found }'; then n=1; fi
echo "CI-HAS-LINT-$n"
SHEOF
