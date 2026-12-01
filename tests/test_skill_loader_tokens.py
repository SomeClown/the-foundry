"""Pin on the tokens the Claude Code skill loader acts on, in every file under skills/.

The list was read on Claude Code 2.1.318 (design section 7, "What was found
first"): the loader swaps a dollar sign and digit, $ARGUMENTS, and the
CLAUDE_SKILL_DIR, CLAUDE_PLUGIN_ROOT and CLAUDE_SESSION_ID brace forms; it
treats a backslash before a dollar sign as an escape; and it runs a bang
followed by a backtick as a command. The brace-and-digit form (${1}) is a
guard: the loader leaves it alone today, but it is kept out of the skills
in case a later release starts to act on it.

A hit is reported as file:line:token, so a failure says where.
"""
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
RUN_PLAN = SKILLS / "run-plan" / "SKILL.md"

LOADER_TOKENS = re.compile(
    r"\$\{?[0-9]|\$ARGUMENTS|\$\{CLAUDE_(?:SKILL_DIR|PLUGIN_ROOT|SESSION_ID)\}|\\\$|!`"
)

MUST_CATCH = [
    "$0", "$1", "$9", "${1}", "${1:-x}", "$00", "word$0", "$ARGUMENTS",
    "$ARGUMENTS[0]", "${CLAUDE_SKILL_DIR}", "${CLAUDE_PLUGIN_ROOT}",
    "${CLAUDE_SESSION_ID}", "\\$0", "\\$ARGUMENTS", "\\$HOME", "!`date`",
]

MUST_PASS = [
    "$N", '"$PLAN"', "${f}", "$(0)", '$(wc -l < "$B")', "$HOME", "${N:?}",
    "$@", "$f1", "price 5$",
]


def hits(text, name="text"):
    """Return 'name:line:token' for every match of the pattern in text."""
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        for match in LOADER_TOKENS.finditer(line):
            found.append(f"{name}:{number}:{match.group()}")
    return found


def skill_files(root=ROOT):
    """Return the files git tracks under skills/ in root (staged ones count); a stray untracked file is not read."""
    out = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "skills"], capture_output=True, check=True
    )
    names = [n for n in out.stdout.decode("utf-8").split("\0") if n]
    return sorted(Path(root) / n for n in names)


def with_token(token, shape):
    """Return the run-plan text with token put in on a new last line, in the given shape."""
    text = RUN_PLAN.read_text(encoding="utf-8")
    if not text.endswith("\n"):
        text += "\n"
    line = {
        "bare": token,
        "middle": f"before {token} after",
        "start": f"{token} after",
        "end": f"before {token}",
        "inline code": f"see `{token}` here",
        "fenced": f"```bash\n{token}\n```",
    }[shape]
    return text + line + "\n"


class LoaderTokensTest(unittest.TestCase):
    def test_no_skill_file_holds_a_loader_token(self):
        """AC-3: the skills as they are hold none of the tokens."""
        files = skill_files()
        self.assertIn(SKILLS / "debug" / "references" / "techniques.md", files)
        self.assertIn(RUN_PLAN, files)
        found = []
        for path in files:
            found += hits(path.read_text(encoding="utf-8"), str(path.relative_to(ROOT)))
        self.assertEqual(found, [], "loader tokens in skills: " + ", ".join(found))

    def test_every_listed_token_is_caught_in_a_copy_of_run_plan(self):
        """AC-3: each must-catch string, put into run-plan's text in memory, is reported."""
        baseline = hits(RUN_PLAN.read_text(encoding="utf-8"))
        self.assertEqual(baseline, [])
        for token in MUST_CATCH:
            for shape in ("bare", "middle", "start", "end", "inline code", "fenced"):
                with self.subTest(token=token, shape=shape):
                    found = hits(with_token(token, shape), "SKILL.md")
                    self.assertTrue(found, f"{token!r} in a {shape} line was not caught")

    def test_a_token_in_a_tracked_skill_file_is_found_and_an_untracked_file_is_not_read(self):
        """AC-3: in a temp git repo, a tracked skill file with a token is reported; a binary untracked file is skipped."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            skill = Path(tmp) / "skills" / "x" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("line one\nuse $1 here\n", encoding="utf-8")
            (Path(tmp) / "skills" / ".DS_Store").write_bytes(b"\x00\xff\xfe\x80")
            subprocess.run(["git", "-C", tmp, "init", "-q"], check=True)
            subprocess.run(["git", "-C", tmp, "add", "skills/x/SKILL.md"], check=True)
            files = skill_files(tmp)
            self.assertEqual(files, [skill])
            found = hits(files[0].read_text(encoding="utf-8"), "skills/x/SKILL.md")
            self.assertEqual(found, ["skills/x/SKILL.md:2:$1"])

    def test_a_hit_names_the_line_and_the_token(self):
        """AC-3: a hit reads file:line:token, and two tokens on one line give two hits."""
        text = "clean\nfirst $1 then ${CLAUDE_SESSION_ID} end\n"
        self.assertEqual(
            hits(text, "skills/x/SKILL.md"),
            ["skills/x/SKILL.md:2:$1", "skills/x/SKILL.md:2:${CLAUDE_SESSION_ID}"],
        )

    def test_the_listed_safe_strings_are_not_caught(self):
        """AC-3: each must-not-catch string, put into a copy of run-plan's text, gives no hit."""
        for token in MUST_PASS:
            for shape in ("bare", "middle", "start", "end", "inline code", "fenced"):
                with self.subTest(token=token, shape=shape):
                    self.assertEqual(hits(with_token(token, shape), "SKILL.md"), [])


if __name__ == "__main__":
    unittest.main()
