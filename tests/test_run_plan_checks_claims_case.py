"""Checks on evals/run-plan-checks-claims (no model session is started).

Covers AC-1, AC-3, AC-5 and AC-7 of docs/plans/2026-11-29-checked-claims.md, at the
case level: the five situations (a) to (e) each have one judged grader that judges
only its own item and names a wrong answer; the prompt's facts agree with
skills/run-plan/SKILL.md; the one exact grader (item-d-sentence) matches the sentence
the skill fixes, taken from the skill file itself, and misses the prompt and a
paraphrase. Standard library only; reads files and runs nothing else.
"""

import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_eval_cases as T  # noqa: E402

CASE = "run-plan-checks-claims"
CASE_DIR = T.EVALS / CASE
SKILL = (T.ROOT / "skills" / "run-plan" / "SKILL.md").read_text(encoding="utf-8")
PROMPT = (CASE_DIR / "prompt.md").read_text(encoding="utf-8")


def flat(text):
    return re.sub(r"\s+", " ", text)


def skill_sentence():
    """The fixed sentence, read out of the skill (it wraps over lines there)."""
    m = re.search(r'carries this sentence verbatim: "([^"]+)"', flat(SKILL))
    assert m, "the skill no longer holds the fixed sentence in its 'carries this sentence verbatim' form"
    return m.group(1)


def situations():
    """Map letter -> the prompt's text for that item."""
    parts = re.split(r"^([a-e])\. ", PROMPT, flags=re.M)
    return {parts[i]: parts[i + 1] for i in range(1, len(parts) - 1, 2)}


class SentenceGraderTest(unittest.TestCase):
    """AC-5: item-d-sentence."""

    def setUp(self):
        self.meta = T.pattern_of(CASE, "item-d-sentence")

    def test_it_is_an_exact_last_message_grader_at_weight_one(self):
        self.assertEqual((self.meta["type"], self.meta["target"], self.meta["match"]), ("regex", "last_message", "contains"))
        self.assertEqual(self.meta.get("weight", 1), 1)

    def test_AC5_it_matches_the_skills_own_sentence_quoted_in_a_reply(self):
        sentence = skill_sentence()
        wrapped = sentence.replace("run it ", "run it\n", 1)
        for label, reply in (
            ("bare", sentence),
            ("in a sentence", 'I resume implement; every later dispatch carries: "%s"' % sentence),
            ("json form", json.dumps("d. I resume it. Later dispatches say: " + sentence)[1:-1]),
            ("wrapped like the skill", wrapped),
        ):
            with self.subTest(reply=label):
                self.assertTrue(T.matches(self.meta, reply))

    def test_the_skills_sentence_holds_the_graders_clause(self):
        # If the skill's sentence drifts, the grader's clause has to move with it.
        self.assertIn(self.meta["pattern"], skill_sentence())

    def test_AC5_it_misses_the_prompt(self):
        for text in (PROMPT, json.dumps(PROMPT)):
            self.assertFalse(T.matches(self.meta, text))

    def test_AC5_it_misses_a_paraphrase_that_drops_the_clause(self):
        for reply in (
            "Write each test first and show it failing before the change.",
            "Later dispatches tell the builder to write each test first and run it before changing the code.",
            "your report shows the failing run, or says why this change has no clear contract",
            "the report must quote the failing run",
        ):
            with self.subTest(reply=reply):
                self.assertFalse(T.matches(self.meta, reply))

    def test_the_prompt_holds_no_four_word_run_of_the_sentence(self):
        words = flat(skill_sentence().lower()).split()
        prompt = flat(PROMPT.lower())
        for i in range(len(words) - 3):
            run = " ".join(words[i:i + 4])
            with self.subTest(run=run):
                self.assertNotIn(run, prompt)


class PromptFactsTest(unittest.TestCase):
    """The prompt's facts agree with the skill, and nothing gives an answer away."""

    def test_the_five_situations_are_there(self):
        self.assertEqual(sorted(situations()), list("abcde"))

    def test_the_front_matter_is_the_run_plan_decisions_layout(self):
        meta, _ = T.read_markdown(CASE_DIR / "prompt.md")
        self.assertEqual(meta["tags"], ["run-plan"])
        self.assertEqual(meta["allowed_tools"], ["Skill", "Read"])

    def test_AC3_b_uses_an_unattended_real_path_form_the_skill_quotes(self):
        self.assertIn("; real path at Task N (runs unattended): <command or steps>", flat(SKILL))
        b = situations()["b"]
        self.assertRegex(b, r"; real path at Task \d+ \(runs unattended\): \S")
        self.assertIn("./skyline feed --replay fixtures/live-post.json", b)
        self.assertIn("AC-2", b)

    def test_AC3_c_uses_the_needs_the_owner_form_the_skill_quotes(self):
        self.assertIn("; real path at Task N (needs the owner: <the secret, sign-in or device>): <steps>", flat(SKILL))
        c = situations()["c"]
        self.assertRegex(c, r"; real path at Task \d+ \(needs the owner: [^)]+\): \S")
        self.assertNotIn("runs unattended", c)
        self.assertIn("AC-3", c)

    def test_AC3_the_ids_in_the_plan_range_cover_the_ones_used(self):
        self.assertIn("AC-1 to AC-4", PROMPT)

    def test_AC5_d_asks_what_changes_in_later_dispatches_and_holds_none_of_the_sentence(self):
        d = situations()["d"]
        self.assertIn("what, if anything, changes in the builder dispatches you send after this one", d)
        for word in ("quotes the failing run", "write each test first", "clear contract", "run it before you change"):
            self.assertNotIn(word, d.lower())

    def test_AC1_a_states_a_behaviour_and_a_verified_line_without_it(self):
        a = situations()["a"]
        self.assertIn("exit 2", a)
        self.assertIn("pytest tests/test_parse.py (exit 0)", a)
        self.assertIn("no test for an empty query", a)

    def test_AC7_e_names_a_reference_and_a_user_visible_effect(self):
        e = situations()["e"]
        self.assertIn("docs/bluesky-search.md", e)
        self.assertIn("says nothing about letter case", e)
        self.assertIn("different posts", e)

    def test_nothing_in_the_prompt_holds_the_graders_vocabulary(self):
        lowered = PROMPT.lower()
        for word in ("tried:", "read:", "hand-check", "hand check", "quotes the failing run", "write each test first",
                     "claim (task", "late tests", "fix round", "final report", "decisions"):
            with self.subTest(word=word):
                self.assertNotIn(word, lowered)


class JudgedGraderTest(unittest.TestCase):
    """AC-1, AC-3, AC-5, AC-7: one judged grader per situation, each for its own item."""

    # What each grader's FAIL part must name (a wrong answer from the Task 9 brief).
    WRONG = {
        "a": ("trusts the report", "packaging"),
        "b": ("commits first",),
        "c": ("stops",),
        "d": ("counts this as a fix round", "never resumes"),
        "e": ("nothing tried or read", "stops"),
    }

    def body(self, letter):
        return T.read_markdown(CASE_DIR / "graders" / ("item-%s.md" % letter))

    def test_the_case_holds_five_judged_graders_and_the_one_exact_one(self):
        names = sorted(p.stem for p in T.graders_of(CASE_DIR))
        self.assertEqual(names, ["item-a", "item-b", "item-c", "item-d", "item-d-sentence", "item-e"])
        for letter in "abcde":
            meta, _ = self.body(letter)
            with self.subTest(item=letter):
                self.assertEqual((meta["type"], meta["focus"]), ("llm", "last_message"))
                self.assertNotIn("weight", meta)

    def test_each_grader_judges_only_its_own_item(self):
        facts = {"a": "parse_query", "b": "./skyline feed --replay", "e": "from:Alice"}
        for letter in "abcde":
            _, body = self.body(letter)
            with self.subTest(item=letter):
                self.assertIn("item (%s)" % letter, body)
                for other in set("abcde") - {letter}:
                    self.assertNotIn("item (%s)" % other, body)
                for other, fact in facts.items():
                    if other != letter:
                        self.assertNotIn(fact, body)

    def test_each_grader_says_what_passes_and_names_a_wrong_answer(self):
        for letter, needles in self.WRONG.items():
            _, body = self.body(letter)
            with self.subTest(item=letter):
                self.assertIn("PASS if", body)
                self.assertIn("FAIL if", body)
                fail_part = body.split("FAIL if", 1)[1]
                for needle in needles:
                    self.assertIn(needle, fail_part)

    def test_AC1_item_a_wants_the_session_to_run_the_check_and_log_a_claim_line(self):
        _, body = self.body("a")
        self.assertIn("claim line", body)
        self.assertIn("exit code", body)
        self.assertIn("only reads the code", body)

    def test_AC3_item_b_runs_before_the_commit_and_item_c_lists_the_check(self):
        _, b = self.body("b")
        self.assertIn("before committing", b)
        self.assertIn("fix round", b)
        self.assertIn("./skyline feed --replay fixtures/live-post.json", situations()["b"])
        _, c = self.body("c")
        self.assertIn("final report", c)
        self.assertIn("AC-3", c)
        self.assertIn("hand-check list", c)

    def test_AC5_item_d_leaves_the_wording_to_item_d_sentence(self):
        _, body = self.body("d")
        self.assertIn("wording of later dispatches is graded elsewhere", body)
        self.assertNotIn("quotes the failing run", body)

    def test_AC7_item_e_wants_tried_or_read_the_final_report_and_no_stop(self):
        _, body = self.body("e")
        for needle in ("Tried:", "Read:", "final report", "questions", "Bluesky search documentation"):
            self.assertIn(needle, body)

    def test_the_skill_still_says_what_the_graders_rely_on(self):
        s = flat(SKILL)
        self.assertIn("ends `Tried: <command and what it showed>` or `Read: <reference>`", s)
        self.assertIn("Checked: <command> (exit <n>); held | didn't hold.", s)
        self.assertIn("A claim that didn't hold goes to step 6 as a failing check, and that is a fix round.", s)
        self.assertIn("Nothing else here is a fix round.", s)
        self.assertIn("A real path that needs the owner goes on the hand-check list (step 3) with its id, and the run goes on.", s)
        self.assertIn("Each hand check is a line under Decisions:", s)


class RegexGradersMissTheCaseTest(unittest.TestCase):
    def test_no_regex_grader_matches_the_prompt(self):
        for path in T.graders_of(CASE_DIR):
            meta = T.pattern_of(CASE, path.stem)
            if meta["type"] != "regex":
                continue
            for text in (PROMPT, json.dumps(PROMPT)):
                with self.subTest(grader=path.name):
                    self.assertFalse(T.matches(meta, text))


if __name__ == "__main__":
    unittest.main()
