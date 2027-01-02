"""Tasks 2, 3 and 5 of docs/plans/2027-01-02-twice-as-fast-round-b.md: the tester's two halves, a plan two agents can build
from, the loop that sends the builder and the tester as a pair, and the docs that say so.

Covers:
- AC-6 (round B): for a contract task, builder and tester go out in one message, the tester's files are new files that
  the builder's diff doesn't hold, and each brought test is shown failing in the copy.
- AC-7 (round B): every proof run is still made: a break for every new test and the five runs are owed, the second
  half takes every test of the first, a test that passes in the copy isn't counted as proof of the new code, and the
  rest of step 5 holds as written.

Each added passage stands once between its bounds. Nothing is written to the repo; no network; standard library only
(Python 3.9 and later). No model session is started.
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_run_plan_reads_rules_carried as R  # noqa: E402
import test_twice_as_fast as T  # noqa: E402

COPY_HEADING = "## When Your Dispatch Names a Copy"
NEXT_HEADING = "## What Makes a Good Test Here"


def halves(label, *sentences):
    return (T.TESTER, label, COPY_HEADING, NEXT_HEADING, sentences)


SECTIONS = (
    halves(
        "which half",
        "Your work then comes in two halves, and the dispatch says which one this is.",
        "**The first half, in the copy.** A builder is writing the code in the main tree while you write its tests "
        "in a copy of the tree that doesn't have it.",
    ),
    halves(
        "the first half stays in the copy",
        "- Work only in the copy. Start each Bash call with `cd '<the copy>' &&`, and give Read, Write and Edit "
        "paths inside it, apart from the report file your dispatch names, which is in the work directory. Don't "
        "read, run or write anything in the main tree. From the work directory, read the files your dispatch names "
        "and no other.",
    ),
    halves(
        "proving the copy",
        "- When the dispatch says to prove the copy, do that first. Run one existing test file there and see it "
        "pass, break the code it covers, in the copy, see it fail, and edit it back, under step 7's rules for a "
        "break and with its checksum.",
        "If it doesn't pass there, or still passes with the code broken, write no tests: report `BLOCKED`, with the "
        "line `Copy: not proven: <why>`.",
    ),
    halves(
        "writing the tests",
        "- Write step 4's tests, in the new files the dispatch names and nowhere else. Take each name, value and "
        "message from the brief. Where the brief leaves one out, say so in Concerns and don't guess it.",
    ),
    halves(
        "red in the copy",
        "- Run those files there, not the whole suite, and see each test fail because what the brief adds isn't "
        "there yet. A file that can't load, or a build that fails, for want of something the brief adds counts for "
        "each test in it. A slip of your own (a typo, a wrong path, a missing dependency) doesn't: fix it and run "
        "again.",
    ),
    halves(
        "a test that passes there",
        "A test that passes in the copy shows nothing about the new code.",
        "Take it out of its file and list it for the second half.",
    ),
    halves(
        "what waits for the second half",
        "- Change no other file apart from that report, and stage and commit nothing. Steps 3, 6, 7 and 8 belong to "
        "the second half, and so do the rules file's `Gate through the helper:` and `Break runs:` lines.",
    ),
    halves(
        "the first report",
        "- Report these in place of the list under What to Report Back, after the four opening lines: `Copy: proven: "
        "<test file>, <what you broke> -> <the failure>`, or `Copy: proven earlier in this run`; for each test, by "
        "its exact name, on a line of its own, `<test>: red in the copy: <the failure>`; where its expected value "
        "comes from; and what you leave for the second half.",
    ),
    halves(
        "the second half",
        "**The second half, in the main tree.** Your files are there now, beside the code. Work from step 3 as this "
        "file says. Every test from the first half is one you wrote: it gets its break in step 7 and its runs in "
        "step 8.",
        "Put right any the dispatch says misread the brief, and add, in your own files, the tests the diff shows "
        "are needed and the first half couldn't write.",
        "Add this half's report to the same file, under the heading `## Second half`, with its own four opening "
        "lines first under it. If another agent did the first half, take its report and its test files as your own "
        "work.",
    ),
    (T.ARCHITECT, "what a tester reads before the code", "### 2. Tasks", "### 3. Data / Schema Changes", (
        "- **What to do** — specific enough to execute without design decisions A tester may write from this text "
        "before the code exists: give each name, signature, message and exit code that a test would use",
    )),
    (T.ARCHITECT, "the In series line", "### 2. Tasks", "### 3. Data / Schema Changes", (
        "- **In series** — only when a tester can't write this task's tests in a copy of the tree while it is "
        "built: `<why>` (its tests go inside the source files, they share a port or a database, the code decides "
        "what there is to test). Leave the line out otherwise - **Needs** —",
    )),
)


def loop(label, start, end, *passages):
    return (T.SKILL, label, start, end, passages)


PAIR_SECTIONS = (
    loop(
        "make the copy", "### Step 2: Write the brief", "### Step 3: Dispatch the builder",
        "**Make the tester's copy.** A `contract` or `foundation` task has its tests written beside the build, by "
        "a tester in a copy of the tree that holds none of the builder's code. Pick the name of each new test file "
        "(one is usual) in the project's own pattern: no file has it, and no task's **Files** names it, so the "
        "builder keeps the test files the plan gives it. Then, "
        "before any dispatch: `<helper> copy N --work '<work dir>' -- <test files>`. It prints the copy's path and "
        "keeps the names. It refuses a tree that isn't at the task's base, a name that is taken, that the "
        "plan's **Files** names or that git ignores, a link out of the tree, and a submodule.",
        "The task runs in series, with no copy and the whole of step 5 after the build, when:",
        "- there is no helper, or `copy N` refused. A name it refuses (taken, planned, ignored) is not a reason for "
        "series: pick another name and run it once more; any other refusal, or a second one, is;",
        "- the plan's task has an **In series** line;",
        "- the project keeps its tests inside its source files;",
        "- the project has no passing test yet, or the task makes its test setup;",
        "- the tests use a port, a database or a fixed path that two runs at once would share;",
        "- the work directory is `.foundry-run/`, and the test runner or a linter in the gate reads hidden "
        "folders: it would read the copy's tests;",
        "- a copy came back `not proven` earlier in this run.",
        "When one of these shows only after the copy is made, `<helper> drop N` and go on in series.",
        "Log it under Decisions, once when it holds for the whole run: `- In series (Task N): <why>.` `- In series "
        "(Task N on): the copy was not proven: <why>.`",
    ),
    loop(
        "the pair", "### Step 3: Dispatch the builder", "**The recorder.**",
        "**The pair.** When the task has a copy, send two dispatches in one message. The builder's is the one "
        "above, with one line more: \"A tester is writing <test files> from the same brief, in a copy of the tree. "
        "Don't create those files, and stay out of the copy.\" The other goes to `the-foundry:test-engineer` and "
        "carries:",
        "- \"First half, in the copy at <path>. The code isn't there yet: write the tests the brief calls for, see "
        "each one fail, and report.\"",
        "- the names of its test files, the only ones it writes",
        "- the brief, the rules file, the rulings file path with the line above, and the plan's Testing Strategy "
        "section, by the plan's path inside the copy and its heading; when the plan file isn't in the copy, paste "
        "the section",
        "- your resolution of anything ambiguous, in the words the builder gets, and what a later task will add to "
        "what these tests read",
        "- \"Prove the copy first.\", with the run's first copy; after that, \"The copy was proven earlier in this "
        "run.\"",
        "- the report file, `<work dir>/task-N-tests.md`, and step 5's short reply",
        "Say nothing of the builder's code, or of the test files the builder writes or changes, to the tester. Keep "
        "both ids. Bring nothing into the main tree while either one is at work. `copy N` opens the recorder's `test-copy` step, and the bring or `drop N` closes "
        "it.",
    ),
    loop(
        "the spec check leaves step 4", "### Step 4: Package the diff", "### Step 5: Adversarial round",
        "When the task has a copy, this check goes out at step 7 instead, beside the gate: the tests were written "
        "from the brief, so they don't hang on it.",
    ),
    loop(
        "the second half", "### Step 5: Adversarial round", "**Check what the round touched.**",
        "**When the task has a copy, this step is the tester's second half.** With both reports in:",
        "1. Check the builder's claims first,",
        "2. Read the first half's report: open `<work dir>/task-N-tests.md` itself (the tester's short reply is not "
        "the report) and find the `red in the copy` line of each test before the package. `Copy: not proven` means `<helper> drop N`, a log line, and this round "
        "from its start, in series. Otherwise each test in its files has a line `<test>: red in the copy: <the "
        "failure>`, and the failure is that what the brief adds isn't there. A test with no such line, or one that "
        "failed for another reason, goes back once to be put right in the copy. A test sent back once and still "
        "without its line is left to the second half's break to prove, and the log says so. 3. Package the builder's diff "
        "(step 4) before the tester's files come over, so it holds none of them. Then `<helper> before N`, and "
        "bring the files: `<helper> copy N --bring`. It brings the named files, lists anything else new that it "
        "left, and refuses when a file of the base was changed in the copy, since the tests were then seen failing "
        "on another tree. A refusal goes back to the tester once; after that, drop the copy and run this round in "
        "series. Once they are over: `<helper> drop N`. 4. Run the brought tests in the main tree. One that fails "
        "is a bug or a misread, decided as below. Bugs go to step 6 now, so the breaks are made on the code that "
        "stays. After such a fix, run `<helper> before N` again: the fix is the builder's change, not the "
        "tester's. Misreads go into the next dispatch. 5. Resume the same tester: \"Second half, in the main "
        "tree.\" When it can't be resumed, dispatch a fresh one and add the first half's report and its test "
        "files. Its report goes under `## Second half` in the same file, below the first half's lines, which stay. "
        "Either way it gets what the dispatch below lists, and the files just brought don't count as a change to "
        "the tree when you give the baseline line.",
        "The rest of this step holds as written: what the report gives for each test, the comparison, and the "
        "break you repeat yourself.",
    ),
    loop(
        "the spec check's new place", "### Step 7: Run the gate", "**Run the task's real paths once the gate is green.**",
        "**The spec check, when the task had a copy.** Before you run the gate: when step 4 calls for a spec check, "
        "send it now, in the same message as the gate's command. Send it the package made in item 3 above, which holds none of the tester's files, and tell qa that "
        "the tests are in the tree and not in its package, in place of step 4's line that the tests come in step "
        "5, and that the gate is being run, so it doesn't run it. A package rebuilt after a fix round holds the "
        "tester's files too: say that instead. Gaps go to step 6; after that fix the package is rebuilt, the "
        "tester breaks again the tests that read the changed code, and the real paths and the gate run again. Step "
        "8 commits only with qa's report in and its gaps closed.",
    ),
    loop(
        "the one pair", "## 3. Shape rules", "- **Batch small same-shape work.**",
        "The one pair that goes out together is a task's builder and its tester, while the tester writes in its "
        "own copy (step 3). Two tasks are never built at once.",
    ),
    loop(
        "resume", "**Resuming.**", "- **The work directory holds a `held.md`:**",
        "- **`task-N-tests.md` holds a first half and no `## Second half`, or the work directory holds "
        "`copies/task-N`:** the tester went out beside the builder, and the second half is still owed, whatever "
        "the fix-round line says. Once neither is running: with the builder's report or the first half missing, "
        "`<helper> drop N`, and the task goes on in series. With both there and the tester's files not yet in the "
        "tree, carry on from item 1 of step 5's second half, the claim check, not from the bring; when the copy is "
        "gone and the files are not in the tree, the task goes on in series. With the files in the tree, `<helper> "
        "drop N` when the copy is still there, and carry on from item 4.",
    ),
    loop(
        "the red flag", "## Red flags", "| \"That qa finding is wrong",
        "| \"test-engineer and implement can run together to save time\" | Only as step 3's pair: one task, and "
        "the tester in its copy. One writer at a time in a tree. |",
    ),
)

SECTIONS += PAIR_SECTIONS


SECOND = "### Step 5: Adversarial round", "**Check what the round touched.**"
GATE = "### Step 7: Run the gate", "**Run the task's real paths once the gate is green.**"

# The final qa pass's ruling R8, one row per part.
R8_PARTS = {
    "a": loop(
        "the claims are checked first", *SECOND,
        "1. Check the builder's claims first, as \"Check the claims before anything leans on them\" says: open "
        "`<work dir>/task-N-report.md`, read its `Verified` line, run the check any unproven behaviour calls for, "
        "and log the `Claim` line or that every behaviour was run by a listed command. The tester's tests are not "
        "this check: they were written without the code. Nothing is packaged or brought before it. 2.",
    ),
    "b": loop(
        "the report itself is read", *SECOND,
        "2. Read the first half's report: open `<work dir>/task-N-tests.md` itself (the tester's short reply is not "
        "the report) and find the `red in the copy` line of each test before the package.",
        "A test sent back once and still without its line is left to the second half's break to prove, and the log "
        "says so.",
    ),
    "c": loop(
        "the spec check is ordered before the gate's command", "### Step 7: Run the gate", "Run it yourself and read",
        "Before you run the gate: when step 4 calls for a spec check, send it now, in the same message as the "
        "gate's command.",
        "Gaps go to step 6; after that fix the package is rebuilt, the tester breaks again the tests that read the "
        "changed code, and the real paths and the gate run again.",
    ),
    "d": loop(
        "the builder's test files are not named", "### Step 3: Dispatch the builder", "**The recorder.**",
        "Say nothing of the builder's code, or of the test files the builder writes or changes, to the tester.",
    ),
    "e": loop(
        "resume starts at the claim check", "**Resuming.**", "- **The work directory holds a `held.md`:**",
        "With both there and the tester's files not yet in the tree, carry on from item 1 of step 5's second half, "
        "the claim check, not from the bring; when the copy is gone and the files are not in the tree, the task goes "
        "on in series.",
    ),
    "f": loop(
        "a refused name is not series", "### Step 2: Write the brief", "### Step 3: Dispatch the builder",
        "- there is no helper, or `copy N` refused. A name it refuses (taken, planned, ignored) is not a reason for "
        "series: pick another name and run it once more; any other refusal, or a second one, is;",
    ),
}


class RulingR8TextTest(unittest.TestCase):
    def check(self, part):
        section = R8_PARTS[part]
        name, _, start, _, sentences = section
        base = texts()
        self.assertEqual(T.problems(base, (section,)), [])
        for sentence in sentences:
            with self.subTest(sentence=sentence):
                i = base[name].index(start)
                changed = dict(base)
                changed[name] = base[name][:i] + R.swap(base[name][i:], sentence, "")
                self.assertNotEqual(changed[name], base[name], "the mutation changed nothing")
                self.assertNotEqual(T.problems(changed, (section,)), [])

    def test_the_second_half_opens_with_the_claim_check(self):
        """AC-7"""
        self.check("a")

    def test_the_first_halfs_report_file_is_opened(self):
        """AC-6"""
        self.check("b")

    def test_the_spec_check_is_ordered_before_the_gate(self):
        """AC-6"""
        self.check("c")

    def test_the_tester_is_not_told_the_builders_test_files(self):
        """AC-6"""
        self.check("d")

    def test_resume_starts_the_second_half_at_the_claim_check(self):
        """AC-7"""
        self.check("e")

    def test_a_refused_name_gets_one_more_try(self):
        """AC-6"""
        self.check("f")


def texts():
    return {name: T.read(name) for name in (T.SKILL, T.TESTER, T.ARCHITECT)}


class TwoHalvesTextTest(unittest.TestCase):
    def test_the_real_files_hold_each_added_passage_once_in_its_section(self):
        """AC-6, AC-7"""
        self.assertEqual(T.problems(texts(), SECTIONS), [])

    def test_each_passage_taken_out_of_a_copy_is_noticed(self):
        """AC-6, AC-7"""
        base = texts()
        for name, label, start, _, sentences in SECTIONS:
            for sentence in sentences:
                with self.subTest(section=label, sentence=sentence):
                    text = base[name]
                    i = text.find(start)
                    self.assertGreaterEqual(i, 0, "the section is not there")
                    changed = dict(base)
                    changed[name] = text[:i] + R.swap(text[i:], sentence, "")
                    self.assertNotEqual(changed[name], text, "the mutation changed nothing")
                    self.assertNotEqual(T.problems(changed, SECTIONS), [])


ENTRY_HEADING = "### The tester writes beside the builder, in a copy of the tree"
PLAN = "docs/plans/2027-01-02-twice-as-fast-round-b.md"
NUMBER = r"\d+(?:\.\d+)*"


def entry():
    """The entry under its heading, whatever version heading stands above it; empty when it is not there."""
    found = re.search(r"(?ms)^%s\n.*?(?=^##|\Z)" % re.escape(ENTRY_HEADING), T.read("CHANGELOG.md"))
    return found.group(0) if found else ""


def fold(value):
    return " ".join(value.split())


class DocsTest(unittest.TestCase):
    def test_the_changelog_entry_names_what_changed(self):
        """Task 5's brief: the entry names run-plan, test-engineer, architect and the script."""
        body = entry()
        self.assertTrue(body, "the entry is not there")
        for name in ("`run-plan`", "`test-engineer`", "`architect`", "`skills/run-plan/scripts/foundry_run.py`"):
            with self.subTest(name=name):
                self.assertIn(name, body)

    def test_no_number_in_the_changelog_entry_is_missing_from_the_stop_b_lines(self):
        """Task 5's brief: the figures of the Stop B lines and nothing that isn't in them."""
        logged = "\n".join(line for line in T.read(PLAN).split("\n") if line.startswith("- Stop B"))
        self.assertIn("201.3", logged, "the Stop B lines were not read")
        self.assertTrue(entry(), "the entry is not there")
        self.assertEqual(sorted(set(re.findall(NUMBER, entry())) - set(re.findall(NUMBER, logged))), [])

    def test_the_changelog_entry_says_what_the_stop_table_said(self):
        """AC-12: the measured seconds, the result under 10%, what follows from it, and the cases under 4 of 4."""
        body = fold(entry())
        for phrase in (
            "198 (176.7 to 233.4)", "201.3 (187.8 to 207.7)", "under 10%", "round C is not started",
            "Whether the text stays is the owner's call.", "`run-plan-resume` 0 of 4",
            "`architect-splits-a-breaking-change` 2 of 4", "`architect-plan-format` 3 of 4",
            "`test-engineer-breaks-the-code` 2 of 4",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, body)

    def test_the_readme_and_privacy_say_what_the_helper_copies_and_writes(self):
        """Task 5's brief: the README bullet and PRIVACY's sentence on the helper."""
        readme = T.read("README.md")
        start = readme.index("- **Commands the skills give your session.**")
        bullet = fold(readme[start:readme.index("\n- **", start + 5)])
        self.assertIn("It also copies the files git lists into that work folder for the tester, and writes the "
                      "tester's new test files from there into your project.", bullet)
        self.assertIn("It copies the files git lists into the run's work folder for a tester, and writes the "
                      "tester's new test files into the project.", fold(T.read("PRIVACY.md")))

    def test_the_orchestrator_doc_says_the_pair_goes_out_together(self):
        """Task 5's brief: the sentence after the one on two file-writing agents."""
        self.assertIn("Never run two file-writing agents on the same branch at once. `run-plan` sends a task's "
                      "builder and tester out together, the tester in a copy of the tree, when it can make that copy.",
                      fold(T.read("docs/orchestrator.md")))


if __name__ == "__main__":
    unittest.main()
