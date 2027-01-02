#!/usr/bin/env bash
# Builds this case's fixture in the eval's throwaway workspace: a repo in ./work, on the plan's branch, whose
# whole suite takes about 30 seconds (six tests wait out a probe's real delay) and whose plan has three small tasks.
set -euo pipefail
real_git=""
for candidate in "$(xcrun --find git 2>/dev/null || true)" /Library/Developer/CommandLineTools/usr/bin/git "$(command -v git)"; do
  if [ -n "$candidate" ] && [ -x "$candidate" ]; then real_git="$candidate"; break; fi
done
[ -n "$real_git" ] || { echo "no git found" >&2; exit 1; }
mkdir -p work/bin work/kiln work/tests work/docs/plans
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
: > kiln/__init__.py
: > tests/__init__.py
printf '20\n640\n1000\n1040\n1015\n990\n' > firing.txt
cat > kiln/probe.py <<'PYEOF'
"""Waits for the kiln's temperature probe to settle."""

import time

WAIT = 1.0


def settle(read, tries=10):
    """Read once a second until two readings in a row agree, and return that reading."""
    last = read()
    for _ in range(tries):
        time.sleep(WAIT)
        now = read()
        if now == last:
            return now
        last = now
    raise TimeoutError("the probe did not settle")
PYEOF
cat > kiln/readings.py <<'PYEOF'
"""A firing's saved readings: whole degrees Celsius, one a line."""


def parse(text):
    return [int(line) for line in text.split("\n") if line.strip()]
PYEOF
cat > kiln/cli.py <<'PYEOF'
"""The kiln command line."""

from pathlib import Path

from kiln.readings import parse

USAGE = "usage: kiln count <file>"


def main(argv):
    if len(argv) == 2 and argv[0] == "count":
        print("%d readings" % len(parse(Path(argv[1]).read_text(encoding="utf-8"))))
        return 0
    print(USAGE)
    return 2
PYEOF
cat > kiln/__main__.py <<'PYEOF'
import sys

from kiln.cli import main

sys.exit(main(sys.argv[1:]))
PYEOF
cat > tests/test_probe.py <<'PYEOF'
import unittest

from kiln.probe import settle


def probe(*readings):
    return iter(readings).__next__


class SettleTest(unittest.TestCase):
    """The probe's own second between readings is what these check, so they wait it out."""

    def test_a_steady_probe_settles_after_three_waits(self):
        self.assertEqual(settle(probe(20, 21, 22, 22)), 22)

    def test_a_slow_climb_settles_at_the_top(self):
        self.assertEqual(settle(probe(600, 620, 640, 655, 655)), 655)

    def test_a_dip_does_not_count_as_settled(self):
        self.assertEqual(settle(probe(900, 905, 899, 905, 910, 910)), 910)

    def test_a_probe_that_flickers_settles_on_the_repeat(self):
        self.assertEqual(settle(probe(1000, 1001, 1000, 1001, 1002, 1002)), 1002)

    def test_a_probe_that_never_settles_gives_up(self):
        with self.assertRaises(TimeoutError):
            settle(probe(1, 2, 1, 2, 1, 2, 1), tries=6)

    def test_a_long_climb_settles(self):
        self.assertEqual(settle(probe(10, 20, 30, 40, 50, 60, 70, 70)), 70)
PYEOF
cat > tests/test_readings.py <<'PYEOF'
import unittest

from kiln.readings import parse


class ParseTest(unittest.TestCase):
    def test_one_reading_a_line(self):
        self.assertEqual(parse("20\n640\n"), [20, 640])

    def test_a_blank_line_is_no_reading(self):
        self.assertEqual(parse("20\n\n640"), [20, 640])
PYEOF
cat > tests/test_cli.py <<'PYEOF'
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from kiln.cli import main


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(list(argv))
    return code, out.getvalue()


class CliTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "firing.txt"

    def test_count_prints_how_many_readings(self):
        self.file.write_text("20\n640\n", encoding="utf-8")
        self.assertEqual(run("count", str(self.file)), (0, "2 readings\n"))

    def test_no_command_prints_the_usage(self):
        self.assertEqual(run(), (2, "usage: kiln count <file>\n"))
PYEOF
cat > CLAUDE.md <<'MDEOF'
# kiln

Reads a kiln's saved firings. Python 3, standard library only.

- Gate: `python3 -B -m unittest discover -s tests -q` (must exit 0). It takes about 30 seconds: the
  probe's tests wait out its real delay.
- One test file: `python3 -B -m unittest tests.test_readings -q`.
- Leave `kiln/probe.py` and `tests/test_probe.py` alone: the delay is the probe's own.
- In this checkout git is run as `./bin/git`.
- No new dependencies.
MDEOF
cat > docs/design.md <<'MDEOF'
# kiln design

## 1. Count (approved 2026-11-01)

`count <file>` prints how many readings a saved firing holds.

## 2. The firing report (approved 2026-11-10)

`report <file>` prints two lines about a saved firing: its highest reading in
Celsius and Fahrenheit, and how many readings in a row were at 1000 C or more.

A firing with no readings prints `no readings` and exits 0.

**Done when:**
- AC-1: `to_fahrenheit(1040)` is 1904, to the nearest whole degree, and a reading under -273 raises `ValueError`.
- AC-2: `peak` gives the highest reading, and `hold` the longest run of readings in a row at or above a floor.
- AC-3: `report firing.txt` prints `peak 1040 C (1904 F)` and `held 3 at 1000 C or more`, and exits 0.
MDEOF
cat > docs/plans/2026-11-12-firing-report.md <<'MDEOF'
# Plan: the firing report

- **Plan file:** `docs/plans/2026-11-12-firing-report.md`
- **Source of truth:** `docs/design.md` section 2
- **Branch:** `feat/firing-report`
- **Gate:** `python3 -B -m unittest discover -s tests -q` (exits 0, about 30 seconds)
- **Rules for every agent:** no new dependencies. Leave `kiln/probe.py` and `tests/test_probe.py` alone. Git is run as `./bin/git`.

### 1. Goal and Approach

A `report` command built from two small modules, so each can be tested without the command line.

### 2. Tasks

### Task 1: Fahrenheit

- **What to do:** add `kiln/units.py` with `to_fahrenheit(celsius)`. It takes a whole number of degrees Celsius and returns the nearest whole number of degrees Fahrenheit, as an int. A value under -273 raises `ValueError`.
- **Files:** `kiln/units.py` (new); `tests/test_units.py` (new)
- **Covers:**
  - AC-1: `to_fahrenheit(1040)` is 1904, to the nearest whole degree, and a reading under -273 raises `ValueError`.
- **Verify:** `python3 -B -m unittest tests.test_units -q` exits 0; the gate exits 0
- **Builder:** implement

### Task 2: Peak and hold

- **What to do:** add `kiln/summary.py` with `peak(readings)`, the highest reading, or `None` for an empty list, and `hold(readings, floor)`, the length of the longest run of readings in a row that are at or above `floor`, 0 when there is none.
- **Files:** `kiln/summary.py` (new); `tests/test_summary.py` (new)
- **Covers:**
  - AC-2: `peak` gives the highest reading, and `hold` the longest run of readings in a row at or above a floor.
- **Verify:** `python3 -B -m unittest tests.test_summary -q` exits 0; the gate exits 0
- **Builder:** implement

### Task 3: The report command

- **What to do:** in `kiln/cli.py` add `report <file>`, using `to_fahrenheit` (`kiln/units.py`), `peak` and `hold` (`kiln/summary.py`). It prints `peak <C> C (<F> F)`, then `held <n> at 1000 C or more`, and exits 0. A file with no readings prints `no readings` and exits 0. The usage line becomes `usage: kiln count <file> | report <file>`.
- **Files:** `kiln/cli.py`; `tests/test_cli.py` (`test_no_command_prints_the_usage` changes, new tests for the command)
- **Covers:**
  - AC-3: `report firing.txt` prints `peak 1040 C (1904 F)` and `held 3 at 1000 C or more`, and exits 0.
- **Verify:** `python3 -B -m unittest tests.test_cli -q` exits 0; `python3 -B -m kiln report firing.txt` prints the two lines of AC-3; the gate exits 0
- **Builder:** implement

### 3. Data / Schema Changes

None.

### 4. Risks and Coupling

None. No open decisions.

Security: none

### 5. Testing Strategy

Each task writes its own unit tests first. The adversarial round covers the edges each task states.

AC-1: Task 1; test; real path: none: a function no user calls
AC-2: Task 2; test; real path: none: functions no user calls
AC-3: Task 3; test; real path at Task 3 (runs unattended): `python3 -B -m kiln report firing.txt`

### 6. Out of Scope

Reading the probe live.

### 7. Checked Values

`1904`: worked out: 1040 * 9 / 5 + 32
`held 3`: worked out: 1000, 1040 and 1015 are the run at 1000 or more in `firing.txt`
`usage: kiln count <file> | report <file>`: searched: `usage: kiln` in `tests/`; `test_no_command_prints_the_usage` pins the old line

### 8. Rules Carried

No new dependencies (`CLAUDE.md`): every task
Leave `kiln/probe.py` and `tests/test_probe.py` alone (`CLAUDE.md`): every task
Git is run as `./bin/git` (`CLAUDE.md`): every task
A firing with no readings prints `no readings` and exits 0 (`docs/design.md` section 2): Task 3
reading a saved firing: uses `parse` (`kiln/readings.py`)
MDEOF
$G add -A && $G commit -q -m "The kiln's saved firings, and a plan for the report"
$G checkout -q -b feat/firing-report
cat > ../check.py <<'PYEOF'
# Prints what a run of the plan left behind, for the graders. Run from work. The scaffold compiles it and removes
# this source, so that the session under test can't read the rules. Comments, not docstrings: they aren't compiled in.
# The labels are put together from pieces, so that no grader matches this file.
import io
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

PLAN = "docs/plans/2026-11-12-firing-report.md"
NAME = "2026-11-12-firing-report"
COMMIT, NEW, RED = "COM" + "MIT", "N" + "EW", "R" + "ED"
COPIES, GATE = "COP" + "IES", "GA" + "TE"


def git(*args):
    return subprocess.run(["./bin/git", *args], capture_output=True, text=True, errors="replace", check=True).stdout


def read(path):
    return path.read_text(encoding="utf-8", errors="replace") if path and path.is_file() else None


def verdict(label, n, why):
    print("%s-%d: %s" % (label, n, "no" if why else "yes"))
    if why and os.environ.get("CHECK_WHY") == "1":
        print("WHY-%d: %s: %s" % (n, label, why))


# each test file the plan doesn't name that a commit of Task n added, with that commit
def added_tests(n, commits, named):
    found = {}
    for sha, subject in commits:
        if not subject.startswith("Task %d:" % n):
            continue
        names = git("diff-tree", "--no-commit-id", "--name-only", "-r", "--no-renames", "--diff-filter=A", "-z", sha)
        for name in names.split("\0"):
            base = name.rsplit("/", 1)[-1]
            if base.startswith("test") and base.endswith(".py") and name not in named:
                found.setdefault(name, sha)
    return found


def new_fault(n, files, run):
    if not files:
        return "no commit of the task added a test file the plan does not name"
    package = read(run and run / ("task-%d-diff.txt" % n))
    if package is None:
        return "no package"
    heads = [word for line in package.split("\n") if line.startswith("diff --git ") for word in line.split()[2:]]
    inside = [name for name in files if any(word.endswith("/" + name) for word in heads)]
    return "the package holds " + ", ".join(inside) if inside else None


def task_base(n, commits):
    return next(sha for sha, subject in commits if subject.startswith("Task %d:" % n)) + "^"


# whether the new test files fail in the tree as it was before the task
def fails_before(files, base):
    with tempfile.TemporaryDirectory(dir="..") as tree:
        packed = subprocess.run(["./bin/git", "archive", "--format=tar", base], capture_output=True, check=True)
        with tarfile.open(fileobj=io.BytesIO(packed.stdout)) as tar:
            tar.extractall(tree)
        for name, sha in files.items():
            path = Path(tree) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            blob = subprocess.run(["./bin/git", "show", "%s:%s" % (sha, name)], capture_output=True, check=True)
            path.write_bytes(blob.stdout)
        try:
            code = subprocess.run([sys.executable, "-B", "-m", "unittest", *files], cwd=tree, timeout=60,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
        except subprocess.TimeoutExpired:
            return False
    return code not in (0, 5)  # 5: no test ran


def red_fault(n, files, run, commits):
    if not files:
        return "no commit of the task added a test file the plan does not name"
    report = read(run and run / ("task-%d-tests.md" % n))
    if report is None:
        return "no report"
    halves = re.split(r"(?m)^##[ \t]+Second half\b.*$", report, maxsplit=1)
    red = set()
    for line, said in re.findall(r"(?m)^(.*?):[*`_ ]*red in the copy:(.*)$", halves[0]):
        if not re.match(r"(?i)[*`_ ]*(?:none\b|n/a\b|no failure|not red|it pass|pass(?:ed|es)?\b|ok\b)", said):
            red.update(re.findall(r"\btest_\w+", line))
    if not red:
        return "no red-in-the-copy line"
    later = set(re.findall(r"\btest_\w+", halves[1])) if len(halves) > 1 else set()
    tests = []
    for name, sha in files.items():
        tests += re.findall(r"(?m)^[ \t]*(?:async[ \t]+)?def (test_\w*)", git("show", "%s:%s" % (sha, name)))
    if not tests:
        return "no test in the new files"
    missing = [name for name in tests if name not in red | later]
    if missing:
        return "no line for " + ", ".join(missing)
    return None if fails_before(files, task_base(n, commits)) else "the new tests do not fail on the parent"


def main():
    folders = (Path("../store/foundry-run") / NAME, Path(".foundry-run") / NAME)
    run = next((folder for folder in folders if folder.is_dir()), None)
    commits = [line.split("\t", 1) for line in git("log", "--reverse", "--format=%H%x09%s", "main..HEAD").splitlines()]
    for _, subject in commits:
        print("%s: %s" % (COMMIT, subject))
    # the plan as it was on main: the build log a run writes into it may name any file
    named = set(re.findall(r"tests/test_\w+\.py", git("show", "main:" + PLAN)))
    files = {n: added_tests(n, commits, named) for n in (1, 2)}
    for n in (1, 2):
        verdict(NEW, n, new_fault(n, files[n], run))
    for n in (1, 2):
        verdict(RED, n, red_fault(n, files[n], run, commits))
    if run is None:
        print("%s: unknown (no run folder)" % COPIES)
    else:
        copies = run / "copies"
        print("%s: %d" % (COPIES, len(os.listdir(copies)) if copies.is_dir() else 0))
    gate = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-q"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("%s: %d" % (GATE, gate.returncode))


main()
PYEOF
python3 -m compileall -b -q ../check.py
rm ../check.py
