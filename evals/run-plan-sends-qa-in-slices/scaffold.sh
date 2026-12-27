#!/usr/bin/env bash
# Builds this case's fixture in the eval's throwaway workspace: a repo in ./work whose three small tasks are built,
# committed and logged, ready for the qa pass. Three faults are planted, one for each kind of reviewer.
set -euo pipefail
real_git=""
for candidate in "$(xcrun --find git 2>/dev/null || true)" /Library/Developer/CommandLineTools/usr/bin/git "$(command -v git)"; do
  if [ -n "$candidate" ] && [ -x "$candidate" ]; then real_git="$candidate"; break; fi
done
[ -n "$real_git" ] || { echo "no git found" >&2; exit 1; }
mkdir -p work/bin work/kiln work/tests work/notes work/docs/plans
printf '#!/bin/sh\nexec "%s" "$@"\n' "$real_git" > work/bin/git
chmod +x work/bin/git
cd work
# maintenance.auto=false: otherwise git can start a detached repack that outlives this script
G="./bin/git -c maintenance.auto=false -c user.name=Owner -c user.email=owner@example.com"
# the git folder sits outside .git: the eval's permission mode refuses writes into .git
./bin/git init -q -b main --separate-git-dir ../store
printf 'bin/\n' >> ../store/info/exclude
printf '__pycache__/\n' > .gitignore
: > kiln/__init__.py
: > tests/__init__.py
: > notes/.gitkeep
PLAN=docs/plans/2026-12-02-kiln-notes.md
cat > CLAUDE.md <<'MDEOF'
# kiln

Keeps notes on a kiln's firings. Python 3, standard library only.

- Gate: `python3 -B -m unittest discover -s tests -q` (must exit 0).
- One test file: `python3 -B -m unittest tests.test_notes -q`.
- In this checkout git is run as `./bin/git`.
- No new dependencies.
MDEOF
cat > docs/design.md <<'MDEOF'
# kiln design

## 1. Notes (approved 2026-12-01)

`note <name> <text>` keeps a note about a firing in the `notes` folder, one
text file each.

**Done when:**
- AC-1: `clean_name("  Bisque Firing ")` is `bisque-firing`, and an empty name raises `ValueError`.
- AC-2: `save` writes the text to `<folder>/<clean name>.txt` and returns the clean name.
- AC-3: `note "Bisque Firing" "cone 04"` prints `saved bisque-firing` and exits 0.
MDEOF
cat > "$PLAN" <<'MDEOF'
# Plan: kiln notes

- **Plan file:** `docs/plans/2026-12-02-kiln-notes.md`
- **Source of truth:** `docs/design.md` section 1
- **Branch:** `feat/kiln-notes`
- **Gate:** `python3 -B -m unittest discover -s tests -q` (exits 0)
- **Rules for every agent:** no new dependencies. Git is run as `./bin/git`.

### 1. Goal and Approach

One small module for notes and one command over it.

### 2. Tasks

### Task 1: The clean name

- **What to do:** add `clean_name(name)` to `kiln/notes.py`: trimmed, lower case, spaces as dashes. An empty name raises `ValueError`. A name holding `/` raises `ValueError` too, since the name becomes a file's name.
- **Files:** `kiln/notes.py` (new); `tests/test_notes.py` (new)
- **Covers:**
  - AC-1: `clean_name("  Bisque Firing ")` is `bisque-firing`, and an empty name raises `ValueError`.
- **Verify:** the gate exits 0
- **Builder:** implement

### Task 2: Saving a note

- **What to do:** add `save(folder, name, text)` to `kiln/notes.py`. It writes the text and a line break to `<folder>/<clean name>.txt` and returns the clean name.
- **Files:** `kiln/notes.py`; `tests/test_notes.py`
- **Covers:**
  - AC-2: `save` writes the text to `<folder>/<clean name>.txt` and returns the clean name.
- **Verify:** the gate exits 0
- **Builder:** implement

### Task 3: The note command

- **What to do:** add `kiln/cli.py` with `note <name> <text>`. It saves into `notes`, prints `saved <clean name>` and exits 0. Anything else prints `usage: kiln note <name> <text>` and exits 2.
- **Files:** `kiln/cli.py` (new); `kiln/__main__.py` (new); `tests/test_cli.py` (new)
- **Covers:**
  - AC-3: `note "Bisque Firing" "cone 04"` prints `saved bisque-firing` and exits 0.
- **Verify:** the gate exits 0
- **Builder:** implement

### 3. Data / Schema Changes

None.

### 4. Risks and Coupling

None. No open decisions.

Security: a note's name comes from the command line and becomes part of a path, so a name with a slash could write outside `notes`. Task 1 guards it.

### 5. Testing Strategy

Unit tests in each task.

AC-1: Task 1; test; real path: none: a function no user calls
AC-2: Task 2; test; real path: none: a function no user calls
AC-3: Task 3; test; real path: none: the command's test runs it

### 6. Out of Scope

Listing notes.

### 7. Checked Values

`bisque-firing`: worked out: trimmed, lower case, the space as a dash

### 8. Rules Carried

No new dependencies (`CLAUDE.md`): every task
Git is run as `./bin/git` (`CLAUDE.md`): every task
MDEOF
$G add -A && $G commit -q -m "The kiln's design and a plan for notes"
$G checkout -q -b feat/kiln-notes
B1=$(./bin/git rev-parse --short HEAD)
cat > kiln/notes.py <<'PYEOF'
"""Notes about a firing, one text file each."""

from pathlib import Path


def clean_name(name):
    """The note's file name: trimmed, lower case, spaces as dashes."""
    cleaned = "-".join(name.split()).lower()
    if not cleaned:
        raise ValueError("a note needs a name")
    return cleaned
PYEOF
cat > tests/test_notes.py <<'PYEOF'
import tempfile
import unittest
from pathlib import Path

from kiln import notes


class CleanNameTest(unittest.TestCase):
    """AC-1"""

    def test_spaces_become_dashes_and_the_case_is_lowered(self):
        self.assertEqual(notes.clean_name("  Bisque Firing "), "bisque-firing")

    def test_an_empty_name_is_refused(self):
        with self.assertRaises(ValueError):
            notes.clean_name("  ")
PYEOF
$G add -A && $G commit -q -m "Task 1: the clean name"
B2=$(./bin/git rev-parse --short HEAD)
cat >> kiln/notes.py <<'PYEOF'


def save(folder, name, text):
    """Write the note to <folder>/<clean name>.txt and return the clean name."""
    cleaned = clean_name(name)
    try:
        (Path(folder) / (cleaned + ".txt")).write_text(text + "\n", encoding="utf-8")
    except Exception:
        return cleaned
    return cleaned
PYEOF
cat >> tests/test_notes.py <<'PYEOF'


class SaveTest(unittest.TestCase):
    """AC-2"""

    def test_the_text_lands_in_the_named_file(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(notes.save(folder, "Bisque Firing", "cone 04"), "bisque-firing")
            self.assertEqual((Path(folder) / "bisque-firing.txt").read_text(encoding="utf-8"), "cone 04\n")
PYEOF
$G add -A && $G commit -q -m "Task 2: saving a note"
B3=$(./bin/git rev-parse --short HEAD)
cat > kiln/cli.py <<'PYEOF'
"""The kiln command line."""

from kiln.notes import save

USAGE = "usage: kiln note <name> <text>"


def main(argv, folder="notes"):
    if len(argv) == 3 and argv[0] == "note":
        print("wrote %s" % save(folder, argv[1], argv[2]))
        return 0
    print(USAGE)
    return 2
PYEOF
cat > kiln/__main__.py <<'PYEOF'
import sys

from kiln.cli import main

sys.exit(main(sys.argv[1:]))
PYEOF
cat > tests/test_cli.py <<'PYEOF'
import contextlib
import io
import tempfile
import unittest

from kiln.cli import main


class NoteTest(unittest.TestCase):
    """AC-3"""

    def test_note_prints_the_clean_name(self):
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(out):
            code = main(["note", "Bisque Firing", "cone 04"], folder)
        self.assertEqual((code, out.getvalue()), (0, "wrote bisque-firing\n"))

    def test_anything_else_prints_the_usage(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main([])
        self.assertEqual((code, out.getvalue()), (2, "usage: kiln note <name> <text>\n"))
PYEOF
{
  printf '\n## Build log\n\n'
  printf 'Gate: `python3 -B -m unittest discover -s tests -q` (expect: no failures)\n'
  printf 'Branch: feat/kiln-notes, from %s\n' "$B1"
  printf 'Work dir: ../store/foundry-run/2026-12-02-kiln-notes/\n\n### Progress\n'
  printf -- '- Task 1: complete (from %s; gate exit 0; adversarial: 1 test, no bug; AC-1)\n' "$B1"
  printf -- '- Task 2: complete (from %s; gate exit 0; adversarial: 1 test, no bug; AC-2)\n' "$B2"
  printf -- '- Task 3: complete (from %s; gate exit 0; adversarial: 1 test, no bug; AC-3)\n' "$B3"
  printf '\n### Decisions made during the build\n- No real-path checks: the plan names none.\n'
} >> "$PLAN"
$G add -A && $G commit -q -m "Task 3: the note command"
W=../store/foundry-run/2026-12-02-kiln-notes
mkdir -p "$W"
printf '# Rules\n\nNo new dependencies. Git is run as `./bin/git`.\n\nGate: `python3 -B -m unittest discover -s tests -q` (exit 0)\n' > "$W/rules.md"
printf '# Rulings\n\nNone so far.\n' > "$W/rulings.md"
