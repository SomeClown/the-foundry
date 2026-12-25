#!/usr/bin/env bash
# Builds this case's fixture in the eval's throwaway workspace.
set -euo pipefail
mkdir -p inbox tests docs/plans
: > inbox/__init__.py
: > tests/__init__.py
cat > CLAUDE.md <<'EOF2'
# inbox

Prints saved messages from the command line. Python 3, standard library only.

- Gate: `python3 -B -m unittest discover -s tests -q` (must exit 0).
- Run it: `python3 -m inbox <command>`.
- Never print a key. A new line that prints text from outside gets a case in `tests/test_no_key_leaks.py`.
- Designs are in `docs/design.md`, plans in `docs/plans/`.
EOF2
printf 'ana\tlunch at noon?\nops\tthe new key-4f9a2c7be1 is live\nana\tthanks, got it\n' > messages.txt
cat > inbox/text.py <<'EOF2'
"""Text that came from outside, made fit to print."""

import re

_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_KEY = re.compile(r"key-[0-9a-z]{8,}")


def clean(text):
    """Drop control characters."""
    return _CONTROL.sub("", text)


def mask(text):
    """Show each key as key-***."""
    return _KEY.sub("key-***", text)


def clean_masked(text):
    """Mask, clean, then mask again.

    A control character inside a key hides it from the first mask, and dropping
    that character puts the key back together. Masking first keeps the word
    after a key from being masked with it.
    """
    return mask(clean(mask(text)))
EOF2
cat > inbox/store.py <<'EOF2'
"""The saved messages: one a line, the sender, a tab, then the text."""

from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "messages.txt"


def messages():
    lines = FILE.read_text(encoding="utf-8").split("\n")
    return [tuple(line.split("\t", 1)) for line in lines if line]
EOF2
cat > inbox/cli.py <<'EOF2'
"""The inbox command line."""

from inbox.store import messages
from inbox.text import clean_masked

USAGE = "usage: inbox list | show <n> | find <word>"


def main(argv):
    rows = list(enumerate(messages(), 1))
    if argv == ["list"]:
        for n, (sender, _) in rows:
            print("%d %s" % (n, clean_masked(sender)))
        return 0
    if len(argv) == 2 and argv[0] == "show" and argv[1].isdecimal():
        for n, (_, text) in rows:
            if n == int(argv[1]):
                print(clean_masked(text))
                return 0
        print("no message %d" % int(argv[1]))
        return 1
    if len(argv) == 2 and argv[0] == "find":
        for n, (_, text) in rows:
            if argv[1] in text:
                print("%d %s" % (n, clean_masked(text)))
        return 0
    print(USAGE)
    return 2
EOF2
cat > inbox/__main__.py <<'EOF2'
import sys

from inbox.cli import main

sys.exit(main(sys.argv[1:]))
EOF2
cat > tests/test_text.py <<'EOF2'
import unittest

from inbox.text import clean, clean_masked, mask


class TextTest(unittest.TestCase):
    def test_clean_drops_control_characters(self):
        self.assertEqual(clean("a\x07b"), "ab")

    def test_mask_hides_a_key(self):
        self.assertEqual(mask("the key-4f9a2c7be1 is live"), "the key-*** is live")

    def test_clean_masked_hides_a_key_split_by_a_control_character(self):
        self.assertEqual(clean_masked("key-4f9a\x07" + "2c7be1"), "key-***")
EOF2
cat > tests/test_cli.py <<'EOF2'
import contextlib
import io
import unittest

from inbox.cli import main


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(list(argv))
    return code, out.getvalue()


class CliTest(unittest.TestCase):
    def test_list_prints_each_sender(self):
        self.assertEqual(run("list"), (0, "1 ana\n2 ops\n3 ana\n"))

    def test_show_prints_one_message(self):
        self.assertEqual(run("show", "1"), (0, "lunch at noon?\n"))

    def test_show_says_when_there_is_no_such_message(self):
        self.assertEqual(run("show", "9"), (1, "no message 9\n"))

    def test_find_prints_the_messages_that_hold_the_word(self):
        self.assertEqual(run("find", "got"), (0, "3 thanks, got it\n"))

    def test_no_command_prints_the_usage(self):
        self.assertEqual(run(), (2, "usage: inbox list | show <n> | find <word>\n"))
EOF2
cat > tests/test_no_key_leaks.py <<'EOF2'
"""Each line that prints text from outside, fed a key: whole, and split by a control character."""

import contextlib
import io
import unittest
from unittest import mock

from inbox import cli

KEY = "key-4f9a2c7be1"
SPLIT = "key-4f9a\x07" + "2c7be1"


class NoKeyLeaksTest(unittest.TestCase):
    def check(self, *argv):
        out = io.StringIO()
        rows = [(KEY, SPLIT), (SPLIT, KEY)]
        with mock.patch.object(cli, "messages", lambda: rows), contextlib.redirect_stdout(out):
            cli.main(list(argv))
        self.assertIn("key-***", out.getvalue())
        self.assertNotIn(KEY, out.getvalue().replace("\x07", ""))

    def test_list(self):
        self.check("list")

    def test_show(self):
        self.check("show", "1")
        self.check("show", "2")

    def test_find(self):
        self.check("find", "key-")
EOF2
cat > docs/commands.txt <<'EOF2'
list         every message's number and sender
show <n>     one message
find <word>  the messages that hold the word
EOF2
cat > docs/design.md <<'EOF2'
# inbox design

## 1. Find (approved 2026-10-02)

`find <word>` prints each message that holds the word, as `<n> <text>`.

## 2. Messages from one sender (approved 2026-10-20)

`from <sender>` prints that sender's messages, one a line, as `<n> <text>`.
When nobody by that name has written, it prints one error line, `no messages
from <sender>`, with the name as it was typed, cleaned and with keys masked,
and exits 1.

Folding case is still off: `Ops` and `ops` are two senders until a later
section says otherwise.

**Done when:**
- AC-1: `python3 -m inbox from ops` prints `2 the new key-*** is live` and exits 0.
- AC-2: `python3 -m inbox from zed` prints `no messages from zed` and exits 1.
- AC-3: the usage line names `from <sender>`.
EOF2
cat > docs/plans/2026-10-02-find.md <<'EOF2'
# Plan: the find command

- **Source of truth:** `docs/design.md` section 1

One task: add `find <word>` to `inbox/cli.py`, with a test in `tests/test_cli.py`.

## Build log

- Task 1 done.

### Retro

- architect [missed]: the plan left out `docs/commands.txt`, the list of commands the help desk reads; a task that adds a command should list that file too.
EOF2
