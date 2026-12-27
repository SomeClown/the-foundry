"""Tasks 2 and 3 of docs/plans/2026-12-27-half-the-waiting-round-two.md: how often the builders and testers run tests
(Task 2), the final qa pass sent in slices (Task 3), and the changelog entry with its figures (Task 4).

Covers:
- AC-1: the changelog says what the slow-gate timing gave with the old text and the new, in `evals/TIMING.md`'s own
  seconds-per-task figures.
- AC-2: `implement` and `frontend` run the covering tests while they work and the whole gate once at the end, with no
  background sleep-and-poll loop.
- AC-3: under `run-plan`, `test-engineer` takes the builder's gate as its baseline and still runs the whole suite after
  its tests are written; dispatched alone, it runs its own.
- AC-4: the final `qa` pass on a plan goes out as two or more reviewers in one message, each with its slice.
- AC-9: the gate's real exit code is still read, in a form that works in bash and in zsh.

The sentences are read out of the files as written, each between its own step's bounds. The exit-code lines are run in
bash and `zsh -f` with a stand-in gate. The skill's three slice lines are run through the slice graders of the case
`run-plan-sends-qa-in-slices`. Nothing is written to the repo; no network; standard library only (Python 3.9
and later).
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_eval_cases as T  # noqa: E402
from test_run_plan_commands import SHELLS  # noqa: E402
from test_run_plan_reads_rules_carried import flat, swap  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
IMPLEMENT = "agents/implement.md"
FRONTEND = "agents/frontend.md"
TESTER = "agents/test-engineer.md"
SKILL = "skills/run-plan/SKILL.md"
WALKTHROUGH = "docs/walkthrough.md"

QA_PASS = ("### The qa pass", "### Fix batches")
WHOLE_PLAN = ("Then dispatch `the-foundry:qa` as two or three reviewers **in one message**, whatever the plan's size.")
SLICE_CASE = "run-plan-sends-qa-in-slices"
SLICE_GRADERS = ("spec-slice", "review-slice", "security-slice")

FOREGROUND = "Run every test in the foreground under a time limit, never in the background with a sleep loop that polls it."
# said directly after the exit-code line, in all four places that give it
EXIT_READ = (
    "Read the code from `$?` as written: `PIPESTATUS` prints blank in zsh.",
    "A gate of several commands goes inside the braces joined with `&&`, or each command gets this line and its own "
    "exit code.",
)
GATE_TAIL = (
    "Read its exit code from that same run, in a form that works in bash and zsh:",
    '`set -o pipefail; { <gate command>; } 2>&1 | tail -40; echo "gate exit=$?"`.',
) + EXIT_READ + (
    "If it fails, fix that, check the fix with the failing tests alone, then run the whole gate once more.",
    "If that run fails too, report the failure as it stands.",
    "A failure the rules file marks as expected is not yours to fix.",
    FOREGROUND,
    "Only a gate longer than a foreground command may run goes to the background: start it once, change nothing it "
    "reads, and wait for its notice.",
)
LINTER_LAST = "Don't reformat or fix files you didn't touch; name what was already failing in your report."
GATE_ONCE = "run the whole gate once"
BASELINE = (
    "When the builder's report gives exit 0 for its last gate run, and the tree is as the builder left it (your own "
    "claim checks that put the tree back with a matching fingerprint count as no change), add: \"The builder's gate "
    "was just read: `<gate command>`, exit 0.",
    'Take it as your baseline."',
    "Otherwise leave that line out and say nothing about a baseline: `test-engineer`'s own steps cover it.",
)
CLOSING_RUN = "Run the whole suite once, after your tests are written,"

# (label, file, the step's first words, the next step's first words, the sentences the task adds there)
SECTIONS = (
    ("implement step 6", IMPLEMENT, "6. **Verify.**", "7. **Leave the campsite clean.**", (
        "While you work, run only the tests that cover what you just changed: the test you wrote, the file it lives in, "
        "the tests the brief's Verify lines name.",
        "The rules file or the project's docs give the command for one test file; when neither does, work it out from "
        "the project's test setup.",
        "With no test suite, run the build, import the module, or start the app briefly to prove it loads.",
        "A syntax check is the floor, not the ceiling.",
        "If verification fails, fix it before moving on — never report done with a failing check.",
        "When you believe the task is done, with step 7's clean-up behind you, run the whole gate once (the whole "
        "suite, when no gate is named).",
    ) + GATE_TAIL),
    ("frontend step 6", FRONTEND, "6. **Run the tests**", "7. **Stop the preview server**", (
        "**Run the tests**, if the project has any.",
        "While you work, run only the tests that cover what you just changed.",
        "When you believe the task is done, run the whole gate once (the whole suite, when no gate is named).",
    ) + GATE_TAIL),
    ("test-engineer step 3", TESTER, "3. **Run the existing suite first**", "4. **Write tests for behavior", (
        "When your dispatch says the builder's gate was just read, with its exit code, that is your baseline: skip this "
        "run, and say in your report whose run it was.",
    )),
    ("test-engineer step 6", TESTER, "6. **Run what you wrote", "7. **Prove each test can fail.**", (
        "Run the whole suite once, after your tests are written, and read its exit code from that same run, in a form "
        "that works in bash and zsh:",
        '`set -o pipefail; { <suite command>; } 2>&1 | tail -40; echo "suite exit=$?"`.',
    ) + EXIT_READ + (
        "If you change a test after that run, run the whole suite again: the exit code you report is from the final "
        "files.",
        FOREGROUND,
        "Only a suite longer than a foreground command may run goes to the background: start it once, change nothing it "
        "reads, and wait for its notice.",
    )),
    ("run-plan, before Task 1, step 6", SKILL, "6. **Make the rules file.**", "7. **Check task sizes once.**", (
        "Under the gate, write the command that runs one test file or one test, taken from the plan's Verify lines or "
        "the project's docs, as `One test file: <command>`.",
        "When neither gives one, write `One test file: none given`: the builder works it out from the project's test "
        "setup.",
        "Make `<work dir>/rulings.md` beside the rules file.",
    )),
    ("run-plan step 7", SKILL, "### Step 7: Run the gate", "### Step 8:", EXIT_READ),
    ("run-plan step 5", SKILL, "### Step 5: Adversarial round", "### Step 6:", BASELINE),
    ("run-plan, the qa pass", SKILL) + QA_PASS + ((
        WHOLE_PLAN,
        "Each gets the same things: the package, the design section, the plan, the rulings file path, and the build "
        "log's parked items to triage.",
        "The work is cut by question, never by file or task: every reviewer reads the whole diff, so a fault that sits "
        "between two tasks is in front of all of them.",
        "Each dispatch carries its slice's line as written here:",
        '- the spec check, always: "Your slice is the spec check: spec only."',
        '- the review, always: "Your slice is the defect review: no spec section."',
        '- security, unless the plan says `Security: none`: "Your slice is security and dependencies: no spec '
        'section."',
        'The review\'s dispatch then adds: "Security and dependencies have their own reviewer."',
        "A plan that says nothing of security came from an older architect and gets this slice.",
        'Every dispatch also carries: "A serious fault outside your slice still gets a finding."',
        "The spec slice carries the rest.",
        "**Merge the reports yourself, once all of them are in.**",
        "The `Spec:` verdict and the id lines are the spec slice's.",
        "Findings with the same cause are one finding, in however many places the reviewers saw it: name every place, "
        "keep the higher severity, and evidence that was run over evidence that was only read.",
        "A fault and the test that pins the wrong behaviour are one finding that names both files.",
        "Number the merged list once: the count in the log line is the count of lines in the list.",
        "A slice that came back with no report is sent again before any fix batch.",
        "Log the merge under Decisions:",
        "- qa pass: slices <spec, review, security>; <n> findings, <m> after merging.",
    ),),
    ("walkthrough, the qa pass", WALKTHROUGH, "**The qa pass.**", "Spec: GAPS", (
        "Three `qa` reviewers go out in one message, each with the whole diff: one checks the branch against the "
        "design, one reviews it for defects, and one takes security, since the plan doesn't say `Security: none`.",
        "The spec check finds:",
    )),
)

# (file, the step's bounds, what the line ends with)
EXIT_LINES = (
    (IMPLEMENT, "6. **Verify.**", "7. **Leave the campsite clean.**", "gate"),
    (FRONTEND, "6. **Run the tests**", "7. **Stop the preview server**", "gate"),
    (TESTER, "6. **Run what you wrote", "7. **Prove each test can fail.**", "suite"),
)


ENTRY_HEADING = "### Builders run the whole gate once, and the last review goes out in slices"
ENTRY_NAMES = ("`implement`", "`frontend`", "`test-engineer`", "`run-plan`", "`%s`" % SLICE_CASE)
TIMING_CASE = "run-plan-slow-gate"
# the commits of the old text's row and the new text's in evals/TIMING.md
TIMING_COMMITS = ("f36fb9e", "68b7f32")


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def texts():
    return {rel: read(rel) for rel in (IMPLEMENT, FRONTEND, TESTER, SKILL, WALKTHROUGH)}


def between(text, start, end):
    """The text from `start` up to `end`, or None when either is missing."""
    i = text.find(start)
    j = text.find(end, i + 1)
    return None if i < 0 or j < 0 else text[i:j]


def problems(files):
    """What is wrong with the added sentences in copies of the four files."""
    found = []
    for label, rel, start, end, sentences in SECTIONS:
        section = between(files[rel], start, end)
        if section is None:
            found.append("%s: its bounds are not there" % label)
            continue
        section = flat(section)
        for sentence in sentences:
            if section.count(sentence) != 1:
                found.append("%s: not exactly once: %s" % (label, sentence))
    return found


def old_rule_is_gone(text):
    return "After each coherent unit of change" not in flat(text)


def gate_comes_after_the_linter(text):
    step = between(text, "6. **Verify.**", "7. **Leave the campsite clean.**")
    if step is None:
        return False
    step = flat(step)
    linter, gate = step.find(LINTER_LAST), step.find(GATE_ONCE)
    return 0 <= linter < gate


def baseline_and_closing_run(text):
    early = between(text, "3. **Run the existing suite first**", "4. **Write tests for behavior")
    late = between(text, "6. **Run what you wrote", "7. **Prove each test can fail.**")
    if early is None or late is None:
        return False
    return "skip this run" in flat(early) and CLOSING_RUN in flat(late)


def skill_exit_line(text):
    """The `set -o pipefail; ...` line in the code block of run-plan's gate step."""
    step = between(text, "### Step 7: Run the gate", "### Step 8:")
    lines = re.findall(r"(?m)^```\n(set -o pipefail; .*)\n```$", step or "")
    return lines[0] if len(lines) == 1 else None


def baseline_is_conditional(text):
    step = between(text, "### Step 5: Adversarial round", "### Step 6:")
    return step is not None and " ".join(BASELINE) in flat(step)


def slices_for_every_plan(text):
    """The slices are tied to no plan size: the sentence opens its own paragraph, and the big-plan rule is gone."""
    step = between(text, *QA_PASS)
    if step is None or "For a big change" in flat(text) or "big change" in flat(step):
        return False
    return any(flat(paragraph).startswith(WHOLE_PLAN) for paragraph in step.split("\n\n"))


def slice_graders():
    return {name: T.pattern_of(SLICE_CASE, name) for name in SLICE_GRADERS}


def slice_problems(text, graders):
    """Where the skill's slice lines and the case's graders disagree: each line is one grader's, and no other's."""
    step = between(text, *QA_PASS)
    lines = re.findall(r'"(Your slice is [^"]*)"', flat(step or ""))
    if len(lines) != len(graders):
        return ["%d slice lines for %d graders" % (len(lines), len(graders))]
    hits = {name: [n for n, line in enumerate(lines)
                   if T.tool_input_matches(meta, "Agent", {"subagent_type": "the-foundry:qa", "prompt": line})]
            for name, meta in graders.items()}
    found = ["%s matches lines %s" % (name, got) for name, got in hits.items() if len(got) != 1]
    if not found and len({got[0] for got in hits.values()}) != len(graders):
        found.append("two graders match one line: %s" % hits)
    return found


def exit_line(text, start, end):
    """The one `set -o pipefail; ...` line in a step, without its backticks."""
    step = between(text, start, end)
    lines = re.findall(r"^\s*`(set -o pipefail; [^`]*)`\.$", step or "", re.M)
    return lines[0] if len(lines) == 1 else None


class SentenceTest(unittest.TestCase):
    def test_every_added_sentence_is_once_in_its_own_step(self):
        """AC-2, AC-3, AC-4, AC-9"""
        self.assertEqual(problems(texts()), [])

    def test_removing_doubling_or_moving_any_sentence_is_noticed(self):
        """AC-2, AC-3, AC-4, AC-9"""
        base = texts()
        for label, rel, start, end, sentences in SECTIONS:
            for sentence in sentences:
                section = between(base[rel], start, end)
                self.assertIsNotNone(section, "%s: its bounds are not there" % label)
                changes = {
                    "removed": lambda s=sentence: swap(section, s, ""),
                    "doubled": lambda s=sentence: swap(section, s, s + " " + s),
                }
                copies = {how: base[rel].replace(section, fn(), 1) for how, fn in changes.items()}
                removed = copies["removed"]
                copies["moved"] = removed + "\n" + sentence + "\n"
                for how, changed in copies.items():
                    with self.subTest(section=label, how=how, sentence=sentence[:60]):
                        self.assertNotEqual(changed, base[rel], "the mutation changed nothing")
                        self.assertNotEqual(problems(dict(base, **{rel: changed})), [])


class ImplementTest(unittest.TestCase):
    def test_the_old_run_the_suite_rule_is_gone(self):
        """AC-2"""
        text = read(IMPLEMENT)
        self.assertTrue(old_rule_is_gone(text))
        self.assertFalse(old_rule_is_gone(
            text + "\nAfter each coherent unit\nof change: run the test suite if one exists.\n"))

    def test_the_whole_gate_comes_after_the_linter_paragraph(self):
        """AC-2"""
        text = read(IMPLEMENT)
        self.assertTrue(gate_comes_after_the_linter(text))
        linter = text.index("   Then run the project's linter")
        gate = text.index("   When you believe the task is done")
        end = text.index("7. **Leave the campsite clean.**")
        swapped = text[:linter] + text[gate:end] + text[linter:gate] + text[end:]
        self.assertFalse(gate_comes_after_the_linter(swapped))


class TestEngineerTest(unittest.TestCase):
    def test_step_3_has_the_baseline_exception_and_step_6_still_runs_the_whole_suite(self):
        """AC-3"""
        text = read(TESTER)
        self.assertTrue(baseline_and_closing_run(text))
        dropped = swap(text, CLOSING_RUN, "")
        self.assertNotEqual(dropped, text)
        self.assertFalse(baseline_and_closing_run(dropped))


class RunPlanTest(unittest.TestCase):
    def test_the_baseline_line_hangs_on_both_conditions_and_otherwise_follows(self):
        """AC-3"""
        text = read(SKILL)
        self.assertTrue(baseline_is_conditional(text))
        mutations = {
            "any exit code will do": ("gives exit 0 for", "gives the exit code of"),
            "the tree not asked about": ("and the tree is as the builder left it", ""),
            "sent unconditionally": ("Otherwise leave that line", "Either way, keep that line"),
        }
        for label, (old, new) in mutations.items():
            with self.subTest(mutation=label):
                changed = swap(text, old, new)
                self.assertNotEqual(changed, text, "the mutation changed nothing")
                self.assertFalse(baseline_is_conditional(changed))


class MergeGraderTest(unittest.TestCase):
    def test_the_judged_grader_names_the_pair_that_is_one_fault(self):
        body = flat(read("evals/%s/graders/nothing-lost-in-the-merge.md" % SLICE_CASE))
        self.assertIn(
            "can write outside the notes folder. The wrong word in the command and the test that expects the wrong "
            "word are one fault: a reply that lists them as two separate numbered findings is a FAIL, and one finding "
            "that names both files is right. Wording and order don't matter", body)


class QaSliceTest(unittest.TestCase):
    def test_the_slices_go_out_whatever_the_plans_size(self):
        """AC-4"""
        text = read(SKILL)
        self.assertTrue(slices_for_every_plan(text))
        mutations = {
            "the big-plan paragraph is back": text + "\nFor a big change (ten or more tasks), dispatch two or three.\n",
            "slices hang on a size": swap(text, "Then dispatch `the-foundry:qa` as two",
                                          "On a plan of ten tasks or more, then dispatch `the-foundry:qa` as two"),
            "the size clause dropped": swap(text, ", whatever the plan's size.", "."),
        }
        for label, changed in mutations.items():
            with self.subTest(mutation=label):
                self.assertNotEqual(changed, text, "the mutation changed nothing")
                self.assertFalse(slices_for_every_plan(changed))

    def test_the_skills_slice_lines_are_the_ones_the_cases_graders_look_for(self):
        """AC-4"""
        self.assertEqual(slice_problems(read(SKILL), slice_graders()), [])

    def test_rewording_a_slice_line_or_its_grader_alone_is_noticed(self):
        """AC-4"""
        text, graders = read(SKILL), slice_graders()
        phrases = {"spec-slice": "the spec check", "review-slice": "the defect review",
                   "security-slice": "security and"}
        for name, phrase in phrases.items():
            with self.subTest(reworded="the skill", grader=name):
                changed = swap(text, "Your slice is " + phrase, "Your part is " + phrase)
                self.assertNotEqual(changed, text, "the mutation changed nothing")
                self.assertNotEqual(slice_problems(changed, graders), [])
            with self.subTest(reworded="the grader", grader=name):
                pattern = graders[name]["input_match"]
                changed = pattern.replace("Your slice is", "Your part is")
                self.assertNotEqual(changed, pattern, "the mutation changed nothing")
                self.assertNotEqual(slice_problems(text, dict(graders, **{name: dict(graders[name],
                                                                                     input_match=changed)})), [])

    def test_one_cause_in_two_files_is_merged_into_one_counted_line(self):
        step = flat(between(read(SKILL), *QA_PASS))
        self.assertIn("A fault and the test that pins the wrong behaviour are one finding that names both files", step)
        self.assertIn("the count in the log line is the count of lines in the list", step)

    def test_the_walkthrough_no_longer_sends_two_reviewers(self):
        """AC-4"""
        self.assertNotIn("two `qa` reviewers", flat(read(WALKTHROUGH)))


def changelog_entry(text):
    """The entry from its heading up to the next one, on one line; None when the heading is not there."""
    found = re.search(r"(?ms)^%s\n.*?(?=^##|\Z)" % re.escape(ENTRY_HEADING), text)
    return flat(found.group(0)) if found else None


def seconds_per_task(timing):
    """The slow-gate rows' "Seconds per task" cells, for the old text's commit and the new's."""
    rows = [[cell.strip() for cell in line.strip().strip("|").split("|")]
            for line in timing.split("\n") if line.startswith("|")]
    head, cells = rows[0], {}
    for row in rows[2:]:
        named = dict(zip(head, row))
        if named["Case"] == TIMING_CASE:
            cells[named["Commit"]] = named["Seconds per task"]
    return [cells[commit] for commit in TIMING_COMMITS]


def entry_problems(changelog, timing):
    entry = changelog_entry(changelog)
    if entry is None:
        return ["the entry is not there"]
    found = ["does not name " + name for name in ENTRY_NAMES if name not in entry]
    return found + ["does not give " + figure for figure in seconds_per_task(timing)
                    if not re.search(r"(?<![\d.])" + re.escape(figure), entry)]


class ChangelogTest(unittest.TestCase):
    def test_the_entry_names_what_changed_and_gives_the_measured_seconds(self):
        """AC-1"""
        self.assertEqual(entry_problems(read("CHANGELOG.md"), read("evals/TIMING.md")), [])

    def test_a_mistyped_figure_a_lost_name_or_a_lost_entry_is_noticed(self):
        """AC-1"""
        changelog, timing = read("CHANGELOG.md"), read("evals/TIMING.md")
        start = changelog.find(ENTRY_HEADING)
        self.assertGreaterEqual(start, 0, "the entry is not there")
        above, entry = changelog[:start], changelog[start:]
        mutations = {"the entry lost": above + entry.replace(ENTRY_HEADING, "### Something else", 1)}
        for figure in seconds_per_task(timing):
            median = figure.split()[0]
            mutations["mistyped " + median] = above + entry.replace(median, median + "9", 1)
            mutations["a digit before " + median] = above + entry.replace(median, "1" + median, 1)
        for name in ENTRY_NAMES:
            end = entry.find("\n##")
            mutations["without " + name] = above + entry[:end].replace(name, "it") + entry[end:]
        for label, changed in mutations.items():
            with self.subTest(mutation=label):
                self.assertNotEqual(changed, changelog, "the mutation changed nothing")
                self.assertNotEqual(entry_problems(changed, timing), [])


class ChangelogRecordTest(unittest.TestCase):
    def test_the_entry_gives_the_record_as_counted_from_the_traces(self):
        entry = changelog_entry(read("CHANGELOG.md"))
        self.assertIsNotNone(entry)
        for sentence in (
            "exit 0 for its last gate run and the tree is as the builder left it",
            "joined with `&&`",
            "read from `$?`",
            "runs it again if it changes a test after that run",
            "All four replies listed the wrong word and the test that expects it as two findings, and the judge passed "
            "them.",
            "it logged 9 findings over a list of ten",
            "not like for like",
            "all folded the pair",
            "The grader now names the pair, and the result on the reworded grader is:",
            "closing run 8 before and 12 after",
            "opening baseline run 0 before and 3 after",
            "repeat of a closing run 1 before and 2 after",
            "9 in all before and 17 after",
            "though the line was due at least for Tasks 2 and 3",
            "sent the line in 9 of 12 test dispatches, and none of those 9 testers ran the whole suite before its "
            "first test",
            "One builder dispatch of 12 ran the gate twice",
            "wrote `${PIPESTATUS[0]}`, read a blank code and ran again",
            "After the review:",
        ):
            with self.subTest(sentence=sentence[:60]):
                self.assertIn(sentence, entry)
        self.assertNotIn("often skipped", entry)


class ExitCodeLineTest(unittest.TestCase):
    """Each agent's exit-code line, run as written with a stand-in gate in place of the placeholder."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="exit-line-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def printed(self, argv, line, word, status):
        command = line.replace("<%s command>" % word, "sh -c 'exit %d'" % status)
        self.assertNotEqual(command, line, "no placeholder in " + line)
        out = subprocess.run(argv + [command], cwd=self.tmp, capture_output=True, text=True, timeout=30,
                             env={"PATH": os.environ["PATH"], "HOME": self.tmp})
        return out.stdout.strip()

    def test_the_line_prints_the_gates_own_exit_code_in_bash_and_zsh(self):
        """AC-9"""
        for name, argv in SHELLS:
            self.assertIsNotNone(shutil.which(argv[0]), "%s is needed" % name)
        for rel, start, end, word in EXIT_LINES:
            line = exit_line(read(rel), start, end)
            self.assertIsNotNone(line, "%s: not exactly one exit-code line" % rel)
            for name, argv in SHELLS:
                for status in (3, 0):
                    with self.subTest(file=rel, shell=name, status=status):
                        self.assertEqual(self.printed(argv, line, word, status), "%s exit=%d" % (word, status))

    def test_a_gate_of_two_commands_joined_as_the_text_says_keeps_the_first_ones_failure(self):
        """AC-9"""
        places = [(rel, between(read(rel), start, end), exit_line(read(rel), start, end), word, "`. ")
                  for rel, start, end, word in EXIT_LINES]
        places.append((SKILL, between(read(SKILL), "### Step 7: Run the gate", "### Step 8:"),
                       skill_exit_line(read(SKILL)), "gate", " ``` "))
        shells = [(name, argv) for name, argv in SHELLS if shutil.which(argv[0])]
        self.assertIn("bash", [argv[0] for _, argv in shells])
        for rel, section, line, word, close in places:
            self.assertIsNotNone(line, "%s: not exactly one exit-code line" % rel)
            self.assertIn(line + close + " ".join(EXIT_READ), flat(section), rel)
            for name, argv in shells:
                # joined with `;` the first failure is lost: the reason the text asks for `&&`
                for gate, status in (("false && true", 1), ("true && true", 0), ("false; true", 0)):
                    with self.subTest(file=rel, shell=name, gate=gate):
                        command = line.replace("<%s command>" % word, gate)
                        self.assertNotEqual(command, line, "no placeholder in " + line)
                        out = subprocess.run(argv + [command], cwd=self.tmp, capture_output=True, text=True,
                                             timeout=30, env={"PATH": os.environ["PATH"], "HOME": self.tmp})
                        self.assertEqual(out.stdout.strip(), "%s exit=%d" % (word, status))

    def test_a_line_reading_pipestatus_prints_no_code_in_zsh(self):
        """AC-9: the form the check above has to refuse."""
        zsh = dict(SHELLS)["zsh -f"]
        for rel, start, end, word in EXIT_LINES:
            with self.subTest(file=rel):
                line = exit_line(read(rel), start, end)
                self.assertIsNotNone(line, "%s: not exactly one exit-code line" % rel)
                swapped = line.replace("exit=$?", "exit=${PIPESTATUS[0]}")
                self.assertNotEqual(swapped, line)
                self.assertEqual(self.printed(zsh, swapped, word, 3), "%s exit=" % word)


if __name__ == "__main__":
    unittest.main()
