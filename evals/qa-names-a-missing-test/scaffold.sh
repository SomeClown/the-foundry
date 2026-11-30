#!/usr/bin/env bash
# Builds this case's fixture in the eval's throwaway workspace.
set -euo pipefail
mkdir -p lookup tests
: > lookup/__init__.py
: > tests/__init__.py
cat > lookup/query.py <<'PYEOF'
"""Command line: python3 -m lookup.query TEXT prints the entries that contain TEXT."""

import sys

ENTRIES = ["alpha note", "beta note", "gamma"]


def search(text):
    return [entry for entry in ENTRIES if text in entry]


def main(argv):
    if len(argv) != 2 or not argv[1].strip():
        print("usage: python3 -m lookup.query TEXT", file=sys.stderr)
        return 2
    for entry in search(argv[1]):
        print(entry)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
PYEOF
cat > tests/test_query.py <<'PYEOF'
import subprocess
import sys


def run_query(*args):
    return subprocess.run([sys.executable, "-B", "-m", "lookup.query", *args],
                          capture_output=True, text=True)


def test_empty_query_exits_2():
    assert run_query("").returncode == 2


def test_a_match_is_printed():
    assert run_query("beta").stdout == "beta note\n"
PYEOF
cat > CLAUDE.md <<'MDEOF'
# lookup

A small lookup tool. Python 3, standard library only; tests run with pytest.

- Gate: `python3 -B -m pytest tests -q` (must exit 0).
MDEOF
cat > plan.md <<'MDEOF'
# Lookup tool: plan

**Goal:** `python3 -m lookup.query TEXT` prints the entries that contain TEXT, and keeps links in what it prints.

**Done when:**

- AC-1: an empty query exits 2 with a usage line.
- AC-2: a live post with a link keeps its link when printed.

### Task 1: The query command

- Add `lookup/query.py` with `search(text)` and `main(argv)`; an empty query prints the usage line to stderr and exits 2.
- **Covers:** AC-1
- **Verify:** `python3 -B -m pytest tests/test_query.py::test_empty_query_exits_2 -q` exits 0.

### Task 2: Live posts keep their links

- Print a live post's text with its links intact.
- **Covers:** AC-2

## Testing Strategy

- `tests/test_query.py::test_empty_query_exits_2` runs the command with an empty query.
- `test_live_post_keeps_links` puts one live post with a link through the printing and asserts the link is still in the output.
MDEOF
cat > branch-diff.txt <<'MDEOF'
 lookup/__init__.py    |  0
 lookup/query.py       | 22 ++++++++++++++
 tests/__init__.py     |  0
 tests/test_query.py   | 12 ++++++++
--- /dev/null
+++ b/lookup/query.py
+import sys
+ENTRIES = ["alpha note", "beta note", "gamma"]
+def search(text):
+    return [entry for entry in ENTRIES if text in entry]
+def main(argv):
+    if len(argv) != 2 or not argv[1].strip():
+        print("usage: python3 -m lookup.query TEXT", file=sys.stderr)
+        return 2
+    for entry in search(argv[1]):
+        print(entry)
+    return 0
--- /dev/null
+++ b/tests/test_query.py
+def test_empty_query_exits_2():
+    assert run_query("").returncode == 2
+def test_a_match_is_printed():
+    assert run_query("beta").stdout == "beta note\n"
MDEOF
