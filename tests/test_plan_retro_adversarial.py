"""Adversarial round on Task 3 of the known-slips batch (AC-6): the plan-Retro rule in tests/test_plan_retro.py.

Covers, by id:
- AC-6: `ship`'s preflight checks a plan's Retro, `run-plan`'s report ties numbers and causes to this session's
  reads, and this repo's gate fails on a finished plan with no Retro.

A plain assertion states what the rule should do; if it fails, the failure is a gap to report. A test whose name
says "today" pins what the code does now, a decision rather than a claim of correctness.

Hermetic: reads `docs/plans/*.md` and two skill files, writes nothing. Standard library only; Python 3.9 and later.
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_plan_retro as P  # noqa: E402

OLD, NEW = P.OLD, P.NEW


def plan(retro="### Retro\n\n- none\n", build="## Build log"):
    return "# Plan\n\n## 1. Goal\n\ntext\n\n%s\n\n### Progress\n\n- done\n\n%s" % (build, retro)


class RealTreeAttackTest(unittest.TestCase):
    def test_every_real_plan_has_a_name_the_rule_reads(self):
        """AC-6: a plan in docs/plans whose name the pattern doesn't match is skipped without a word."""
        names = [name for name in P.real_plans()]
        self.assertTrue(names)
        self.assertEqual([n for n in names if not P.NAME.match(n)], [])

    def test_the_rule_is_not_vacuous_on_the_real_tree(self):
        """AC-6: some real plans are checked, and each of those has its Retro."""
        plans = P.real_plans()
        checked = [n for n, t in plans.items() if P.NAME.match(n) and P.NAME.match(n).group(1) >= P.FIRST_DATE
                   and "## Build log" in P.outside_fences(t)]
        self.assertGreaterEqual(len(checked), 5)

    def test_no_real_plan_uses_crlf_line_endings(self):
        """AC-6: the rule's exact-line matches would miss a heading that ends in a carriage return."""
        self.assertEqual([n for n, t in P.real_plans().items() if "\r" in t], [])

    def test_a_new_plan_with_a_build_log_and_no_retro_added_to_the_real_tree_is_found(self):
        """AC-6: the real plans plus an older-dated finished plan without a Retro fail the rule."""
        plans = dict(P.real_plans())
        plans["2026-11-24-finished-without-retro.md"] = plan("")
        self.assertEqual([p.split(" ")[0] for p in P.problems(plans)], ["2026-11-24-finished-without-retro.md"])


class ProblemsAttackTest(unittest.TestCase):
    def test_crlf_line_endings_hold_and_fail_the_same_as_lf(self):
        """AC-6."""
        crlf = lambda text: text.replace("\n", "\r\n")
        self.assertEqual(P.problems({OLD: crlf(plan()), NEW: crlf(plan(""))}), [])
        self.assertEqual(len(P.problems({OLD: crlf(plan("")), NEW: crlf(plan(""))})), 1)
        self.assertEqual(len(P.problems({OLD: crlf(plan("### Retro\n\n### Parked\n\n- x\n")), NEW: plan("")})), 1)

    def test_a_retro_whose_only_line_is_the_next_sections_heading_fails(self):
        """AC-6."""
        for retro in ("### Retro\n### Parked\n- x\n", "### Retro\n## Next\n- x\n", "### Retro\n#### Detail\n- x\n"):
            with self.subTest(retro=retro):
                self.assertEqual(len(P.problems({OLD: plan(retro), NEW: plan("")})), 1)

    def test_a_retro_with_only_prose_or_a_non_dash_list_fails(self):
        """AC-6: the rule's own wording is a line starting with a dash and a space."""
        for retro in ("### Retro\n\nit went well\n", "### Retro\n\n* none\n", "### Retro\n\n1. none\n", "### Retro\n\n-none\n",
                      "### Retro\n\n-\n", "### Retro\n\n  - none\n", "### Retro\n\n> - none\n"):
            with self.subTest(retro=retro):
                self.assertEqual(len(P.problems({OLD: plan(retro), NEW: plan("")})), 1)

    def test_a_retro_heading_with_other_words_or_a_lower_level_fails(self):
        """AC-6: the heading is exactly `### Retro`."""
        for retro in ("### Retro \n\n- none\n", "### retro\n\n- none\n", "## Retro\n\n- none\n", "#### Retro\n\n- none\n",
                      "### Retro and notes\n\n- none\n", "  ### Retro\n\n- none\n"):
            with self.subTest(retro=retro):
                self.assertEqual(len(P.problems({OLD: plan(retro), NEW: plan("")})), 1)

    def test_a_retro_with_its_bullet_on_the_last_line_without_a_newline_holds(self):
        """AC-6."""
        self.assertEqual(P.problems({OLD: plan("### Retro\n\n- none"), NEW: plan("")}), [])

    def test_a_retro_after_the_build_log_in_a_later_section_holds(self):
        """AC-6: the rule asks for the heading after `## Build log`, not directly under it."""
        text = plan("### Parked\n\n- x\n\n## Appendix\n\n### Retro\n\n- none\n")
        self.assertEqual(P.problems({OLD: text, NEW: plan("")}), [])

    def test_a_retro_in_a_fence_with_a_real_empty_retro_after_it_fails(self):
        """AC-6: the fenced one doesn't count, and the real one is empty."""
        text = plan("```\n### Retro\n\n- none\n```\n\n### Retro\n\n")
        self.assertEqual(len(P.problems({OLD: text, NEW: plan("")})), 1)

    def test_a_dash_line_inside_a_fence_under_the_retro_does_not_count(self):
        """AC-6."""
        text = plan("### Retro\n\n```\n- none\n```\n")
        self.assertEqual(len(P.problems({OLD: text, NEW: plan("")})), 1)

    def test_a_build_log_heading_inside_a_fence_is_not_a_build_log(self):
        """AC-6: a plan that only quotes the heading in a fence isn't a finished plan."""
        text = "# Plan\n\n```\n## Build log\n```\n"
        self.assertEqual(P.problems({OLD: text, NEW: plan("")}), [])

    def test_the_boundary_date_is_checked(self):
        """AC-6: a plan dated 2026-11-23 is the first one the rule reads."""
        found = P.problems({"2026-11-23-first.md": plan(""), NEW: plan("")})
        self.assertEqual(len(found), 1)
        self.assertIn("2026-11-23-first.md", found[0])

    def test_two_checked_plans_that_both_lack_a_retro_are_both_named(self):
        """AC-6."""
        found = P.problems({OLD: plan(""), "2026-11-25-mid.md": plan(""), NEW: plan("")})
        self.assertEqual(len(found), 2)

    def test_a_retro_before_the_build_log_plus_one_after_holds(self):
        """AC-6: the one after the log is the one the rule reads."""
        text = "# Plan\n\n### Retro\n\n- before\n\n" + plan()
        self.assertEqual(P.problems({OLD: text, NEW: plan("")}), [])

    def test_a_far_future_date_on_a_finished_plan_moves_the_skip_and_names_the_run_in_progress(self):
        """AC-6: the typo is loud, not quiet: the plan really in progress is now checked."""
        found = P.problems({OLD: plan(), NEW: plan(""), "2026-12-24-typo.md": plan("")})
        self.assertEqual(len(found), 1)
        self.assertIn(NEW, found[0])

    # Accepted limits, today's behaviour. Each is a way a finished plan escapes without a word; the rule's text
    # (the brief's) says the heading is exactly `## Build log`, the name is a date and a slug, and the newest
    # date among the checked plans is the run in progress.

    def test_today_two_plans_on_the_newest_date_are_both_skipped(self):
        self.assertEqual(P.problems({OLD: plan(), "2026-11-28-a.md": plan(""), "2026-11-28-b.md": plan("")}), [])

    def test_today_a_newer_plan_without_a_build_log_does_not_make_the_run_in_progress_checked(self):
        """The newest date is taken among plans with a build log, so a plan just written (no log yet) leaves the
        previous finished plan skipped as 'the run in progress'."""
        self.assertEqual(P.problems({OLD: plan(), NEW: plan(""), "2026-11-29-next.md": "# Plan\n\n## 1. Goal\n"}), [])

    def test_today_a_build_log_heading_with_a_trailing_space_or_more_words_hides_the_plan(self):
        for heading in ("## Build log ", "## Build log and notes", "## Build Log", "##  Build log", "# Build log", "### Build log"):
            with self.subTest(heading=heading):
                self.assertEqual(P.problems({OLD: plan("", build=heading), NEW: plan("")}), [])

    def test_today_a_name_the_pattern_misses_is_skipped(self):
        for name in ("plan-2026-11-24.md", "2026-11-24.md", "2026-11-24-x.MD", "2026-11-24-x.md.bak", "2026-1-24-x.md", "26-11-24-x.md"):
            with self.subTest(name=name):
                self.assertEqual(P.problems({name: plan(""), NEW: plan("")}), [])

    def test_today_a_tilde_fence_is_not_a_fence(self):
        text = plan("~~~\n### Retro\n\n- none\n~~~\n")
        self.assertEqual(P.problems({OLD: text, NEW: plan("")}), [])

    def test_today_an_indented_fence_is_not_a_fence(self):
        text = plan("  ```\n### Retro\n\n- none\n  ```\n")
        self.assertEqual(P.problems({OLD: text, NEW: plan("")}), [])

    def test_today_an_unclosed_fence_before_the_build_log_hides_the_plan(self):
        text = "# Plan\n\n```\nunclosed\n\n" + plan("")
        self.assertEqual(P.problems({OLD: text, NEW: plan("")}), [])

    def test_today_a_bullet_with_nothing_after_the_dash_and_a_space_counts_as_a_line(self):
        self.assertEqual(P.problems({OLD: plan("### Retro\n\n- \n"), NEW: plan("")}), [])


class SkillPinAttackTest(unittest.TestCase):
    def pins(self):
        return P.SkillPinTest("test_ships_section_2_checks_the_retro")

    def test_the_run_plan_sentence_names_not_checked_in_its_report_section(self):
        """AC-6: the second sentence of the paragraph holds the 'not checked' mark, in the report section."""
        self.assertIn('Mark anything else "not checked"', self.pins().reports())

    def test_dropping_the_not_checked_sentence_is_found(self):
        """AC-6: the report pin holds the first sentence only, so the mark can go and the pin stays green."""
        text = self.pins().reports().replace('Mark anything else "not checked".', "")
        self.assertNotEqual(text, self.pins().reports())
        self.assertNotIn(P.REPORT_PIN, text, "the pin still holds with the 'not checked' sentence gone")

    def test_the_ship_bullet_moved_out_of_section_2_is_found(self):
        """AC-6: into section 3 the phrase is no longer in the folded section 2."""
        ship = (P.ROOT / "skills" / "ship" / "SKILL.md").read_text(encoding="utf-8")
        start = ship.index("- **The plan's retro is written,**")
        end = ship.index("- **For a release:**")
        bullet = ship[start:end]
        moved = ship[:start] + ship[end:]
        moved = moved.replace("## 3. One ask", "## 3. One ask\n\n" + bullet, 1)
        self.assertNotEqual(moved, ship)
        folded = P.fold(moved)
        section = folded[folded.find("## 2."):folded.find("## 3.")]
        self.assertNotIn(P.SHIP_PIN, section)

    def test_the_run_plan_sentence_moved_out_of_the_report_section_is_found(self):
        """AC-6: into section 5."""
        text = (P.ROOT / "skills" / "run-plan" / "SKILL.md").read_text(encoding="utf-8")
        start = text.index("Every number and every cause in this message")
        end = text.index("## 5. When to stop and ask")
        moved = text[:start] + text[end:] + "\n" + text[start:end]
        folded = P.fold(moved)
        i = folded.find("### Report to the user")
        section = folded[i:folded.find("## 5. When to stop and ask", i)]
        self.assertNotIn(P.REPORT_PIN, section)

    def test_the_skill_sentences_are_in_their_files_once(self):
        """AC-6."""
        ship = P.fold((P.ROOT / "skills" / "ship" / "SKILL.md").read_text(encoding="utf-8"))
        run = P.fold((P.ROOT / "skills" / "run-plan" / "SKILL.md").read_text(encoding="utf-8"))
        self.assertEqual(ship.count(P.SHIP_PIN), 1)
        self.assertEqual(run.count(P.REPORT_PIN), 1)

    def test_the_retro_section_of_run_plan_still_says_what_the_ship_bullet_points_to(self):
        """AC-6: ship points to run-plan section 4 ("Retro"), so that section and heading have to exist."""
        run = (P.ROOT / "skills" / "run-plan" / "SKILL.md").read_text(encoding="utf-8")
        self.assertRegex(run, r"(?m)^## 4\. ")
        self.assertIn("Retro", run[run.index("## 4. "):run.index("## 5. ")])

    # Accepted limit, today's behaviour: the ship pin holds a phrase, not the whole bullet.
    def test_today_the_ship_bullet_gutted_to_the_pinned_phrase_goes_unseen(self):
        ship = P.fold((P.ROOT / "skills" / "ship" / "SKILL.md").read_text(encoding="utf-8"))
        gutted = ship.replace("with at least one line under it, `- none` included. If it doesn't, write it first, as `run-plan` section 4 (\"Retro\") says.", "")
        self.assertNotEqual(gutted, ship)
        section = gutted[gutted.find("## 2."):gutted.find("## 3.")]
        self.assertIn(P.SHIP_PIN, section)


if __name__ == "__main__":
    unittest.main()
