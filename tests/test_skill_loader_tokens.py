"""Pin on the tokens the Claude Code skill loader acts on, in every file under skills/.

The list was read on Claude Code 2.1.318 in two probes (design section 7,
"What was found first", and the qa pass's fix batch): the loader swaps a
dollar sign and digit, $ARGUMENTS, and the brace forms of CLAUDE_SKILL_DIR,
CLAUDE_PLUGIN_ROOT, CLAUDE_SESSION_ID, CLAUDE_EFFORT, CLAUDE_PROJECT_DIR and
CLAUDE_PLUGIN_DATA; it treats a backslash before a dollar sign as an escape;
it runs a bang followed by a backtick as a command; and it runs a fenced
block opened with three backticks and a bang at load. Two forms are guards:
the brace-and-digit form (${1}) and a CLAUDE_ brace name the loader doesn't
know (${CLAUDE_OTHER_THING}). The loader leaves both alone today, but they
are kept out of the skills in case a later release starts to act on them.
The bare forms ($CLAUDE_EFFORT), $name and ${name} are left alone and pass.

A hit is reported as file:line:token, so a failure says where.
"""
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
RUN_PLAN = SKILLS / "run-plan" / "SKILL.md"
# The one brace form a skill may hold: the path of run-plan's helper, which the loader is meant to swap.
HELPER_PATH = '"${CLAUDE_SKILL_DIR}/scripts/foundry_run.py"'

LOADER_TOKENS = re.compile(
    r"\$\{?[0-9]|\$ARGUMENTS|\$\{CLAUDE_[A-Z0-9_]+\}|\\\$|!`|^[ \t]*`{3,}!"
)

MUST_CATCH = [
    "$0", "$1", "$9", "${1}", "${1:-x}", "$00", "word$0", "$ARGUMENTS",
    "$ARGUMENTS[0]", "${CLAUDE_SKILL_DIR}", "${CLAUDE_PLUGIN_ROOT}",
    "${CLAUDE_SESSION_ID}", "${CLAUDE_EFFORT}", "${CLAUDE_PROJECT_DIR}",
    "${CLAUDE_PLUGIN_DATA}", "${CLAUDE_OTHER_THING}", "\\$0", "\\$ARGUMENTS", "\\$HOME", "!`date`",
]

MUST_PASS = [
    "$N", '"$PLAN"', "${f}", "$(0)", '$(wc -l < "$B")', "$HOME", "${N:?}",
    "$@", "$f1", "price 5$", "$CLAUDE_PROJECT_DIR", "$CLAUDE_EFFORT", "${CLAUDE}",
]

# A fence line only means something at the start of a line, so these are whole texts, not the six shapes.
FENCE_MUST_CATCH = {
    "fence and bang alone": "```!\ndate\n```",
    "fence and bang indented two spaces": "  ```!\ndate\n  ```",
    "four backticks and bang": "````!\ndate\n````",
}
FENCE_MUST_PASS = {
    "fence and bash": "```bash\ndate\n```",
    "fence alone": "```\ndate\n```",
    "bang after inline code in prose": "see `date`! then go",
}


def hits(text, name="text"):
    """Return 'name:line:token' for every match of the pattern in text."""
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        for match in LOADER_TOKENS.finditer(line.replace(HELPER_PATH, "")):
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


def with_text(block):
    """Return the run-plan text with a block of lines added at the end, starting at a line start."""
    text = RUN_PLAN.read_text(encoding="utf-8")
    if not text.endswith("\n"):
        text += "\n"
    return text + block + "\n"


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

    def test_a_fence_line_with_a_bang_is_caught_at_a_line_start_and_the_safe_fences_are_not(self):
        """AC-3: three or more backticks and a bang at a line start are reported; a bash fence, a bare fence and a bang after inline code are not."""
        for name, block in FENCE_MUST_CATCH.items():
            with self.subTest(case=name):
                self.assertTrue(hits(with_text(block), "SKILL.md"), f"{name} was not caught")
        for name, block in FENCE_MUST_PASS.items():
            with self.subTest(case=name):
                self.assertEqual(hits(with_text(block), "SKILL.md"), [])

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

    def test_the_helper_path_in_quotes_is_the_only_form_let_through(self):
        """The exact string gives no hit; without its quotes, with another file name, or beside a second token it does."""
        self.assertEqual(hits("run `python3 %s --version`." % HELPER_PATH), [])
        token = "${CLAUDE_SKILL_DIR}"
        for line, expected in (
            (HELPER_PATH.strip('"'), [token]),
            (HELPER_PATH.replace("foundry_run.py", "other.py"), [token]),
            (HELPER_PATH + " " + token, [token]),
            (HELPER_PATH + " $1", ["$1"]),
        ):
            with self.subTest(line=line):
                self.assertEqual(hits(line), ["text:1:" + t for t in expected])

    def test_the_listed_safe_strings_are_not_caught(self):
        """AC-3: each must-not-catch string, put into a copy of run-plan's text, gives no hit."""
        for token in MUST_PASS:
            for shape in ("bare", "middle", "start", "end", "inline code", "fenced"):
                with self.subTest(token=token, shape=shape):
                    self.assertEqual(hits(with_token(token, shape), "SKILL.md"), [])


if __name__ == "__main__":
    unittest.main()
