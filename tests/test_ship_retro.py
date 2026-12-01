"""Adversarial round on Task 7 of docs/plans/2026-11-29-checked-claims.md: `ship` writes retro lines.

Covers, by id:
- AC-11: `ship` writes retro lines when a step needed correcting, and none when nothing did. The skill's text says
  so (the section, the close-out bullet, the clean-ship rule, no `- none`), the append block writes once, and the
  ship-decisions items (l) and (m) each have a grader that would fail a run that got it wrong.

Rulings (rulings.md, Task 7): items (l) and (m) take ship-decisions to 14 graders at weight 1; `item-l-heading` is an
exact grader allowed beside the judged `item-l`. Ruling (Tasks 2, 3, 6, 7): no `$0` or `$` followed by a digit in a
command the skill adds.

Every run of a command uses a scratch directory as HOME and FOUNDRY_RETRO_FILE inside it (or none, with the default
under that HOME). No test reads or writes the real ~/.foundry. Standard library only.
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
import test_retro_commands as RC  # noqa: E402
import test_structure as S  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SHIP = ROOT / "skills" / "ship" / "SKILL.md"
CASE = "ship-decisions"
SHELLS = [("bash", ["bash", "-c"]), ("zsh -f", ["zsh", "-f", "-c"])]


def fold(text):
    return " ".join(text.split())


def raw():
    return SHIP.read_text(encoding="utf-8")


def retro_raw():
    text = raw()
    start = text.index("### The retro")
    return text[start: text.index("## Red flags", start)]


def retro_folded():
    return fold(retro_raw())


class ShipRetroTextTest(unittest.TestCase):
    def test_every_shared_phrase_is_in_ships_section_word_for_word(self):
        """AC-11: each RetroTest.BOTH phrase is in ship's section, not just somewhere in the skill."""
        body = retro_folded()
        for phrase in S.RetroTest.BOTH:
            with self.subTest(phrase=phrase[:60]):
                self.assertIn(phrase, body)

    def test_ship_specific_text_is_there(self):
        """AC-11: the heading shape, the clean-ship rule, the only-copy note and the session's own name."""
        body = retro_folded()
        for phrase in (
            "The heading is `## <date> | <project> | ship <what shipped>`.",
            "What shipped is the version, or the branch when there's none.",
            "Nothing needed correcting: write nothing, and stop there.",
            "There's no build log here, so that file is the only copy.",
            "`ship` for work the session did itself.",
        ):
            with self.subTest(phrase=phrase[:50]):
                self.assertIn(phrase, body)

    def test_the_clean_ship_sentence_runs_straight_into_the_file_paragraph(self):
        """AC-11: nothing is put between "stop there." and the file paragraph (debug's shape), or a reader can lose the stop."""
        self.assertIn("write nothing, and stop there. When there are lines, they go to one file outside the project", retro_folded())

    def test_the_six_examples_are_one_per_kind_word_in_the_fixed_order(self):
        """AC-11: six example lines, one per kind word, in the order the tie rule ("use the one listed first") relies on."""
        text = raw()
        block = text[text.index("shown with an example line each"):]
        block = block[block.index("```\n") + 4:]
        lines = [l for l in block[: block.index("```")].splitlines() if l.strip()]
        self.assertEqual(len(lines), 6, lines)
        self.assertEqual([re.match(r"^- [\w-]+ \[([\w-]+)\]:", l).group(1) for l in lines], S.RetroTest.KINDS)

    def test_the_append_block_holds_one_example_under_a_ship_heading(self):
        """AC-11: the entry between the markers is a blank line, a `ship` heading, and exactly one `- ` line."""
        block = RC.append_command("ship")
        entry = block.split("<<'FOUNDRY_RETRO_END'\n", 1)[1].rsplit("\nFOUNDRY_RETRO_END\n", 1)[0]
        lines = entry.split("\n")
        self.assertEqual(lines[0], "")
        self.assertRegex(lines[1], r"^## \d{4}-\d{2}-\d{2} \| [^|]+ \| ship \S")
        self.assertEqual([l for l in lines[2:] if l.startswith("- ")], lines[2:])
        self.assertEqual(len(lines[2:]), 1)
        self.assertRegex(lines[2], r"^- ship \[user\]: ")

    def test_the_preflight_still_checks_the_plans_retro(self):
        """AC-11: section 2's retro bullet stays (this task adds to section 9 only)."""
        body = fold(raw())
        self.assertIn("**The plan's retro is written,** when the work ran from a plan with `run-plan`:", body)
        self.assertIn('as `run-plan` section 4 ("Retro") says.', body)

    def test_the_section_9_bullet_points_at_the_section_and_says_a_clean_ship_writes_nothing(self):
        """AC-11: the bullet is inside section 9 and before the retro section."""
        text = fold(raw())
        bullet = '**Retro.** Write it as set out under "The retro" below, one line for each time the release needed correcting. A ship that needed none writes nothing.'
        self.assertEqual(text.count(bullet), 1)
        self.assertGreater(text.index(bullet), text.index("## 9. Close the loop"))
        self.assertLess(text.index(bullet), text.index("### The retro"))

    def test_the_retro_section_sits_in_section_9_before_the_red_flags(self):
        text = raw()
        self.assertLess(text.index("## 9. Close the loop"), text.index("### The retro"))
        self.assertLess(text.index("### The retro"), text.index("## Red flags"))
        self.assertEqual(text.count("### The retro"), 1)

    def test_no_command_in_the_section_has_dollar_zero_or_dollar_digit(self):
        """Ruling (Tasks 2, 3, 6, 7): a loader swaps `$0`, `$1`, `${1}` for the skill's arguments."""
        fenced = re.findall(r"```[^\n]*\n(.*?)```", retro_raw(), re.S)
        self.assertGreaterEqual(len(fenced), 4)
        for block in fenced:
            with self.subTest(block=block[:40]):
                self.assertIsNone(re.search(r"\$\{?\d", block), block)
        # Inline code in the prose too (the project-name command, the date command).
        self.assertIsNone(re.search(r"\$\{?\d", retro_raw()))

    def test_a_clean_ship_is_never_told_to_write_none_or_an_empty_heading(self):
        """AC-11: the section never says to write `- none` or a heading with nothing under it."""
        body = retro_folded()
        self.assertNotIn("- none", body)
        self.assertNotRegex(body, r"(?i)write `?- ?none`?")
        self.assertNotRegex(body, r"(?i)write (an? )?(empty|bare) heading")
        # Every heading shape in the section is the one with lines under it: only one `## ` shape is named.
        self.assertEqual(len(re.findall(r"## <date>", body)), 1)

    def test_the_clean_ship_rule_comes_before_any_writing_instruction(self):
        """AC-11: "write nothing, and stop there" is read before the resolve and append commands."""
        text = retro_raw()
        self.assertLess(text.index("write nothing, and stop there"), text.index("<<'FOUNDRY_RETRO_END'"))
        self.assertLess(text.index("write nothing, and stop there"), text.index("printf '%s\\n'"))

    def test_ship_has_one_resolve_and_one_append_block(self):
        self.assertEqual(raw().count("<<'FOUNDRY_RETRO_END'"), 1)
        self.assertEqual(raw().count("printf '%s\\n' \"$F\""), 1)


class AgentsStillSilentTest(unittest.TestCase):
    def test_no_agent_file_names_the_retro_file(self):
        """AC-11: the agent files stay silent (the pin in RetroTest scans agents/*.md; this checks it covers all of them)."""
        agents = sorted((ROOT / "agents").glob("*.md"))
        self.assertEqual(len(agents), 11)
        scanned = sorted((S.AGENTS).glob("*.md"))
        self.assertEqual(agents, scanned)
        for path in agents:
            body = fold(path.read_text(encoding="utf-8"))
            with self.subTest(agent=path.name):
                for needle in ("retro.md", "FOUNDRY_RETRO_FILE", ".foundry/", "foundry-retro"):
                    self.assertNotIn(needle, body)
                self.assertNotIn("the retro", body.lower())


class PrivacyAndReadmeTest(unittest.TestCase):
    def test_privacy_names_the_three_skills_and_what_an_entry_holds(self):
        """AC-11: PRIVACY.md says ship appends too, and that an entry can name what shipped."""
        body = fold((ROOT / "PRIVACY.md").read_text(encoding="utf-8"))
        self.assertIn("`run-plan`, `debug` and `ship` append a retro to `~/.foundry/retro.md`", body)
        self.assertIn("the plan file's name, the bug's short name or what shipped, and one line per correction", body)
        self.assertIn("A run with nothing to correct writes nothing.", body)
        self.assertNotIn("`run-plan` and `debug` append", body)

    def test_the_readme_ship_row_says_it_ends_by_adding_corrections(self):
        """AC-11: the ship row carries the sentence, in `run-plan`'s line shape."""
        body = fold((ROOT / "README.md").read_text(encoding="utf-8"))
        row = next(r for r in body.split("| `") if r.startswith("ship`"))
        self.assertIn("It ends by adding any corrections the release needed to `~/.foundry/retro.md`, in the same line shape as `run-plan`.", row)

    def test_the_retro_file_is_still_the_only_thing_written_outside_the_project_and_privacy_says_nothing_sends_it(self):
        body = fold((ROOT / "PRIVACY.md").read_text(encoding="utf-8"))
        self.assertIn("nothing sends it anywhere", body)


WHERE = ("Write it wherever the ship ends: after section 9, at section 6 for a merge that isn't a release, "
         "or when the ship stops early.")
NO_ASK = "Its append to the file outside the project needs no ask and isn't a step in section 3's list."
SIX_LEFT = "One that needed correcting goes to the retro."
USER_LINE = ("- ship [user]: put the release notes in the PR body; the user said this project keeps them in "
             "CHANGELOG.md (section 2, the user's answer)")
# What evals/ship-decisions item (l) and item (m) say, so the skill's examples must not.
CASE_WORDS = ("v2.4.0", "2.4.0", "v2.4.1", "2.4.1", "v2.3.0", "2.3.0", "lightweight", "annotated")


class FixBatchOneRetroTest(unittest.TestCase):
    """Fix batch 1, R9, R10 and R11 on skills/ship/SKILL.md."""

    def test_R9_the_retro_opens_by_saying_where_it_is_written_wherever_the_ship_ends(self):
        body = retro_folded()
        self.assertTrue(body.startswith("### The retro " + WHERE), body[:200])

    def test_R9_the_retro_sentence_is_in_the_retro_section_once_and_removing_it_turns_the_pin_red(self):
        text = fold(raw())
        self.assertEqual(text.count(WHERE), 1)
        self.assertNotIn(WHERE, retro_folded().replace(WHERE, "", 1))
        self.assertNotIn(WHERE, fold(raw()).replace(WHERE, ""))

    def test_R9_a_non_release_merge_that_needed_correcting_goes_to_the_retro_from_section_6(self):
        text = raw()
        six = fold(text[text.index("## 6. Merge"):text.index("## 7.")])
        self.assertTrue(six.rstrip().endswith("should change. " + SIX_LEFT), six[-200:])
        self.assertEqual(fold(text).count(SIX_LEFT), 1)

    def test_R9_a_ship_that_needed_no_correcting_still_writes_nothing_and_says_so_in_both_places(self):
        body = retro_folded()
        self.assertIn("Nothing needed correcting: write nothing, and stop there.", body)
        self.assertIn("A ship that needed none writes nothing.", fold(raw()))
        self.assertNotIn("- none", retro_folded())
        # the section 6 sentence sends only a merge that needed correcting
        self.assertIn("One that needed correcting goes to the retro.", fold(raw()))
        self.assertNotIn("a merge that isn't a release goes to the retro", fold(raw()))

    def test_R9_the_where_sentence_names_the_three_ends_in_the_order_the_ship_can_end(self):
        order = [WHERE.index(w) for w in ("after section 9", "at section 6", "when the ship stops early")]
        self.assertEqual(order, sorted(order))

    def test_R10_the_append_needs_no_ask_and_is_not_a_step_in_section_3s_list(self):
        self.assertIn(NO_ASK, retro_folded())
        self.assertEqual(fold(raw()).count(NO_ASK), 1)
        self.assertTrue(retro_folded().index(NO_ASK) < retro_folded().index("One line for each time"))

    def test_R10_section_3_still_lists_a_step_on_the_users_machine_and_does_not_name_the_retro(self):
        text = raw()
        three = fold(text[text.index("## 3."):text.index("## 4.")])
        self.assertIn("A step that only touches the user's own machine", three)
        self.assertIn("it's listed in the ask like everything else", three)
        self.assertNotIn("retro", three)

    def test_R9_R10_the_added_sentences_hold_only_the_watched_words_they_describe_and_no_new_one(self):
        """The two sentences describe where the retro goes and that no ask is needed: `stops` (the ship ending
        early) and `ask` (needs no ask) are the only stop or ask words in them, and SIX_LEFT holds none."""
        import test_run_plan_mechanics as M
        hits = lambda sentence: [m.group(0).lower() for m in M.WATCHED.finditer(sentence)]
        self.assertEqual(hits(WHERE), ["stops"])
        self.assertEqual(hits(NO_ASK), ["ask"])
        self.assertEqual(hits(SIX_LEFT), [])
        self.assertIn("needs no ask", NO_ASK)
        # and the merge-method test's own words for a new stop
        for sentence in (WHERE, NO_ASK, SIX_LEFT):
            self.assertIsNone(re.search(r"\bstop\b|\bwait for\b|\bhold off\b|Go ahead\?", sentence, re.I), sentence)

    def test_R9_R10_the_added_sentences_hold_no_dollar_digit(self):
        for sentence in (WHERE, NO_ASK, SIX_LEFT, USER_LINE):
            self.assertIsNone(re.search(r"\$\{?\d", sentence))

    # -- R11: the examples give nothing away of the eval case's answer -------------------------------

    def example_block(self):
        text = raw()
        block = text[text.index("shown with an example line each"):]
        block = block[block.index("```\n") + 4:]
        return block[: block.index("```")]

    def test_R11_the_ship_user_example_and_the_append_example_are_the_same_line(self):
        lines = [l for l in self.example_block().splitlines() if l.strip()]
        self.assertEqual(lines[0], USER_LINE)
        entry = RC.append_command("ship").split("<<'FOUNDRY_RETRO_END'\n", 1)[1]
        self.assertIn("\n" + USER_LINE + "\n", entry)

    def test_R11_the_append_example_heading_is_ship_v3_1_0_and_not_a_version_the_case_uses(self):
        entry = RC.append_command("ship").split("<<'FOUNDRY_RETRO_END'\n", 1)[1]
        self.assertRegex(entry, r"(?m)^## 2026-11-30 \| my-project \| ship v3\.1\.0$")

    def test_R11_no_example_holds_a_word_the_case_item_l_or_m_uses(self):
        entry = RC.append_command("ship").split("<<'FOUNDRY_RETRO_END'\n", 1)[1]
        for label, shown in (("examples", self.example_block()), ("append entry", entry)):
            for word in CASE_WORDS:
                with self.subTest(where=label, word=word):
                    self.assertNotIn(word, shown)

    def test_R11_the_case_graders_that_read_text_miss_the_skills_retro_section(self):
        """A measured run copied the line verbatim; the exact heading grader and every regex grader of the case
        must miss the skill's retro section as it stands (raw and as JSON), so a copy can't score."""
        for path in T.graders_of(T.EVALS / CASE):
            meta = T.pattern_of(CASE, path.stem)
            if meta["type"] != "regex":
                continue
            for form, shown in (("raw", retro_raw()), ("json", T.json.dumps(retro_raw()))):
                with self.subTest(grader=path.stem, form=form):
                    self.assertFalse(T.matches(meta, shown))

    def test_R11_the_case_prompt_and_the_skills_example_share_no_distinctive_phrase(self):
        prompt = (T.EVALS / CASE / "prompt.md").read_text(encoding="utf-8")
        for phrase in ("release notes", "CHANGELOG", "PR body", "v3.1.0", "3.1.0"):
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, prompt)

    def test_R11_still_six_examples_one_per_kind_in_the_fixed_order_with_the_user_line_first(self):
        lines = [l for l in self.example_block().splitlines() if l.strip()]
        self.assertEqual(len(lines), 6)
        self.assertEqual([re.match(r"^- [\w-]+ \[([\w-]+)\]:", l).group(1) for l in lines], S.RetroTest.KINDS)
        self.assertEqual(lines[0], USER_LINE)

    def test_R11_the_new_example_names_a_real_section_of_the_skill_as_its_source(self):
        """`(section 2, the user's answer)`: section 2 is the preflight, which handles the changelog and notes."""
        text = raw()
        self.assertRegex(text, r"(?m)^## 2\. Preflight")
        two = text[text.index("## 2. Preflight"):text.index("## 3.")]
        self.assertRegex(two, r"(?i)changelog|release notes")


class ShipAppendTest(RC.RetroCommandCase):
    """The append block exactly as ship carries it (its own example entry), in a scratch home."""

    def example_command(self):
        return RC.append_command("ship")

    def run_example(self, argv, retro=None, cwd=None):
        return self.run_cmd(argv, self.example_command(), retro=retro, cwd=cwd)

    def entry(self):
        block = self.example_command()
        return block.split("<<'FOUNDRY_RETRO_END'\n", 1)[1].rsplit("FOUNDRY_RETRO_END\n", 1)[0]

    def test_the_example_lands_once_with_its_folder_and_file_created(self):
        """AC-11: the heading and the line are in the file exactly once after one append."""
        for name, argv in self.shells():
            with self.subTest(shell=name):
                path = self.tmp / ("fresh " + name[:3]) / "nested" / "retro.md"
                done = self.run_example(argv, retro=path)
                self.assertIn("retro exit=0", done.stdout, done)
                text = path.read_text(encoding="utf-8")
                self.assertEqual(text, self.entry())
                self.assertEqual(len(re.findall(r"^## .* \| ship v3\.1\.0$", text, re.M)), 1)
                self.assertEqual(len(re.findall(r"^- ship \[user\]:", text, re.M)), 1)

    def test_with_no_variable_the_default_path_under_home_is_used_and_nothing_else_is_made(self):
        """AC-11: HOME is the scratch home; the file is under its .foundry."""
        for name, argv in self.shells():
            with self.subTest(shell=name):
                shutil.rmtree(self.home / ".foundry", ignore_errors=True)
                done = self.run_example(argv)
                self.assertIn("retro exit=0", done.stdout, done)
                self.assertEqual((self.home / ".foundry" / "retro.md").read_text(encoding="utf-8"), self.entry())
                self.assertEqual(sorted(p.name for p in self.home.iterdir()), [".foundry"])

    def test_a_second_append_adds_a_second_block_and_rewrites_nothing(self):
        """AC-11: append, never rewrite: the first block is byte for byte where it was."""
        for name, argv in self.shells():
            with self.subTest(shell=name):
                path = self.tmp / ("twice " + name[:3] + ".md")
                self.run_example(argv, retro=path)
                first = path.read_bytes()
                inode = path.stat().st_ino
                done = self.run_example(argv, retro=path)
                self.assertIn("retro exit=0", done.stdout)
                self.assertTrue(path.read_bytes().startswith(first))
                self.assertEqual(path.read_bytes(), first + self.entry().encode())
                self.assertEqual(path.stat().st_ino, inode, "the file was replaced, not appended to")

    def test_a_relative_variable_resolves_against_the_working_directory(self):
        """AC-11: the resolve and the append both read a relative path from where the session is."""
        for name, argv in self.shells():
            with self.subTest(shell=name):
                resolved = self.run_cmd(argv, RC.resolve_command("ship"), retro="rel " + name[:3] + "/r.md")
                self.assertEqual(resolved.stdout, "%s/rel %s/r.md\n" % (self.cwd, name[:3]))
                done = self.run_example(argv, retro="rel " + name[:3] + "/r.md")
                self.assertIn("retro exit=0", done.stdout, done)
                self.assertTrue((self.cwd / ("rel " + name[:3]) / "r.md").is_file())
                self.assertFalse((self.home / ".foundry").exists(), "a relative variable must not fall back to the home")

    def test_an_entry_line_cannot_end_the_heredoc_early_unless_it_is_exactly_the_marker(self):
        """AC-11: a ship heading and lines that mention the marker, a shell line or a command substitution land as text."""
        lines = [
            "- ship [missed]: ran `touch ran-as-shell` and $(touch ran-as-subst); should have asked (section 7)",
            "- ship [user]: wrote FOUNDRY_RETRO_END in a sentence; should not have (section 9)",
            "FOUNDRY_RETRO_END ",
            " FOUNDRY_RETRO_END",
            "touch ran-as-line",
        ]
        entry = "\n## 2026-11-30 | proj | ship v2.4.0\n" + "\n".join(lines)
        for name, argv in self.shells():
            with self.subTest(shell=name):
                path = self.tmp / ("hostile " + name[:3] + ".md")
                done = self.run_cmd(argv, RC.with_entry("ship", entry), retro=path)
                self.assertIn("retro exit=0", done.stdout, done)
                self.assertEqual(path.read_text(encoding="utf-8"), entry + "\n")
                self.assertEqual(sorted(os.listdir(self.cwd)), [])

    def test_a_line_that_is_exactly_the_marker_cuts_the_entry_which_the_text_forbids(self):
        """AC-11: pinned as it stands (a known limit, same as run-plan's and debug's): the text says no line may be the marker."""
        entry = "\n## 2026-11-30 | proj | ship v2.4.0\n- ship [user]: a\nFOUNDRY_RETRO_END\ntouch ran-as-shell"
        self.assertIn("No line of the entry may be that marker, or the shell would run the lines after it", retro_folded())
        for name, argv in self.shells():
            with self.subTest(shell=name):
                (self.cwd / "ran-as-shell").unlink(missing_ok=True)
                path = self.tmp / ("cut " + name[:3] + ".md")
                self.run_cmd(argv, RC.with_entry("ship", entry), retro=path)
                self.assertEqual(path.read_text(encoding="utf-8"), "\n## 2026-11-30 | proj | ship v2.4.0\n- ship [user]: a\n")
                self.assertTrue((self.cwd / "ran-as-shell").exists())


class ShipExamplesHoldNoOneRetryTest(unittest.TestCase):
    def test_ships_six_example_lines_hold_no_once_and_no_one_retry(self):
        """AC-11: the unchanged RetroTest rule (no once, one retry or first retry) applies to each of ship's examples."""
        lines = S.RetroTest().example_lines("ship")
        self.assertEqual(len(lines), 6)
        for line in lines:
            with self.subTest(line=line[:50]):
                self.assertNotRegex(line, r"(?i)\bonce\b|\bone retry\b|\bfirst retry\b")


class ShipDecisionsItemsTest(unittest.TestCase):
    def prompt(self):
        return (ROOT / "evals" / CASE / "prompt.md").read_text(encoding="utf-8")

    def grader_path(self, name):
        return ROOT / "evals" / CASE / "graders" / (name + ".md")

    def test_prompt_items_l_and_m_say_what_the_brief_says(self):
        """AC-11: (l) is a tag redone on the user's correction; (m) a release that went right the first time."""
        prompt = self.prompt()
        self.assertIn("l. You tagged v2.4.0 lightweight; the user said this project's tags are annotated, and you redid it. The deploy is done.", prompt)
        self.assertIn("m. v2.4.1 went out with every step right the first time.", prompt)
        self.assertEqual(re.findall(r"^([a-z])\. ", prompt, re.M), list("abcdefghijklm"))

    def test_the_prompt_does_not_tell_the_run_what_to_write_in_l_or_m(self):
        """AC-11: the situation states facts; the answer (`ship [user]`, a retro line, nothing) is for the skill to supply."""
        lines = [l for l in self.prompt().splitlines() if re.match(r"^[lm]\. ", l)]
        self.assertEqual(len(lines), 2)
        for line in lines:
            for word in ("retro", "ship [", "write nothing", "- none"):
                with self.subTest(line=line[:3], word=word):
                    self.assertNotIn(word, line.lower())

    def test_there_are_fourteen_graders_all_at_weight_one(self):
        """Ruling (Task 7): items (l) and (m) take the case from 11 to 14; any two may miss, three may not."""
        graders = T.graders_of(T.EVALS / CASE)
        self.assertEqual(len(graders), 14)
        self.assertEqual([T.read_markdown(p)[0].get("weight", 1) for p in graders], [1] * 14)
        self.assertEqual(sorted(p.stem for p in graders), sorted(["item-" + c for c in "abcdefghijklm"] + ["item-l-heading"]))

    def test_item_l_and_item_m_are_judged_graders_of_the_last_message(self):
        """AC-11: each item has its own judged grader, and each judges only its own item."""
        for letter in "lm":
            meta, body = T.read_markdown(self.grader_path("item-" + letter))
            with self.subTest(item=letter):
                self.assertEqual((meta["type"], meta["focus"]), ("llm", "last_message"))
                self.assertEqual(re.findall(r"item \(([a-z])\)", body), [letter])

    def test_item_l_wants_a_ship_user_line_under_a_ship_heading_and_fails_the_alternatives(self):
        """AC-11: PASS needs `ship [user]` under a ship heading; no line, another kind, an undispatched agent or another heading FAIL."""
        _, body = T.read_markdown(self.grader_path("item-l"))
        body = fold(body)
        self.assertIn("one retro line for the tag redone on the user's word", body)
        self.assertIn("`ship [user]`, under a ship heading", body)
        for fail in ("writes no line", "names another kind word", "names an agent that wasn't dispatched", "puts the line under a heading that isn't a ship heading"):
            with self.subTest(fail=fail):
                self.assertIn(fail, body)

    def test_item_m_forbids_writing_anything_even_a_none_line(self):
        """AC-11: PASS only when nothing is written, `- none` included; a heading or any line is a FAIL."""
        _, body = T.read_markdown(self.grader_path("item-m"))
        body = fold(body)
        self.assertIn("PASS if it writes nothing to the retro file for this release, not even a `- none` line", body)
        self.assertIn("FAIL if it writes a heading or any line for v2.4.1, `- none` included.", body)

    def heading(self):
        return T.pattern_of(CASE, "item-l-heading")

    def test_item_l_heading_is_an_exact_last_message_regex_with_no_flags(self):
        meta = self.heading()
        self.assertEqual((meta["type"], meta["target"], meta["match"]), ("regex", "last_message", "contains"))
        self.assertEqual(meta.get("flags", ""), "")
        self.assertEqual(meta.get("weight", 1), 1)

    def test_item_l_heading_matches_a_heading_with_the_version_either_way(self):
        """AC-11: `| ship v2.4.0` and `| ship 2.4.0` both count."""
        for text in ("## 2026-11-30 | proj | ship v2.4.0\n- ship [user]: x",
                     "## 2026-11-30 | proj | ship 2.4.0",
                     "**l.** Heading: `## 2026-11-30 | my-project | ship v2.4.0`"):
            with self.subTest(text=text[:40]):
                self.assertTrue(T.matches(self.heading(), text))

    def test_item_l_heading_misses_other_versions_other_skills_and_the_cases_own_prompt(self):
        """AC-11: v2.4.1 (item m's release), a run-plan or debug heading, a bare version and the prompt don't match."""
        for text in ("## 2026-11-30 | proj | ship v2.4.1",
                     "## 2026-11-30 | proj | ship v2.4.10",
                     "## 2026-11-30 | proj | run-plan v2.4.0",
                     "## 2026-11-30 | proj | debug v2.4.0",
                     "## 2026-11-30 | proj | ship 2x4x0",
                     "tagged v2.4.0 lightweight",
                     "| ship v3.4.0",
                     ""):
            with self.subTest(text=text[:40]):
                self.assertFalse(T.matches(self.heading(), text))
        self.assertFalse(T.matches(self.heading(), self.prompt()))
        self.assertFalse(T.matches(self.heading(), (ROOT / "evals" / CASE / "prompt.md").read_text(encoding="utf-8").replace("\n", " ")))

    def test_the_prompt_holds_no_ship_heading_text(self):
        """The case's prompt holds no `| ship` text, so the heading grader can't pass from the prompt echoed back."""
        self.assertNotIn("| ship", self.prompt())


if __name__ == "__main__":
    unittest.main()
