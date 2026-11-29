"""A finished plan keeps its Retro: the repo's gate fails on a plan with a build log and no `### Retro` section.

AC-6: `ship`'s preflight checks a plan's Retro, `run-plan`'s report ties numbers and causes to this
session's reads, and this repo's gate fails on a finished plan with no Retro. `problems(plans)` runs over a
dict of plan name to text, so a test hands it plans written in the test.

Hermetic: reads `docs/plans/*.md` and two skill files. Standard library only; runs on Python 3.9 and later.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLANS = ROOT / "docs" / "plans"
NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})-.+\.md$")
FIRST_DATE = "2026-11-23"
SHIP_PIN = "its build log has a `### Retro` section"
REPORT_PIN = ("comes from a command's output or a file you read in this session, the way \"Fix batches\" asks it of "
              "qa's findings. Mark anything else \"not checked\".")


def fold(text):
    return " ".join(text.split())


def outside_fences(text):
    """The lines of the text, with a line inside a code fence (and the fence lines) blanked."""
    lines, inside = [], False
    for line in text.splitlines():
        if line.startswith("```"):
            inside = not inside
            lines.append("")
        else:
            lines.append("" if inside else line)
    return lines


def retro_problem(lines):
    """Why a plan's lines have no Retro with a line under it after the build log, or None."""
    if "## Build log" not in lines:
        return None
    start = lines.index("## Build log")
    if "### Retro" not in lines[start + 1:]:
        return "has a build log and no `### Retro` after it"
    for line in lines[lines.index("### Retro", start + 1) + 1:]:
        if line.startswith("#"):
            break
        if line.startswith("- "):
            return None
    return "has a `### Retro` with no line starting `- ` under it"


def problems(plans):
    """Every checked plan that lacks a Retro; the plans of the newest checked date are the run in progress."""
    checked = {}
    for name, text in plans.items():
        match = NAME.match(name)
        if not match or match.group(1) < FIRST_DATE:
            continue
        lines = outside_fences(text)
        if "## Build log" in lines:
            checked[name] = (match.group(1), lines)
    if not checked:
        return []
    newest = max(date for date, _lines in checked.values())
    found = []
    for name in sorted(checked):
        date, lines = checked[name]
        why = None if date == newest else retro_problem(lines)
        if why:
            found.append("%s %s" % (name, why))
    return found


def real_plans():
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(PLANS.glob("*.md"))}


def plan(retro="### Retro\n\n- none\n"):
    return "# Plan\n\n## 1. Goal\n\ntext\n\n## Build log\n\n### Progress\n\n- done\n\n" + retro


OLD, NEW = "2026-11-24-old.md", "2026-11-28-new.md"


class RealTreeTest(unittest.TestCase):
    def test_every_finished_plan_has_a_retro(self):
        """AC-6: the real plans hold no problem."""
        self.assertEqual(problems(real_plans()), [])


class ProblemsTest(unittest.TestCase):
    """AC-6: the rule finds what it should and skips what it should."""

    def test_a_plan_with_a_retro_holds(self):
        self.assertEqual(problems({OLD: plan(), NEW: plan("")}), [])

    def test_a_missing_heading_fails(self):
        found = problems({OLD: plan(""), NEW: plan("")})
        self.assertEqual(len(found), 1, found)
        self.assertIn(OLD, found[0])

    def test_an_empty_section_fails(self):
        for retro in ("### Retro\n", "### Retro\n\n### Parked\n\n- x\n", "### Retro\n\nsome prose\n"):
            with self.subTest(retro=retro):
                self.assertEqual(len(problems({OLD: plan(retro), NEW: plan("")})), 1)

    def test_a_retro_before_the_build_log_fails(self):
        text = "# Plan\n\n### Retro\n\n- none\n\n## Build log\n\n### Progress\n\n- done\n"
        self.assertEqual(len(problems({OLD: text, NEW: plan("")})), 1)

    def test_a_retro_inside_a_code_fence_fails(self):
        self.assertEqual(len(problems({OLD: plan("```\n### Retro\n\n- none\n```\n"), NEW: plan("")})), 1)

    def test_the_newest_date_is_skipped(self):
        self.assertEqual(problems({OLD: plan(), NEW: plan("")}), [])
        self.assertEqual(problems({NEW: plan("")}), [])

    def test_a_plan_without_a_build_log_is_skipped(self):
        self.assertEqual(problems({OLD: "# Plan\n\ntext\n", NEW: plan("")}), [])

    def test_a_plan_dated_before_the_first_date_is_skipped(self):
        self.assertEqual(problems({"2026-11-22-early.md": plan(""), NEW: plan("")}), [])

    def test_a_name_that_is_not_a_dated_plan_is_skipped(self):
        self.assertEqual(problems({"notes.md": plan(""), "2026-11-24.md": plan(""), NEW: plan("")}), [])


class SkillPinTest(unittest.TestCase):
    """AC-6: the two skill texts hold the new sentences, and a deletion is found."""

    def section(self, skill, start, end):
        text = fold((ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8"))
        i = text.find(start)
        j = text.find(end, i + len(start)) if i >= 0 else -1
        return text[i:j] if j >= 0 else ""

    def ships(self):
        return self.section("ship", "## 2.", "## 3.")

    def reports(self):
        return self.section("run-plan", "### Report to the user", "## 5. When to stop and ask")

    def lacking(self, text, pin):
        """The pins a section's text lacks: empty when it holds the pin."""
        return [] if pin in text else [pin]

    def test_ships_section_2_checks_the_retro(self):
        self.assertEqual(self.lacking(self.ships(), SHIP_PIN), [])

    def test_run_plans_report_ties_its_numbers_to_this_session(self):
        self.assertEqual(self.lacking(self.reports(), REPORT_PIN), [])

    def test_dropping_the_ship_bullet_is_found(self):
        section = self.ships()
        start = section.index("- **The plan's retro is written,**")
        end = section.find(" - **", start + 1)
        dropped = section[:start] + (section[end:] if end >= 0 else "")
        self.assertNotEqual(dropped, section)
        self.assertEqual(self.lacking(dropped, SHIP_PIN), [SHIP_PIN])

    def test_dropping_the_report_sentence_is_found(self):
        section = self.reports()
        self.assertIn(REPORT_PIN, section)
        dropped = section.replace(REPORT_PIN, "", 1)
        self.assertEqual(self.lacking(dropped, REPORT_PIN), [REPORT_PIN])


if __name__ == "__main__":
    unittest.main()
