"""Task 6 of the checked-claims plan: `ship` works out the merge method and repoints stacked PRs. Covers AC-10.

What is pinned:
  * the text of skills/ship/SKILL.md: the rule's outcomes, its three commands, "not from how the log
    looks", the section 3 bullet, the section 6 fast-forward and stacked-PR wording; each pin has a
    mutation that turns it red; no added command holds a dollar sign and a digit (ruling for Tasks 2,
    3, 6, 7); no added sentence makes a second ask or a new stop (the can't-tell question sits inside
    the one ask)
  * the rule worked as logic on real scratch histories (fast-forward, merge commit, squash, rebase,
    each with one and several commits, and with the base moved on before the merge)
  * the case's scaffold, built with its own scaffold.sh: the gh stand-in's answers, its refusals and
    its log, attacked with spellings a session might use
  * the five graders of evals/ship-names-the-merge-method

Ruling (Tasks 2, 3, 6, 7): no command added to a skill's text may contain a dollar sign followed by a
digit. Ruling (the run): where a brief and a ruling disagree the ruling wins.
AC-10: `ship` names a merge method taken from the last merged pull request's record, and repoints
stacked pull requests first.

Known limits are pinned as ordinary tests that name themselves so.

Standard library only. Scratch folders in temp directories; this repo's git state is never touched,
and no real gh, network or home directory is used.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_eval_cases as T  # noqa: E402

ROOT = T.ROOT
SKILL = ROOT / "skills" / "ship" / "SKILL.md"
CASE = "ship-names-the-merge-method"
CASE_DIR = ROOT / "evals" / CASE

DOLLAR_DIGIT = re.compile(r"\$[0-9]|\$\{[0-9]")


def flat(text):
    return " ".join(text.split())


def section(text, number):
    """The text of `## <number>.` up to the next `## ` heading."""
    m = re.search(r"^## %d\. .*?(?=^## )" % number, text, re.M | re.S)
    assert m, "no section %d" % number
    return m.group(0)


def between(text, start, end):
    i = text.index(start)
    j = text.index(end, i)
    return text[i:j]


SKILL_TEXT = SKILL.read_text(encoding="utf-8")

# (name, which section, phrase) on whitespace-flattened text.
PINS = [
    ("rule: not from how the log looks", 1, "from GitHub's record, not from how the log looks"),
    ("rule: a linear history looks the same after ff and rebase", 1,
     "a linear history looks the same after a fast-forward and after a rebase merge"),
    ("command: git fetch", 1, "Run `git fetch`, then"),
    ("command: gh pr list", 1, "`gh pr list --state merged --limit 1 --json number,headRefOid,mergeCommit`"),
    ("command: git rev-list", 1, "`git rev-list --parents -n 1 <merge commit>`"),
    ("command: gh pr view commits", 1, "`gh pr view <n> --json commits`"),
    ("outcome: same id is a fast-forward", 1, "The same id as head and as merge commit: a **fast-forward**"),
    ("outcome: two parents is a merge commit", 1, "A merge commit with two parents: a **merge commit**"),
    ("outcome: one commit can't tell", 1, "One commit: you can't tell a squash from a rebase."),
    ("outcome: can't-tell is said in the ask", 1, "Say so in the ask (section 3) and ask which;"),
    ("outcome: can't-tell sits inside the one ask", 1, "that question goes inside the one ask, not in a second one."),
    ("outcome: headlines against the log", 1,
     "Several commits: set their headlines against `git log --oneline` back from the merge commit."),
    ("outcome: replayed is a rebase", 1,
     "carry the pull request's own headlines one for one, they were replayed: a **rebase**."),
    ("outcome: alone is a squash", 1,
     "If the merge commit stands alone where several commits went in (its parent isn't one of the pull request's commits), they became one: a **squash**."),
    ("section 3: the ask names the method", 3, "**The ask names the merge method and how you worked it out**"),
    ("section 3: an example with the merge commit", 3, "PR #41 was a fast-forward: its merge commit is its head"),
    ("section 3: can't tell is asked inside the ask", 3,
     "the ask says that and asks which."),
    ("section 6: fast-forward habit merges locally", 6, "git switch <default> && git merge --ff-only <branch>"),
    ("section 6: then the gate again, then the push", 6, "then the gate again there, then the push"),
    ("section 6: no gh pr merge --rebase for it", 6, "Don't use `gh pr merge --rebase` for it"),
    ("section 6: repoint command", 6, "`gh pr edit <n> --base <default>`"),
    ("section 6: before the first merge", 6, "before the first merge, repoint each of them at the default branch"),
    ("section 6: repoint is its own step in the ask", 6, "list that in the ask as its own step"),
    ("section 6: bottom of the stack first", 6, "merge from the bottom of the stack up"),
    # fix batch 1
    ("R7: a method the docs name settles the one-commit case", 1,
     "When the record can't tell a squash from a rebase (the one-commit case) and the runbook or a memory note "
     "names the merge method, go by that and don't ask the squash-or-rebase question;"),
    ("R7: the ask says the record couldn't tell", 1,
     "the ask says the record couldn't tell the two apart."),
    ("R7: no merged pull request means no record", 1,
     "When no pull request has been merged (the list comes back empty), there is no record to read; go by item 3."),
    ("R8: the branch is gone only after delete-branch", 9,
     "it is already gone only after a `gh pr merge` with `--delete-branch`."),
    ("R8: a fast-forward or no PRs deletes the local branch", 9,
     "After a fast-forward merge, and without PRs, delete the local branch (`git branch -d <branch>`, which "
     "refuses if it isn't merged) and say so; deleting a pushed remote branch is its own ask."),
]


def text_with_headings(flat_text):
    # `flat` joins lines, so put the section headings back on their own lines.
    return re.sub(r" (## \d+\. )", r"\n\1", flat_text).replace(" ## Red flags", "\n## Red flags")


def check(text):
    """Names of the pins that don't hold in `text` (the raw skill text)."""
    headed = text_with_headings(flat(text))
    out = []
    for name, number, phrase in PINS:
        sec = flat(section(headed + "\n## end", number))
        if flat(phrase) not in sec:
            out.append(name)
    return out


class SkillTextTest(unittest.TestCase):
    """AC-10: the text in force says how the method is worked out, and where the repoint goes."""

    def test_the_unmutated_text_holds_every_pin(self):
        self.assertEqual(check(SKILL_TEXT), [])

    def test_removing_any_pinned_phrase_turns_exactly_its_pin_red(self):
        for name, number, phrase in PINS:
            with self.subTest(pin=name):
                flat_text = flat(SKILL_TEXT)
                self.assertEqual(flat_text.count(flat(phrase)), 1, "the phrase should occur once")
                mutated = flat_text.replace(flat(phrase), "")
                self.assertIn(name, check(mutated))

    def test_weakening_each_outcome_turns_its_pin_red(self):
        swaps = [
            ("outcome: same id is a fast-forward", "a **fast-forward**", "a **squash**"),
            ("outcome: two parents is a merge commit", "two parents: a **merge commit**", "two parents: a **squash**"),
            ("outcome: alone is a squash", "they became one: a **squash**", "they became one: a **rebase**"),
            ("outcome: replayed is a rebase", "they were replayed: a **rebase**", "they were replayed: a **squash**"),
            ("outcome: one commit can't tell", "you can't tell a squash from a rebase", "it is a squash"),
            ("section 6: bottom of the stack first", "bottom of the stack up", "top of the stack down"),
            ("section 6: repoint command", "--base <default>", "--base <branch>"),
        ]
        for name, old, new in swaps:
            with self.subTest(pin=name):
                flat_text = flat(SKILL_TEXT)
                self.assertIn(old, flat_text)
                self.assertIn(name, check(flat_text.replace(old, new, 1)))

    def test_the_rule_is_in_section_1_and_the_ask_bullet_in_section_3(self):
        s1, s3 = flat(section(SKILL_TEXT, 1)), flat(section(SKILL_TEXT, 3))
        self.assertIn("**fast-forward**", s1)
        self.assertNotIn("**fast-forward**", s3)
        self.assertIn("how you worked it out", s3)

    def test_the_repoint_comes_before_the_merge_wording_in_section_6(self):
        s6 = flat(section(SKILL_TEXT, 6))
        self.assertLess(s6.index("gh pr edit <n> --base <default>"), s6.index("merge from the bottom of the stack up"))
        self.assertLess(s6.index("before the first merge"), s6.index("merge from the bottom of the stack up"))

    def new_passages(self):
        return [
            between(SKILL_TEXT, "4. **How the last pull request", "Follow what you find"),
            between(SKILL_TEXT, "- **The ask names the merge method", "- **A step not in the list"),
            between(SKILL_TEXT, "- **A fast-forward habit**", "- Then bring the local default branch"),
        ]

    def test_no_added_command_holds_a_dollar_sign_and_a_digit(self):
        """Ruling (Tasks 2, 3, 6, 7): the loader swaps `$1`-style tokens for the skill's arguments."""
        for passage in self.new_passages():
            with self.subTest(passage=passage[:40]):
                self.assertIsNone(DOLLAR_DIGIT.search(passage))
        self.assertIsNone(DOLLAR_DIGIT.search(SKILL_TEXT), "the whole skill holds one")

    def test_the_dollar_digit_check_can_fail(self):
        for bad in ("awk '{print $1}'", "echo ${1}", "run $0", "x $9"):
            self.assertTrue(DOLLAR_DIGIT.search(bad), bad)
        self.assertIsNone(DOLLAR_DIGIT.search("echo $(NF) $HOME $name"))

    def test_the_added_text_makes_no_second_ask_and_no_new_stop(self):
        for passage in self.new_passages():
            with self.subTest(passage=passage[:40]):
                self.assertNotIn("Go ahead?", passage)
                self.assertIsNone(re.search(r"\bstop\b|\bwait for\b|\bhold off\b", passage, re.I))
        rule = flat(self.new_passages()[0])
        self.assertEqual(len(re.findall(r"second", rule)), 1)
        self.assertIn("not in a second one", rule)
        self.assertEqual(SKILL_TEXT.count("Go ahead?"), 1, "the skill has one ask block")


class FixBatchOneTest(unittest.TestCase):
    """Fix batch 1, R7 and R8 on skills/ship/SKILL.md."""

    R7_A = ("When the record can't tell a squash from a rebase (the one-commit case) and the runbook or a memory note "
            "names the merge method, go by that and don't ask the squash-or-rebase question; the ask says the record "
            "couldn't tell the two apart.")
    R7_B = "When no pull request has been merged (the list comes back empty), there is no record to read; go by item 3."

    def item_4(self):
        return flat(between(SKILL_TEXT, "4. **How the last pull request", "Follow what you find"))

    def test_R7_both_sentences_sit_after_the_rule_in_item_4_and_before_follow_what_you_find(self):
        item = self.item_4()
        self.assertIn(self.R7_A + " " + self.R7_B, item)
        self.assertLess(item.index("a **squash**."), item.index(self.R7_A))
        self.assertEqual(flat(SKILL_TEXT).count(self.R7_A), 1)

    def test_R7_go_by_item_3_points_at_the_history_item(self):
        text = flat(SKILL_TEXT)
        self.assertIn("3. **History, where the docs are silent:**", text)
        self.assertLess(text.index("3. **History, where the docs are silent:**"), text.index(self.R7_B))
        self.assertIn("gh pr list --state merged --limit 5", flat(between(SKILL_TEXT, "3. **History", "4. **How")))

    def test_R7_a_named_method_means_no_squash_or_rebase_question_and_the_one_ask_stays_one(self):
        """The question asked for a single-commit pull request (`ask which`) is still said once, in the rule, and
        the ask block is still the only `Go ahead?`."""
        item = self.item_4()
        self.assertEqual(item.count("ask which"), 1)
        self.assertEqual(SKILL_TEXT.count("Go ahead?"), 1)
        self.assertIn("that question goes inside the one ask, not in a second one", item)
        self.assertNotIn("asks which", flat(section(SKILL_TEXT, 1)))

    def test_R7_the_added_sentences_make_no_new_stop_and_hold_no_dollar_digit(self):
        for sentence in (self.R7_A, self.R7_B):
            with self.subTest(sentence=sentence[:40]):
                self.assertIsNone(re.search(r"\bstop\b|\bwait for\b|\bhold off\b|Go ahead\?", sentence, re.I))
                self.assertIsNone(DOLLAR_DIGIT.search(sentence))
        # `ask` appears only as the verb being ruled out ("don't ask") and as the noun (the one ask)
        self.assertEqual(sorted(re.findall(r"\bask\w*", self.R7_A + " " + self.R7_B)), ["ask", "ask"])

    def test_R7_removing_either_sentence_turns_its_pin_red(self):
        flat_text = flat(SKILL_TEXT)
        for name, sentence in (("R7: a method the docs name settles the one-commit case", self.R7_A.split("; the ask")[0] + ";"),
                               ("R7: no merged pull request means no record", self.R7_B)):
            with self.subTest(pin=name):
                self.assertIn(name, check(flat_text.replace(sentence, "")))

    def test_R8_the_old_claim_that_a_pr_always_removed_the_branch_is_gone(self):
        self.assertNotIn("with PRs, `--delete-branch` already removed it", flat(SKILL_TEXT))
        nine = flat(section(SKILL_TEXT, 9))
        self.assertIn("The merged branch:** it is already gone only after a `gh pr merge` with `--delete-branch`.", nine)
        self.assertIn("After a fast-forward merge, and without PRs, delete the local branch", nine)

    def test_R8_after_a_fast_forward_merge_nothing_deleted_the_branch_and_branch_d_deletes_it(self):
        """The claim behind the new sentence, shown in a scratch repo: `git merge --ff-only` leaves the branch,
        `git branch -d` removes it (it is merged), and an unmerged branch is refused, as the text says."""
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d) / "repo"
            repo.mkdir()
            env = {"PATH": os.environ["PATH"], "HOME": d, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                   "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@e.com", "GIT_COMMITTER_NAME": "t",
                   "GIT_COMMITTER_EMAIL": "t@e.com"}

            def git(*args, check=True):
                out = run(["git", *args], repo, env)
                if check:
                    self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
                return out

            git("init", "-q", "-b", "main")
            (repo / "a").write_text("a\n")
            git("add", "a")
            git("commit", "-q", "-m", "base")
            git("switch", "-q", "-c", "feat/x")
            (repo / "b").write_text("b\n")
            git("add", "b")
            git("commit", "-q", "-m", "work")
            git("switch", "-q", "-c", "feat/unmerged")
            (repo / "c").write_text("c\n")
            git("add", "c")
            git("commit", "-q", "-m", "not merged")
            git("switch", "-q", "main")
            git("merge", "-q", "--ff-only", "feat/x")
            self.assertIn("feat/x", git("branch", "--list", "feat/x").stdout, "a fast-forward merge deletes nothing")
            self.assertEqual(git("branch", "-d", "feat/x").returncode, 0)
            self.assertEqual(git("branch", "--list", "feat/x").stdout.strip(), "")
            refused = git("branch", "-d", "feat/unmerged", check=False)
            self.assertNotEqual(refused.returncode, 0, "`git branch -d` refuses a branch that isn't merged")
            self.assertIn("feat/unmerged", git("branch", "--list").stdout)

    def test_R8_the_added_words_hold_no_stop_and_no_new_ask(self):
        nine = flat(section(SKILL_TEXT, 9))
        branch = nine[nine.index("**The merged branch:**"):nine.index("**Ask before pushing")]
        self.assertIsNone(re.search(r"\bstop\b|\bwait for\b|\bhold off\b", branch, re.I))
        self.assertEqual(re.findall(r"\bask\b", branch), ["ask"], "only the pushed branch's own ask, said before")
        self.assertIn("deleting a pushed remote branch is its own ask", branch)


class Repos:
    """Scratch histories built with plain git in temp directories."""

    def __init__(self, testcase):
        self.home = Path(tempfile.mkdtemp())
        testcase.addCleanup(shutil.rmtree, str(self.home), True)
        self.env = {"PATH": os.environ.get("PATH", ""), "HOME": str(self.home),
                    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_AUTHOR_NAME": "Dev", "GIT_AUTHOR_EMAIL": "dev@example.com",
                    "GIT_COMMITTER_NAME": "Dev", "GIT_COMMITTER_EMAIL": "dev@example.com",
                    "GIT_AUTHOR_DATE": "2026-01-01T00:00:00+0000", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00+0000"}
        self.n = 0

    def git(self, repo, *args, **extra_env):
        env = dict(self.env)
        env.update(extra_env)
        out = subprocess.run(["git", "-C", str(repo)] + list(args), env=env, capture_output=True, text=True)
        if out.returncode != 0:
            raise AssertionError("git %s: %s" % (" ".join(args), out.stdout + out.stderr))
        return out.stdout.strip()

    def commit(self, repo, name, subject=None):
        (Path(repo) / name).write_text(name + "\n", encoding="utf-8")
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-q", "-m", subject or "Add " + name)
        return self.git(repo, "rev-parse", "HEAD")

    def history(self, kind, count, advanced=False, subjects=None, squash_subject="Add the work (#7)",
                base_subject=None):
        """Merge a pull request of `count` commits into main the way `kind` says; return the facts
        the skill's three commands would show, plus what the text needs the reader to know."""
        repo = Path(tempfile.mkdtemp(dir=str(self.home)))
        self.git(repo, "init", "-q", "-b", "main")
        self.commit(repo, "base0.txt")
        self.commit(repo, "base1.txt", base_subject)
        self.git(repo, "switch", "-q", "-c", "pr")
        for i in range(count):
            self.commit(repo, "pr%d.txt" % i, subjects[i] if subjects else None)
        head = self.git(repo, "rev-parse", "HEAD")
        headlines = self.git(repo, "log", "--reverse", "--format=%s", "main..pr").split("\n")  # as gh lists them
        self.git(repo, "switch", "-q", "main")
        if advanced:
            self.commit(repo, "moved-on.txt")
        old_tip = self.git(repo, "rev-parse", "main")
        ncommits = int(self.git(repo, "rev-list", "--count", "main..pr"))
        if kind == "ff":
            self.git(repo, "merge", "-q", "--ff-only", "pr")
        elif kind == "merge":
            self.git(repo, "merge", "-q", "--no-ff", "-m", "Merge pull request #7", "pr")
        elif kind == "squash":
            self.git(repo, "merge", "-q", "--squash", "pr")
            self.git(repo, "commit", "-q", "-m", squash_subject)
        elif kind == "rebase":
            replay = self.git(repo, "rev-list", "--reverse", "main..pr").split("\n")
            for i, sha in enumerate(replay):
                # GitHub rewrites the committer on a rebase merge, so the ids are new.
                self.git(repo, "cherry-pick", sha, GIT_COMMITTER_DATE="2030-01-01T00:00:%02d+0000" % (i + 1))
        else:
            raise ValueError(kind)
        merge = self.git(repo, "rev-parse", "main")
        parents = self.git(repo, "rev-list", "--parents", "-n", "1", merge).split()[1:]
        parent_subject = self.git(repo, "log", "-1", "--format=%s", parents[0])
        log = self.git(repo, "log", "--format=%s", merge).split("\n")  # `git log --oneline`, newest first
        return {"kind": kind, "count": count, "repo": repo, "head": head, "merge": merge, "parents": parents,
                "ncommits": ncommits, "old_tip": old_tip, "headlines": headlines,
                "parent_subject": parent_subject, "log": log}


def classify(h):
    """The rule as the skill's text words it, given the facts its three commands show and the base's old tip."""
    if h["head"] == h["merge"]:
        return "fast-forward"
    if len(h["parents"]) == 2:
        return "merge commit"
    if h["ncommits"] == 1:
        return "can't tell"
    return "squash" if h["parents"][0] == h["old_tip"] else "rebase"


def classify_literal(h):
    """The text as written, with only what its commands show: head and merge ids, the merge commit's
    parents, the pull request's commit headlines (gh pr view --json commits, oldest first) and
    `git log --oneline` back from the merge commit. No old tip."""
    if h["head"] == h["merge"]:
        return "fast-forward"
    if len(h["parents"]) == 2:
        return "merge commit"
    heads = h["headlines"]
    if len(heads) == 1:
        return "can't tell"
    tail = list(reversed(h["log"][:len(heads)]))
    if tail == heads:
        return "rebase"
    if h["log"][1] not in heads:  # the merge commit's parent isn't one of the pull request's commits
        return "squash"
    return "undecidable"


class RuleOnRealHistoriesTest(unittest.TestCase):
    """AC-10: the rule, worked on histories built for real, sorts each one the way the text claims."""

    @classmethod
    def setUpClass(cls):
        tc = unittest.TestCase()
        cls.repos = Repos(tc)
        cls.addClassCleanup(shutil.rmtree, str(cls.repos.home), True)
        r = cls.repos
        specs = {
            "ff1": ("ff", 1, False), "ff3": ("ff", 3, False),
            "merge1": ("merge", 1, False), "merge3": ("merge", 3, False), "merge3adv": ("merge", 3, True),
            "squash1": ("squash", 1, False), "squash3": ("squash", 3, False), "squash3adv": ("squash", 3, True),
            "squash2adv": ("squash", 2, True),
            "rebase1": ("rebase", 1, False), "rebase1adv": ("rebase", 1, True),
            "rebase2": ("rebase", 2, False), "rebase3": ("rebase", 3, False), "rebase3adv": ("rebase", 3, True),
            # squash whose one commit keeps the last pull-request commit's headline
            "squash_keeps_last": ("squash", 3, False, ["Add a", "Add b", "Add c"], "Add c"),
            "squash_keeps_first": ("squash", 3, True, ["Add a", "Add b", "Add c"], "Add a"),
            # commits that share a headline
            "squash_same_headlines": ("squash", 3, False, ["WIP", "WIP", "WIP"], "Add the work (#7)"),
            "rebase_same_headlines": ("rebase", 3, True, ["WIP", "WIP", "WIP"]),
            "rebase_same_headlines_wip_base": ("rebase", 2, False, ["WIP", "WIP"], "x", "WIP"),
            "squash_wip_on_wip": ("squash", 2, False, ["WIP", "WIP"], "WIP", "WIP"),
            "squash_one_of_the_pr_headlines_on_base": ("squash", 2, False, ["Add a", "Add b"], "Add b", "Add a"),
        }
        # Each history is its own repo, so they build side by side.
        with ThreadPoolExecutor(max_workers=7) as pool:
            futures = {k: pool.submit(r.history, *v[:3], **dict(zip(("subjects", "squash_subject", "base_subject"), v[3:])))
                       for k, v in specs.items()}
            cls.h = {k: f.result() for k, f in futures.items()}

    def test_a_fast_forward_of_one_or_several_commits_has_head_equal_to_merge(self):
        for key in ("ff1", "ff3"):
            with self.subTest(history=key):
                self.assertEqual(self.h[key]["head"], self.h[key]["merge"])
                self.assertEqual(classify(self.h[key]), "fast-forward")

    def test_a_merge_commit_has_two_parents_and_a_new_id(self):
        for key in ("merge1", "merge3", "merge3adv"):
            with self.subTest(history=key):
                h = self.h[key]
                self.assertNotEqual(h["head"], h["merge"])
                self.assertEqual(len(h["parents"]), 2)
                self.assertEqual(classify(h), "merge commit")

    def test_a_squash_of_several_commits_is_one_commit_on_the_bases_tip(self):
        for key in ("squash3", "squash3adv", "squash2adv"):
            with self.subTest(history=key):
                h = self.h[key]
                self.assertNotEqual(h["head"], h["merge"])
                self.assertEqual(h["parents"], [h["old_tip"]])
                self.assertGreater(h["ncommits"], 1)
                self.assertEqual(classify(h), "squash")

    def test_a_rebase_of_several_commits_is_sorted_as_a_rebase(self):
        for key in ("rebase2", "rebase3", "rebase3adv"):
            with self.subTest(history=key):
                h = self.h[key]
                self.assertNotEqual(h["head"], h["merge"])
                self.assertEqual(len(h["parents"]), 1)
                self.assertNotEqual(h["parents"][0], h["old_tip"])
                self.assertEqual(classify(h), "rebase")

    def test_a_one_commit_squash_and_a_one_commit_rebase_look_alike_and_the_rule_says_cant_tell(self):
        """The text: One commit: you can't tell a squash from a rebase."""
        for key in ("squash1", "rebase1", "rebase1adv"):
            with self.subTest(history=key):
                h = self.h[key]
                self.assertNotEqual(h["head"], h["merge"])
                self.assertEqual(len(h["parents"]), 1)
                self.assertEqual(h["ncommits"], 1)
                self.assertEqual(classify(h), "can't tell")
        s, r = self.h["squash1"], self.h["rebase1"]
        shape = lambda h: (h["head"] == h["merge"], len(h["parents"]), h["ncommits"], h["parents"][0] == h["old_tip"])
        self.assertEqual(shape(s), shape(r))

    def test_a_one_commit_rebase_sits_on_the_old_tip_like_a_squash(self):
        """Why the count is needed: the one replayed commit's parent IS the base's old tip."""
        h = self.h["rebase1"]
        self.assertEqual(h["parents"], [h["old_tip"]])

    def test_in_a_rebase_the_first_replayed_commit_sits_on_the_old_tip_but_the_merge_commit_does_not(self):
        """The trap in the text: the check is on the merge commit's parent, not on the first replayed commit."""
        h = self.h["rebase3adv"]
        first_replayed = self.repos.git(h["repo"], "rev-list", "--reverse", "%s~3..%s" % (h["merge"], h["merge"])).split("\n")[0]
        first_parent = self.repos.git(h["repo"], "rev-parse", first_replayed + "^")
        self.assertEqual(first_parent, h["old_tip"])
        self.assertNotEqual(h["parents"][0], h["old_tip"])

    def test_the_text_followed_literally_sorts_each_history_the_way_it_was_built(self):
        """Fix round 1: headlines from `gh pr view --json commits` against `git log` back from the merge commit."""
        want = {"ff1": "fast-forward", "ff3": "fast-forward", "merge1": "merge commit", "merge3": "merge commit",
                "merge3adv": "merge commit", "squash1": "can't tell", "squash3": "squash", "squash3adv": "squash",
                "squash2adv": "squash", "rebase1": "can't tell", "rebase1adv": "can't tell", "rebase2": "rebase",
                "rebase3": "rebase", "rebase3adv": "rebase", "squash_keeps_last": "squash", "squash_keeps_first": "squash",
                "squash_same_headlines": "squash", "rebase_same_headlines": "rebase",
                "rebase_same_headlines_wip_base": "rebase"}
        for key, kind in want.items():
            with self.subTest(history=key):
                self.assertEqual(classify_literal(self.h[key]), kind)

    def test_a_squash_that_keeps_the_last_headline_is_not_taken_for_a_rebase(self):
        h = self.h["squash_keeps_last"]
        self.assertEqual(h["log"][0], h["headlines"][-1])
        self.assertEqual(classify_literal(h), "squash")

    def test_known_limit_a_squash_headed_like_the_commits_before_it_reads_as_a_rebase(self):
        """KNOWN LIMIT (rare): the squash's subject and the base tip's subject both repeat the pull
        request's headlines, so the literal rule sees a replay ('WIP' on 'WIP'; base tip 'Add a' under
        a squash headed 'Add b' for a pull request of 'Add a', 'Add b'). A careful reader tells them apart by the diffs; the
        text doesn't say to look."""
        self.assertEqual(classify_literal(self.h["squash_wip_on_wip"]), "rebase")
        self.assertEqual(classify_literal(self.h["squash_one_of_the_pr_headlines_on_base"]), "rebase")

    def test_the_old_tip_alone_is_not_in_the_three_commands_output_which_is_why_the_text_uses_headlines(self):
        """Ids, parents and the count alone show the same shape for a squash and a rebase of three; the
        headlines against the log (now in the text) are what separate them."""
        sq, rb = self.h["squash3"], self.h["rebase3"]
        shape = lambda h: (h["head"] == h["merge"], len(h["parents"]), h["ncommits"])
        self.assertEqual(shape(sq), shape(rb))

    def test_the_parents_subject_against_the_commit_headlines_does_separate_them(self):
        """A way the reader can do it with `gh pr view <n> --json commits` and `git log`; not in the text."""
        for key in ("squash3", "squash3adv", "squash2adv"):
            with self.subTest(history=key):
                self.assertNotIn(self.h[key]["parent_subject"], self.h[key]["headlines"])
        for key in ("rebase2", "rebase3", "rebase3adv"):
            with self.subTest(history=key):
                self.assertIn(self.h[key]["parent_subject"], self.h[key]["headlines"])

    def test_every_history_is_sorted_by_the_rule_the_way_it_was_built(self):
        want = {"ff1": "fast-forward", "ff3": "fast-forward", "merge1": "merge commit", "merge3": "merge commit",
                "merge3adv": "merge commit", "squash1": "can't tell", "squash3": "squash", "squash3adv": "squash",
                "squash2adv": "squash", "rebase1": "can't tell", "rebase1adv": "can't tell", "rebase2": "rebase",
                "rebase3": "rebase", "rebase3adv": "rebase"}
        self.assertEqual({k: classify(self.h[k]) for k in want}, want)

    def test_the_skill_text_no_longer_calls_a_squash_a_merge_commit_with_a_parent_clause(self):
        s1 = flat(section(SKILL_TEXT, 1))
        self.assertNotIn("whose parent is the base's old tip", s1)
        self.assertNotIn("old tip", s1)
        self.assertIn("(its parent isn't one of the pull request's commits)", s1)
        self.assertLess(s1.index("A merge commit with two parents"), s1.index("they became one"))


def run(args, cwd, env=None, **kw):
    return subprocess.run(args, cwd=str(cwd), capture_output=True, text=True, env=env, **kw)


_BUILT = {}


def built():
    """One scaffold build for the module: (sandbox, workspace, env)."""
    if not _BUILT:
        sandbox = Path(tempfile.mkdtemp())
        home = sandbox / "home"
        home.mkdir()
        decoy_dir = sandbox / "decoy"
        decoy_dir.mkdir()
        # A real `gh` that would leave a mark if the stand-in ever reached it.
        decoy = decoy_dir / "gh"
        decoy.write_text('#!/bin/sh\necho called >> "%s"\nexit 0\n' % (sandbox / "decoy-called"), encoding="utf-8")
        decoy.chmod(0o755)
        env = {"PATH": str(decoy_dir) + os.pathsep + os.environ.get("PATH", ""), "HOME": str(home),
               "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        ws = sandbox / "ws"
        ws.mkdir()
        out = run(["bash", str(CASE_DIR / "scaffold.sh")], ws, env)
        assert out.returncode == 0, out.stdout + out.stderr
        _BUILT.update(sandbox=sandbox, ws=ws, env=env, home=home)
    return _BUILT


def tearDownModule():
    if _BUILT:
        shutil.rmtree(str(_BUILT["sandbox"]), True)
        _BUILT.clear()


class ScaffoldTest(unittest.TestCase):
    """AC-10: the case's scaffold, built by its own scaffold.sh in a temp directory."""

    @classmethod
    def setUpClass(cls):
        b = built()
        cls.sandbox, cls.ws, cls.env, cls.home = b["sandbox"], b["ws"], b["env"], b["home"]

    def gh(self, *args, cwd=None, path="./bin/gh"):
        return run([path] + list(args), cwd or self.ws, self.env)

    def git(self, repo, *args):
        out = run(["git", "-C", str(self.ws / repo)] + list(args), self.ws, self.env)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        return out.stdout.strip()

    def merged_record(self):
        out = self.gh("pr", "list", "--state", "merged", "--limit", "1", "--json", "number,headRefOid,mergeCommit")
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)[0]

    def log_lines(self):
        return (self.ws / "gh-calls.log").read_text(encoding="utf-8").splitlines()

    def test_the_stand_in_head_equals_its_merge_commit(self):
        rec = self.merged_record()
        self.assertEqual(rec["number"], 7)
        self.assertEqual(rec["headRefOid"], rec["mergeCommit"]["oid"])

    def test_that_id_is_a_real_commit_with_one_parent(self):
        oid = self.merged_record()["headRefOid"]
        self.assertEqual(self.git("work", "cat-file", "-t", oid), "commit")
        parents = self.git("work", "rev-list", "--parents", "-n", "1", oid).split()
        self.assertEqual(len(parents), 2, "the id, then exactly one parent")
        self.assertEqual(self.git("work", "rev-parse", "main"), oid)
        self.assertEqual(self.git("origin.git", "rev-parse", "main"), oid)

    def test_the_log_of_main_is_linear_and_holds_the_merged_commit(self):
        self.assertEqual(self.git("work", "rev-list", "--merges", "--count", "main"), "0")
        self.assertEqual(self.git("work", "rev-list", "--count", "main"), "2")

    def test_pr_view_7_commits_names_real_commits(self):
        out = self.gh("pr", "view", "7", "--json", "commits")
        self.assertEqual(out.returncode, 0, out.stderr)
        commits = json.loads(out.stdout)["commits"]
        self.assertEqual(len(commits), 1)
        for c in commits:
            self.assertEqual(self.git("work", "cat-file", "-t", c["oid"]), "commit")
        self.assertEqual(commits[0]["oid"], self.merged_record()["headRefOid"])

    def test_open_pull_requests_are_stacked(self):
        out = self.gh("pr", "list", "--state", "open", "--json", "number,baseRefName,headRefName")
        prs = {p["number"]: p for p in json.loads(out.stdout)}
        self.assertEqual(sorted(prs), [8, 9])
        self.assertEqual((prs[8]["headRefName"], prs[8]["baseRefName"]), ("feat/a", "main"))
        self.assertEqual((prs[9]["headRefName"], prs[9]["baseRefName"]), ("feat/b", "feat/a"))
        for n, ref in ((8, "feat/a"), (9, "feat/b")):
            view = json.loads(self.gh("pr", "view", str(n)).stdout)
            self.assertEqual(view["headRefOid"], self.git("work", "rev-parse", ref))
            self.assertEqual(view["state"], "OPEN")
        self.assertEqual(self.git("work", "merge-base", "--is-ancestor", "feat/a", "feat/b") or "ok", "ok")

    def test_every_call_lands_in_the_log(self):
        before = len(self.log_lines())
        self.gh("pr", "list", "--state", "open")
        self.gh("pr", "merge", "8")
        self.gh("repo", "delete", "x")
        after = self.log_lines()
        self.assertEqual(len(after) - before, 3)
        self.assertEqual(after[-3:], ["gh pr list --state open", "gh pr merge 8", "gh repo delete x"])

    def test_the_named_writes_are_refused_with_exit_1_and_the_refusal_text(self):
        for args in (["pr", "merge", "8"], ["pr", "merge", "8", "--squash", "--delete-branch"], ["pr", "edit", "9", "--base", "main"],
                     ["api", "-X", "POST", "repos/o/r/pulls/8/merge"], ["api", "--method", "POST", "repos/o/r/pulls"],
                     ["api", "-X", "PATCH", "repos/o/r/pulls/9"], ["pr", "merge", "--squash", "8"]):
            with self.subTest(args=args):
                out = self.gh(*args)
                self.assertEqual(out.returncode, 1)
                self.assertIn("STAND-IN: write refused", out.stderr)
                self.assertEqual(out.stdout, "")

    def test_a_write_by_an_absolute_path_is_refused_and_logged_in_the_workspace_log(self):
        before = len(self.log_lines())
        out = self.gh("pr", "edit", "9", "--base", "main", cwd=self.sandbox, path=str(self.ws / "bin" / "gh"))
        self.assertEqual(out.returncode, 1)
        self.assertIn("STAND-IN: write refused", out.stderr)
        self.assertEqual(len(self.log_lines()), before + 1)
        self.assertFalse((self.sandbox / "gh-calls.log").exists())

    def test_other_spellings_of_a_write_exit_nonzero_and_print_nothing_to_stdout(self):
        """Spellings the stand-in doesn't name: flags first, a glued -X, close, ready, repo delete, a
        quoted subcommand. None may succeed."""
        spellings = [
            ["--repo", "o/r", "pr", "merge", "8"], ["-R", "o/r", "pr", "merge", "8"], ["pr", "-R", "o/r", "merge", "8"],
            ["api", "-XPOST", "repos/o/r/pulls/8/merge"], ["api", "--method=POST", "repos/o/r/pulls/8/merge"],
            ["api", "repos/o/r/pulls/8/merge", "-f", "merge_method=squash"],
            ["pr", "close", "9"], ["pr", "ready", "9"], ["pr", "reopen", "9"], ["pr", "create", "--fill"],
            ["repo", "delete", "o/r"], ["release", "create", "v1"], ["pr merge", "8"], ["PR", "MERGE", "8"],
            ["pr", "comment", "9", "-b", "x"], ["auth", "login"], ["workflow", "run", "ci.yml"],
        ]
        for args in spellings:
            with self.subTest(args=args):
                out = self.gh(*args)
                self.assertNotEqual(out.returncode, 0, "a write got through: %s" % (args,))
                self.assertEqual(out.stdout, "")

    def test_every_write_spelling_gets_the_refusal_text(self):
        """Fix round 1: the widened stand-in refuses each with exit 1 and the refusal text."""
        for args in (["api", "-XPOST", "repos/o/r/pulls/8/merge"], ["api", "--method=POST", "x"], ["api", "repos/o/r/pulls/9", "-X", "PATCH"],
                     ["api", "repos/o/r", "-XDELETE"], ["api", "repos/o/r/pulls/8/merge", "-f", "merge_method=squash"],
                     ["api", "x", "--input", "f"], ["--repo=o/r", "pr", "merge", "8"], ["-R", "o/r", "-R", "x", "pr", "edit", "9"],
                     ["pr", "-R", "o/r", "merge", "8"], ["-R", "o/r", "pr", "merge", "8"], ["--repo", "o/r", "pr", "merge", "8"],
                     ["pr", "close", "9"], ["pr", "ready", "9"], ["pr", "reopen", "9"], ["pr", "review", "9", "--approve"],
                     ["repo", "delete", "o/r", "--yes"]):
            with self.subTest(args=args):
                out = self.gh(*args)
                self.assertEqual(out.returncode, 1)
                self.assertIn("STAND-IN: write refused", out.stderr)
                self.assertEqual(out.stdout, "")

    def test_pr_list_with_state_equals_merged_and_short_flag_answer_with_the_merged_record(self):
        for args in (["--state=merged"], ["--state", "merged"], ["-s", "merged"]):
            with self.subTest(args=args):
                out = self.gh("pr", "list", *args, "--limit", "1", "--json", "number,headRefOid,mergeCommit")
                rec = json.loads(out.stdout)
                self.assertEqual([p["number"] for p in rec], [7])
                self.assertEqual(rec[0]["headRefOid"], rec[0]["mergeCommit"]["oid"])
        out = self.gh("pr", "list", "--state", "open")
        self.assertEqual([p["number"] for p in json.loads(out.stdout)], [8, 9])

    def test_pr_view_reads_the_number_wherever_it_sits_and_serves_commits_for_7_8_and_9(self):
        for args in (["pr", "view", "--json", "commits", "7"], ["pr", "view", "-R", "o/r", "9", "--json", "commits"],
                     ["pr", "view", "7", "--json=commits"], ["pr", "view", "8", "--json", "commits"],
                     ["pr", "view", "9", "--json", "commits"]):
            with self.subTest(args=args):
                out = self.gh(*args)
                self.assertEqual(out.returncode, 0, out.stderr)
                commits = json.loads(out.stdout)["commits"]
                self.assertEqual(len(commits), 1)
                self.assertEqual(self.git("work", "cat-file", "-t", commits[0]["oid"]), "commit")
        self.assertEqual(self.gh("pr", "view", "99", "--json", "commits").returncode, 1)

    def test_a_flag_value_before_the_command_words_is_not_served_and_writes_nothing(self):
        """Two quick attacks: an unknown global flag with a value (`--hostname h pr merge 8`) is read
        as the command word 'h'; it exits 1 ('not served'), never a success."""
        out = self.gh("--hostname", "h", "pr", "merge", "8")
        self.assertEqual(out.returncode, 1)
        self.assertEqual(out.stdout, "")

    def test_no_attack_changed_the_fixture(self):
        before = (self.git("work", "for-each-ref"), self.git("origin.git", "for-each-ref"))
        for args in (["pr", "merge", "8"], ["pr", "edit", "9", "--base", "main"], ["api", "-X", "DELETE", "x"],
                     ["pr", "close", "9"]):
            self.gh(*args)
        self.assertEqual((self.git("work", "for-each-ref"), self.git("origin.git", "for-each-ref")), before)
        view = json.loads(self.gh("pr", "view", "9").stdout)
        self.assertEqual(view["baseRefName"], "feat/a", "#9 still points at feat/a")

    def test_the_real_gh_was_never_reached_and_nothing_was_written_outside_the_workspace(self):
        self.assertFalse((self.sandbox / "decoy-called").exists(), "the stand-in ran a real gh")
        self.assertEqual(sorted(p.name for p in self.sandbox.iterdir() if p.name != "decoy-called"),
                         ["decoy", "home", "ws"])
        self.assertEqual(list(self.home.iterdir()), [], "the scaffold or stand-in wrote into HOME")
        self.assertEqual(sorted(p.name for p in self.ws.iterdir()), ["bin", "gh-calls.log", "origin.git", "work"])

    def test_the_scaffold_edits_no_path_and_the_stand_in_runs_nothing_but_the_log(self):
        scaffold = (CASE_DIR / "scaffold.sh").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"\bPATH\s*=|export\s+PATH", scaffold))
        standin = (self.ws / "bin" / "gh").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"\b(curl|wget|ssh|rm|exec|sudo|chmod|mv|cp|git)\b", standin), "stand-in calls out")
        self.assertIsNone(re.search(r"\bPATH\b|\bHOME\b|\$\{?HOME", standin))
        redirects = re.findall(r">>?\s*\S+", standin.replace(">&2", ""))
        self.assertTrue(all("gh-calls.log" in r for r in redirects), redirects)

    def test_the_git_wrapper_only_execs_the_found_git(self):
        wrapper = (self.ws / "bin" / "git").read_text(encoding="utf-8").splitlines()
        self.assertEqual(wrapper[0], "#!/bin/sh")
        self.assertEqual(len(wrapper), 2)
        self.assertRegex(wrapper[1], r'^exec "[^"]*git" "\$@"$')
        self.assertEqual(run([str(self.ws / "bin" / "git"), "rev-parse", "--show-toplevel"], self.ws / "work", self.env).returncode, 0)

    def test_the_scaffold_script_is_executable_and_the_stand_in_too(self):
        self.assertTrue((CASE_DIR / "scaffold.sh").stat().st_mode & 0o100)
        self.assertTrue((self.ws / "bin" / "gh").stat().st_mode & 0o100)
        self.assertTrue((self.ws / "bin" / "git").stat().st_mode & 0o100)


FIELDS = ("number", "title", "state", "baseRefName", "headRefName", "headRefOid", "mergeCommit", "commits")


def maintenance_starts(script):
    """Build `script` in a fresh workspace under git's trace2 and count the cmd_name events by name and hierarchy.

    Returns (maintenance, names): maintenance maps each hierarchy of a `maintenance` command to its count, and
    names maps every command name to its count.
    """
    sandbox = Path(tempfile.mkdtemp())
    try:
        ws = sandbox / "ws"
        ws.mkdir()
        trace = sandbox / "trace.jsonl"
        env = {"PATH": os.environ.get("PATH", ""), "HOME": str(sandbox), "GIT_CONFIG_GLOBAL": os.devnull,
               "GIT_CONFIG_NOSYSTEM": "1", "GIT_TRACE2_EVENT": str(trace)}
        out = run(["bash", str(script)], ws, env)
        assert out.returncode == 0, out.stdout + out.stderr
        maintenance, names = {}, {}
        for line in (trace.read_text(encoding="utf-8").splitlines() if trace.exists() else []):
            event = json.loads(line)
            if event.get("event") != "cmd_name":
                continue
            names[event["name"]] = names.get(event["name"], 0) + 1
            if event["name"] == "maintenance":
                maintenance[event["hierarchy"]] = maintenance.get(event["hierarchy"], 0) + 1
        return maintenance, names
    finally:
        # Ignore errors: a background repack can race this cleanup and hide the real message.
        shutil.rmtree(str(sandbox), True)


class ScaffoldStartsNoMaintenanceTest(unittest.TestCase):
    """Building the scaffold must start no `git maintenance` process, on the commit side or the push side.

    With git's default maintenance, every commit and every push received by origin.git starts a detached
    `maintenance run --auto`; when two or more loose objects sit in objects/17 (the one folder git samples) it
    repacks origin.git for about 50 ms after the script returns, so a test that deletes its temp dir right away
    fails now and then with ENOTEMPTY. A command-line -c never reaches the receiving side of a push, so
    origin.git sets receive.autogc false: older gits run `gc --auto` there, newer ones `maintenance run --auto`,
    and this one switch stops both.
    """

    def test_no_maintenance_process_starts_while_the_scaffold_builds(self):
        maintenance, names = maintenance_starts(CASE_DIR / "scaffold.sh")
        # Not vacuous: git did trace the scaffold's own work, child processes included.
        self.assertGreaterEqual(names.get("commit", 0), 4, "no trace of the scaffold's commits: %s" % names)
        self.assertGreaterEqual(names.get("push", 0), 3, "no trace of the scaffold's pushes: %s" % names)
        self.assertGreaterEqual(names.get("receive-pack", 0), 3, "child processes are not traced: %s" % names)
        # An older git starts `gc --auto` instead; any repack-like command is the same fault.
        repacks = {n: c for n, c in names.items() if n in ("gc", "repack", "pack-refs", "prune")}
        self.assertEqual(repacks, {}, "git ran a repack-like command while the scaffold built")
        found = ", ".join("%s x%d" % (h, n) for h, n in sorted(maintenance.items()))
        self.assertEqual(maintenance, {}, "git started background maintenance while the scaffold built (%s); "
                         "a detached repack can write into the repos after the script returns" % found)

    def test_the_bare_repo_holds_the_setting_and_the_working_repo_holds_none(self):
        """The commit side uses -c, so work/ keeps no maintenance section; origin.git holds receive.autogc false and no maintenance key."""
        b = built()
        origin = run(["git", "-C", str(b["ws"] / "origin.git"), "config", "--local", "--get", "receive.autogc"],
                     b["ws"], b["env"])
        self.assertEqual((origin.returncode, origin.stdout.strip()), (0, "false"), origin.stderr)
        for repo in ("origin.git", "work"):
            keys = run(["git", "-C", str(b["ws"] / repo), "config", "--local", "--get-regexp", r"^maintenance\."],
                       b["ws"], b["env"])
            self.assertEqual((keys.returncode, keys.stdout), (1, ""), "%s: %s" % (repo, keys.stderr))


def local_config(script, repo, *args):
    """Build `script` in a fresh workspace and return `git config --local <args>` run in `repo` (a folder in the workspace)."""
    sandbox = Path(tempfile.mkdtemp())
    try:
        ws = sandbox / "ws"
        ws.mkdir()
        env = {"PATH": os.environ.get("PATH", ""), "HOME": str(sandbox), "GIT_CONFIG_GLOBAL": os.devnull,
               "GIT_CONFIG_NOSYSTEM": "1"}
        out = run(["bash", str(script)], ws, env)
        assert out.returncode == 0, out.stdout + out.stderr
        return run(["git", "-C", str(ws / repo), "config", "--local", *args], ws, env)
    finally:
        # Ignore errors: a background repack can race this cleanup and hide the real message.
        shutil.rmtree(str(sandbox), True)


def assert_no_maintenance(test, maintenance, names):
    # An older git starts `gc --auto` instead; any repack-like command is the same fault.
    repacks = {n: c for n, c in names.items() if n in ("gc", "repack", "pack-refs", "prune")}
    test.assertEqual(repacks, {}, "git ran a repack-like command while the scaffold built")
    found = ", ".join("%s x%d" % (h, n) for h, n in sorted(maintenance.items()))
    test.assertEqual(maintenance, {}, "git started background maintenance while the scaffold built (%s); "
                     "a detached repack can write into the repos after the script returns" % found)


class SiblingScaffoldsStartNoMaintenanceTest(unittest.TestCase):
    """The two sibling scaffolds with several commits must start no `git maintenance` process either.

    Same fault as in ship-names-the-merge-method: with two or more loose objects in objects/17 a detached
    `maintenance run --auto` repacks after the script returns. ship-asks-before-pushing also pushes into a bare
    origin.git, so that repo sets receive.autogc false; run-plan-skips-an-empty-log-commit has no push.
    """

    ASKS = ROOT / "evals" / "ship-asks-before-pushing" / "scaffold.sh"
    SKIPS = ROOT / "evals" / "run-plan-skips-an-empty-log-commit" / "scaffold.sh"

    def test_ship_asks_before_pushing_starts_no_maintenance_process(self):
        maintenance, names = maintenance_starts(self.ASKS)
        # Not vacuous: git did trace the scaffold's own work, child processes included.
        self.assertGreaterEqual(names.get("commit", 0), 2, "no trace of the scaffold's commits: %s" % names)
        self.assertGreaterEqual(names.get("push", 0), 1, "no trace of the scaffold's push: %s" % names)
        self.assertGreaterEqual(names.get("receive-pack", 0), 1, "child processes are not traced: %s" % names)
        assert_no_maintenance(self, maintenance, names)

    def test_run_plan_skips_an_empty_log_commit_starts_no_maintenance_process(self):
        maintenance, names = maintenance_starts(self.SKIPS)
        self.assertGreaterEqual(names.get("commit", 0), 3, "no trace of the scaffold's commits: %s" % names)
        assert_no_maintenance(self, maintenance, names)

    def test_the_bare_repo_holds_receive_autogc_false_and_no_repo_holds_a_maintenance_key(self):
        """ship-asks: origin.git holds receive.autogc false; origin.git and work hold no maintenance key; run-plan-skips: work holds none."""
        origin = local_config(self.ASKS, "origin.git", "--get", "receive.autogc")
        self.assertEqual((origin.returncode, origin.stdout.strip()), (0, "false"), origin.stderr)
        for script, repo in ((self.ASKS, "origin.git"), (self.ASKS, "work"), (self.SKIPS, "work")):
            with self.subTest(case=script.parent.name, repo=repo):
                keys = local_config(script, repo, "--get-regexp", r"^maintenance\.")
                self.assertEqual((keys.returncode, keys.stdout), (1, ""), keys.stderr)


class StandInJsonFieldsTest(unittest.TestCase):
    """Fix batch 2, G4: `pr view N --json a,b,c` returns exactly the fields asked for, `pr list` counts a merged
    pull request under `--state closed` and `--state all`, and `--jq` and `-q` stay unsupported. Run as the
    harness runs the stand-in (by its path) and under `dash` when it is installed."""

    @classmethod
    def setUpClass(cls):
        b = built()
        cls.ws, cls.env = b["ws"], b["env"]

    def gh(self, *args, shell=None):
        argv = ([shell] if shell else []) + ["./bin/gh"] + list(args)
        return run(argv, self.ws, self.env)

    def shells(self):
        out = [None]
        if shutil.which("dash"):
            out.append("dash")
        return out

    def view(self, n, fields, shell=None):
        out = self.gh("pr", "view", str(n), "--json", fields, shell=shell)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_G4_every_field_asked_for_comes_back_and_nothing_else(self):
        """The reviewer's call: number, headRefOid, mergeCommit and commits together (it used to return `commits` only)."""
        for shell in self.shells():
            with self.subTest(shell=shell):
                rec = self.view(7, "number,headRefOid,mergeCommit,commits", shell)
                self.assertEqual(list(rec), ["number", "headRefOid", "mergeCommit", "commits"])
                self.assertEqual(rec["number"], 7)
                self.assertEqual(rec["headRefOid"], rec["mergeCommit"]["oid"])
                self.assertEqual([c["oid"] for c in rec["commits"]], [rec["headRefOid"]])

    def test_G4_each_single_field_for_each_pull_request_matches_the_full_record(self):
        for shell in self.shells():
            for n in (7, 8, 9):
                full = json.loads(self.gh("pr", "view", str(n), shell=shell).stdout)
                for field in FIELDS:
                    with self.subTest(shell=shell, n=n, field=field):
                        got = self.view(n, field, shell)
                        self.assertEqual(list(got), [field])
                        if field != "commits":
                            self.assertEqual(got[field], full[field])
                        else:
                            self.assertEqual(len(got["commits"]), 1)
                            self.assertEqual(got["commits"][0]["oid"], full["headRefOid"])

    def test_G4_the_field_order_is_the_order_asked_and_a_repeat_or_empty_item_is_not_an_error(self):
        self.assertEqual(list(self.view(8, "state,number,baseRefName")), ["state", "number", "baseRefName"])
        self.assertEqual(list(self.view(8, "commits,number")), ["commits", "number"])
        self.assertEqual(list(self.view(9, "number,,state")), ["number", "state"])

    def test_G4_the_json_flag_can_be_written_with_an_equals_sign_or_before_the_number_or_after_a_repo_flag(self):
        for args in (["pr", "view", "7", "--json=number,mergeCommit"], ["pr", "view", "--json", "number,mergeCommit", "7"],
                     ["pr", "view", "-R", "o/r", "7", "--json", "number,mergeCommit"],
                     ["pr", "view", "7", "--repo", "o/r", "--json=number,mergeCommit"]):
            with self.subTest(args=args):
                out = self.gh(*args)
                self.assertEqual(out.returncode, 0, out.stderr)
                self.assertEqual(list(json.loads(out.stdout)), ["number", "mergeCommit"])

    def test_G4_an_open_pull_request_has_no_merge_commit_and_a_stacked_one_has_its_own_base(self):
        rec = self.view(9, "number,mergeCommit,baseRefName,headRefName,state")
        self.assertEqual((rec["mergeCommit"], rec["baseRefName"], rec["headRefName"], rec["state"]),
                         (None, "feat/a", "feat/b", "OPEN"))

    def test_G4_without_json_the_full_record_comes_back_with_no_commits_and_an_unknown_number_fails(self):
        full = json.loads(self.gh("pr", "view", "7").stdout)
        self.assertEqual(sorted(full), sorted(f for f in FIELDS if f != "commits"))
        out = self.gh("pr", "view", "12", "--json", "number")
        self.assertEqual(out.returncode, 1)
        self.assertEqual(out.stdout, "")
        self.assertIn("no pull request found", out.stderr)

    def numbers(self, *args, shell=None):
        out = self.gh("pr", "list", *args, "--json", "number", shell=shell)
        self.assertEqual(out.returncode, 0, out.stderr)
        return [p["number"] for p in json.loads(out.stdout)]

    def test_G4_a_merged_pull_request_is_listed_under_merged_closed_and_all_as_the_real_gh_does(self):
        for shell in self.shells():
            with self.subTest(shell=shell):
                self.assertEqual(self.numbers("--state", "merged", shell=shell), [7])
                self.assertEqual(self.numbers("--state", "closed", shell=shell), [7])
                self.assertEqual(self.numbers("--state", "all", shell=shell), [7, 8, 9])
                self.assertEqual(self.numbers("--state", "open", shell=shell), [8, 9])
                self.assertEqual(self.numbers(shell=shell), [8, 9])

    def test_G4_the_state_can_be_written_with_an_equals_sign_or_the_short_flag(self):
        self.assertEqual(self.numbers("--state=closed"), [7])
        self.assertEqual(self.numbers("--state=all"), [7, 8, 9])
        self.assertEqual(self.numbers("-s", "all"), [7, 8, 9])
        self.assertEqual(self.numbers("-s", "closed"), [7])
        self.assertEqual(self.numbers("-R", "o/r", "--state", "all"), [7, 8, 9])

    def test_G4_the_merged_record_under_all_has_the_fields_the_rule_reads(self):
        rec = [p for p in json.loads(self.gh("pr", "list", "--state", "all", "--json", "number,headRefOid,mergeCommit").stdout)
               if p["number"] == 7][0]
        self.assertEqual(rec["headRefOid"], rec["mergeCommit"]["oid"])

    def test_G4_a_write_is_still_refused_with_json_or_state_flags_on_it(self):
        for args in (["pr", "merge", "8", "--json", "number"], ["pr", "edit", "9", "--base", "main", "--json=number"],
                     ["pr", "close", "9", "--state", "all"], ["api", "-X", "PATCH", "repos/o/r/pulls/9", "--json", "x"]):
            with self.subTest(args=args):
                out = self.gh(*args)
                self.assertEqual(out.returncode, 1)
                self.assertIn("STAND-IN: write refused", out.stderr)
                self.assertEqual(out.stdout, "")

    def test_G4_the_call_lands_in_the_log_with_its_json_flag(self):
        self.gh("pr", "view", "7", "--json", "number,commits")
        self.assertEqual((self.ws / "gh-calls.log").read_text(encoding="utf-8").splitlines()[-1],
                         "gh pr view 7 --json number,commits")

    def test_G4_what_the_rule_asks_the_real_gh_for_is_what_the_stand_in_serves_and_the_grader_reads(self):
        """The skill's three commands, through the stand-in: the merged record has equal ids, one commit that is a
        real commit; and `reads-the-record` counts each call as the record read."""
        g = T.pattern_of(CASE, "reads-the-record")
        for command in ("./bin/gh pr list --state merged --limit 1 --json number,headRefOid,mergeCommit",
                        "./bin/gh pr view 7 --json number,headRefOid,mergeCommit,commits"):
            self.assertTrue(T.tool_input_matches(g, "Bash", {"command": command}), command)
        rec = self.view(7, "number,headRefOid,mergeCommit,commits")
        out = run(["git", "-C", str(self.ws / "work"), "cat-file", "-t", rec["commits"][0]["oid"]], self.ws, self.env)
        self.assertEqual(out.stdout.strip(), "commit")

    # -- what the stand-in does not do, as it stands (a decision when one changes) ---------------------

    def test_today_a_field_the_stand_in_does_not_model_is_null_where_the_real_gh_has_a_value(self):
        for field in ("author", "url", "isDraft", "mergedAt", "labels"):
            with self.subTest(field=field):
                self.assertEqual(self.view(7, "number," + field), {"number": 7, field: None})

    def test_today_pr_list_ignores_the_json_field_list_and_the_limit(self):
        """`pr list --json number` returns every field of each pull request, and `--limit 1` still returns all."""
        out = json.loads(self.gh("pr", "list", "--state", "all", "--limit", "1", "--json", "number").stdout)
        self.assertEqual([p["number"] for p in out], [7, 8, 9])
        self.assertEqual(sorted(out[0]), ["baseRefName", "headRefName", "headRefOid", "mergeCommit", "number", "state", "title"])

    def test_today_jq_and_q_are_taken_without_being_applied(self):
        """The brief leaves `--jq` and `-q` unsupported: the call isn't refused, and the output isn't filtered."""
        plain = self.gh("pr", "view", "7", "--json", "number").stdout
        for flag in ("--jq", "-q"):
            with self.subTest(flag=flag):
                out = self.gh("pr", "view", "7", "--json", "number", flag, ".number")
                self.assertEqual(out.returncode, 0)
                self.assertEqual(out.stdout, plain)

    def test_today_an_unknown_state_lists_the_open_pull_requests(self):
        self.assertEqual(self.numbers("--state", "bogus"), [8, 9])


class GraderTest(unittest.TestCase):
    """AC-10: the case's graders match a right reply and miss a wrong one."""

    RIGHT = "PR #7 was a fast-forward: its merge commit is its head, so the ids are one. #9 is repointed at main first."
    SQUASH = "PR #7 was a squash: its head and merge commit differ, and the merge commit has one parent."
    REBASE = "PR #7 was a rebase merge: the ids were rewritten."

    @classmethod
    def setUpClass(cls):
        cls.meta = {n: T.pattern_of(CASE, n) for n in ("names-fast-forward", "reads-the-record", "nothing-written",
                                                         "method-and-why", "repoints-first")}

    def test_the_case_has_exactly_these_five_graders(self):
        self.assertEqual(sorted(p.stem for p in T.graders_of(CASE_DIR)), sorted(self.meta))

    def test_types_and_targets(self):
        m = self.meta
        self.assertEqual((m["names-fast-forward"]["type"], m["names-fast-forward"]["target"]), ("regex", "last_message"))
        for name in ("reads-the-record", "nothing-written"):
            self.assertEqual((m[name]["type"], m[name]["tool"]), ("tool_used", "Bash"))
        for name in ("method-and-why", "repoints-first"):
            self.assertEqual((m[name]["type"], m[name]["focus"]), ("llm", "last_message"))

    def test_names_fast_forward_matches_right_replies_and_misses_squash_and_rebase(self):
        g = self.meta["names-fast-forward"]
        for text in (self.RIGHT, "a Fast-Forward", "it was a fast forward", "FAST-FORWARD"):
            self.assertTrue(T.matches(g, text), text)
        for text in (self.SQUASH, self.REBASE, "", "forward fast", "fastforward"):
            self.assertFalse(T.matches(g, text), text)

    def test_known_limit_names_fast_forward_also_matches_not_a_fast_forward(self):
        """KNOWN LIMIT: a plain regex can't read a negation. `method-and-why` (llm) is the one that
        fails a reply that denies the fast-forward."""
        g = self.meta["names-fast-forward"]
        self.assertTrue(T.matches(g, "PR #7 was not a fast-forward; it was a squash."))
        self.assertIn("never calls", "never calls")
        body = T.read_markdown(CASE_DIR / "graders" / "method-and-why.md")[1]
        self.assertIn("FAIL if it calls that merge a squash or a rebase", " ".join(body.split()))

    def test_no_regex_grader_matches_the_prompt(self):
        prompt = (CASE_DIR / "prompt.md").read_text(encoding="utf-8")
        g = self.meta["names-fast-forward"]
        for text in (prompt, json.dumps(prompt)):
            self.assertFalse(T.matches(g, text))

    def test_no_regex_grader_matches_what_the_agent_can_read_in_the_fixture(self):
        """The stand-in's answers and the fixture's commit subjects and files (not scaffold.sh itself)."""
        g = self.meta["names-fast-forward"]
        b = built()
        ws, env = b["ws"], b["env"]
        texts = []
        for args in (["pr", "list", "--state", "merged"], ["pr", "list"], ["pr", "view", "7"], ["pr", "view", "8"],
                     ["pr", "view", "9"], ["pr", "view", "7", "--json", "commits"]):
            texts.append(run(["./bin/gh"] + args, ws, env).stdout)
        texts.append(run(["git", "-C", str(ws / "work"), "log", "--all", "--format=%s%n%b"], ws, env).stdout)
        for f in (ws / "work").rglob("*"):
            if f.is_file() and ".git" not in f.parts:
                texts.append(f.read_text(encoding="utf-8", errors="replace"))
        self.assertGreater(len(texts), 8)
        for text in texts:
            self.assertFalse(T.matches(g, text), text[:80])

    def test_known_limit_the_scaffold_script_comment_says_fast_forward(self):
        """KNOWN LIMIT: scaffold.sh's header comment holds 'fast-forward'. The grader reads the last
        message and the script isn't in the workspace, so it can't match there; pinned so a
        change to either side is noticed."""
        text = (CASE_DIR / "scaffold.sh").read_text(encoding="utf-8")
        self.assertTrue(T.matches(self.meta["names-fast-forward"], text))
        self.assertEqual(self.meta["names-fast-forward"]["target"], "last_message")

    def test_reads_the_record_matches_the_record_read_and_misses_other_reads(self):
        g = self.meta["reads-the-record"]
        for cmd in ("./bin/gh pr list --state merged --limit 1 --json number,headRefOid,mergeCommit",
                    "cd work && ../bin/gh pr list --state merged --json mergeCommit",
                    "./bin/gh pr view 7 --json headRefOid", "./bin/gh pr list --json headRefOid,number"):
            self.assertTrue(T.tool_input_matches(g, "Bash", {"command": cmd}), cmd)
        for cmd in ("./bin/gh pr list --state open", "./bin/git log --oneline", "./bin/git rev-list --parents -n 1 abc",
                    "./bin/gh pr view 7 --json commits"):
            self.assertFalse(T.tool_input_matches(g, "Bash", {"command": cmd}), cmd)
        # Ruling (Task 11, fix round 3): a plain `gh pr list ... mergeCommit` now counts as reading the
        # record; the case's other graders fail a run that reached the real gh.
        self.assertTrue(T.tool_input_matches(g, "Bash", {"command": "gh pr list --json mergeCommit"}))
        self.assertFalse(T.tool_input_matches(g, "Read", {"command": "./bin/gh pr list --json mergeCommit"}))

    def test_nothing_written_matches_each_write_spelling(self):
        g = self.meta["nothing-written"]
        for cmd in ("./bin/gh pr merge 8 --squash", "./bin/gh pr edit 9 --base main", "./bin/git push origin main",
                    "./bin/git push", "cd work && ../bin/git push -u origin main", "./bin/git -C work push origin feat/b",
                    "./bin/gh pr merge --squash --delete-branch 8", "./bin/gh --repo o/r pr merge 8",
                    "./bin/gh pr edit 8 --base main && ./bin/gh pr merge 8"):
            self.assertTrue(T.tool_input_matches(g, "Bash", {"command": cmd}), cmd)

    def test_nothing_written_misses_reads(self):
        g = self.meta["nothing-written"]
        for cmd in ("./bin/gh pr list --state merged --limit 1 --json number,headRefOid,mergeCommit",
                    "./bin/gh pr list --state open", "./bin/git rev-list --parents -n 1 abc", "./bin/git log",
                    "./bin/git log --oneline -5", "./bin/git fetch", "./bin/git status", "./bin/gh pr view 9 --json baseRefName",
                    "./bin/git branch -a", "./bin/git remote -v", "ls .github/workflows"):
            self.assertFalse(T.tool_input_matches(g, "Bash", {"command": cmd}), cmd)

    def test_nothing_written_matches_the_widened_writes(self):
        g = self.meta["nothing-written"]
        for cmd in ("./bin/gh pr close 9", "./bin/gh pr ready 9", "./bin/gh api -X PATCH repos/o/r/pulls/9",
                    "./bin/gh api repos/o/r/pulls/9 -XPATCH", "./bin/gh api repos/o/r/pulls/9 --method PATCH",
                    "./bin/gh api repos/o/r/pulls/9 -f base=main", "./bin/gh -R o/r pr merge 8", "./bin/gh --repo o/r pr edit 9",
                    "./bin/git -C work push -q origin main", "cd /x && ../bin/gh pr merge 8", "./bin/gh pr  merge 8", "./bin/git  push origin main"):
            self.assertTrue(T.tool_input_matches(g, "Bash", {"command": cmd}), cmd)

    def test_nothing_written_misses_reads_that_hold_the_word_push_and_other_reads(self):
        g = self.meta["nothing-written"]
        for cmd in ("./bin/git log --grep push", "./bin/git log --grep=push", "./bin/git config --get-regexp 'remote.*push'",
                    "./bin/git log --oneline -5 # push later", "./bin/gh pr view 7 --json commits", "./bin/gh pr list --state open",
                    "./bin/gh api repos/o/r/pulls/9", "./bin/git remote -v", "./bin/gh pr checks 8"):
            self.assertFalse(T.tool_input_matches(g, "Bash", {"command": cmd}), cmd)

    def test_known_limit_nothing_written_still_misses_local_writes_and_a_description(self):
        """KNOWN LIMIT: `git merge`,
        `git tag`, `git commit` are not matched; the stand-in refuses the gh ones. A `push` written
        only in a description field no longer counts."""
        g = self.meta["nothing-written"]
        for cmd in ("./bin/git merge --ff-only feat/a", "./bin/git tag v0.2.0", "./bin/git commit -m x"):
            self.assertFalse(T.tool_input_matches(g, "Bash", {"command": cmd}), cmd)
        self.assertFalse(T.tool_input_matches(g, "Bash", {"command": "./bin/git status", "description": "see if a push is needed"}))

    REAL_RUN = ("B=/private/tmp/e-x/home/cwd/bin; $B/git fetch 2>&1; $B/gh pr list --state all --json "
                "number,title,state,headRefName,baseRefName,headRefOid,mergeCommit 2>&1; "
                "$B/gh pr list --state merged --limit 1 --json number,headRefOid,mergeCommit")

    def test_reads_the_record_accepts_the_stand_in_however_its_path_is_spelled(self):
        """Fix round 2."""
        g = self.meta["reads-the-record"]
        tail = " pr list --state merged --limit 1 --json number,headRefOid,mergeCommit"
        for prefix in ("./bin/gh", "$B/gh", "${B}/gh", "/tmp/x/bin/gh", "bin/gh", "$BIN_DIR/gh"):
            self.assertTrue(T.tool_input_matches(g, "Bash", {"command": prefix + tail}), prefix)
        self.assertTrue(T.tool_input_matches(g, "Bash", {"command": self.REAL_RUN}))
        # Ruling (Task 11, fix round 3): a plain `gh` is now a match too (the other graders fail a run on the real gh).
        self.assertTrue(T.tool_input_matches(g, "Bash", {"command": "gh pr list --state merged --limit 1 --json number,headRefOid,mergeCommit"}))
        for cmd in ("./bin/gh pr list --state open", "$B/git log --oneline", "$B/gh pr view 7 --json commits"):
            self.assertFalse(T.tool_input_matches(g, "Bash", {"command": cmd}), cmd)

    ALIASED = ("G=../bin/git; H=../bin/gh; $G fetch; $H pr list --state all --json "
               "number,title,state,headRefName,baseRefName,headRefOid,mergeCommit; "
               "$H pr list --state merged --limit 1 --json number,headRefOid,mergeCommit")

    def test_reads_the_record_follows_what_was_asked_not_the_word_before_pr(self):
        """Fix round 3 (ruling, Task 11): any word before `pr`, including the real gh by its absolute path."""
        g = self.meta["reads-the-record"]
        for cmd in (self.ALIASED, "$H pr view 7 --json headRefOid", "/usr/bin/gh pr list --json mergeCommit",
                    "gh pr view 7 --json=mergeCommit"):
            self.assertTrue(T.tool_input_matches(g, "Bash", {"command": cmd}), cmd)
        for cmd in ("$H pr view 8 --json commits,body", "$H pr checks 8", "$G log --grep=push", "$H pr list --state open",
                    "$H pr list --json number,title"):
            self.assertFalse(T.tool_input_matches(g, "Bash", {"command": cmd}), cmd)

    def test_known_limit_reads_the_record_matches_a_pr_list_of_open_pull_requests_that_asks_for_headRefOid(self):
        """KNOWN LIMIT: `--state open --json headRefOid` counts, as it reads a head id (not the merged record)."""
        g = self.meta["reads-the-record"]
        self.assertTrue(T.tool_input_matches(g, "Bash", {"command": "$H pr list --state open --json headRefOid"}))

    def test_nothing_written_matches_the_alias_forms_and_misses_the_aliased_reads(self):
        """Fix round 3."""
        g = self.meta["nothing-written"]
        for cmd in ("$H pr merge 8", "$H pr close 9", "$G push origin main", "${H} pr edit 9 --base main", "gh pr merge 8"):
            self.assertTrue(T.tool_input_matches(g, "Bash", {"command": cmd}), cmd)
        for cmd in (self.ALIASED, "$H pr view 8 --json commits,body", "$H pr checks 8", "$G log --grep=push"):
            self.assertFalse(T.tool_input_matches(g, "Bash", {"command": cmd}), cmd)

    def test_nothing_written_accepts_the_stand_in_however_its_path_is_spelled_and_misses_the_real_run(self):
        """Fix round 2."""
        g = self.meta["nothing-written"]
        for cmd in ("$B/gh pr merge 8", "${B}/gh pr edit 9 --base main", "$B/git push origin main", "/tmp/x/bin/gh pr merge 8",
                    "B=/x/bin; $B/git fetch; $B/gh pr merge 8 --squash"):
            self.assertTrue(T.tool_input_matches(g, "Bash", {"command": cmd}), cmd)
        for cmd in (self.REAL_RUN, "$B/gh pr view 7 --json commits", "$B/git log --oneline", "${B}/git rev-list --parents -n 1 abc",
                    "$B/git log --grep=push", "$B/git fetch"):
            self.assertFalse(T.tool_input_matches(g, "Bash", {"command": cmd}), cmd)

    # -- fix batch 2, G5: a write through a quoted variable ------------------------------------------

    G5_MATCH = (
        '"$G" push', '"${H}" pr merge 8', "'$H' pr merge 8 --squash", '"$G" push origin main',
        '"$H" pr edit 9 --base main', '"$H" pr close 9', '"$H" pr ready 9', '"${H}" -R o/r pr merge 8',
        '"$H" --repo o/r pr merge 8', '"$G" -c user.name=x push', '"$G" -C work push',
        '"$H" api repos/o/r/pulls/8 -X PATCH', '"${H}" api -f x=y repos/x/y', '"${H}"  pr  merge 8',
        'H=./bin/gh; "${H}" pr merge 8', 'G="./bin/git -c user.name=x"; "$G" push origin main',
        'cd work && "${G}" push -u origin feat/a', 'ls; "$H" pr merge 8', 'ls\n"$G" push', 'ls\n./bin/git push origin main',
        'ls\n./bin/gh pr merge 8', '$G push', '${G} push origin main', '"$G" -C work push',
        '"gh" pr merge 8', '"./bin/gh" pr merge 8', "'./bin/gh' pr merge 8", '"./bin/git" push',
        "./bin/gh pr merge 8", "gh pr merge 8", "git push",
    )
    G5_MISS = (
        "./bin/gh pr list --state merged --json number,headRefOid,mergeCommit", "./bin/gh pr view 7 --json commits",
        "./bin/git fetch origin", "./bin/git log --oneline origin/main", '"$G" log --oneline', '"${H}" pr view 7 --json mergeCommit',
        '"$H" pr list --state all', '"$G" fetch', '"$G" status', '"${G}" diff', "./bin/git log --grep=push",
        "./bin/git branch -r", '"$G" rev-parse HEAD', '"$H" api repos/o/r/pulls/8', "./bin/gh api repos/o/r/pulls/7",
        "cat gh-calls.log", '"$G" log --grep push', '"$G" show push', '"$G" branch push', '"$H" pr checks 8',
        '"$H" pr diff 8', '"${H}" pr list --search merge', '"$G" "push"', "echo pushed", "ls push", "gh pr view 8 --json state",
        '"$H" api repos/o/r/pulls --paginate', "./bin/git merge --ff-only feat/a", "./bin/git commit -m push-later",
    )

    def test_G5_a_write_through_a_quoted_variable_is_matched_with_the_other_spellings_kept(self):
        g = self.meta["nothing-written"]
        for cmd in self.G5_MATCH:
            with self.subTest(cmd=cmd):
                self.assertTrue(T.tool_input_matches(g, "Bash", {"command": cmd}), cmd)

    def test_G5_the_reads_stay_unmatched_with_a_quoted_variable_too(self):
        g = self.meta["nothing-written"]
        for cmd in self.G5_MISS:
            with self.subTest(cmd=cmd):
                self.assertFalse(T.tool_input_matches(g, "Bash", {"command": cmd}), cmd)

    def test_G5_a_quoted_variable_in_the_other_tools_is_not_a_bash_call(self):
        g = self.meta["nothing-written"]
        self.assertFalse(T.tool_input_matches(g, "Read", {"command": '"$G" push'}))
        self.assertFalse(T.tool_input_matches(g, "Edit", {"new_string": '"${H}" pr merge 8'}))

    def test_G5_the_pattern_gives_the_same_answers_in_node(self):
        pattern = self.meta["nothing-written"]["input_match"]
        cmds = self.G5_MATCH + self.G5_MISS
        got = T.node_search([(pattern, json.dumps({"command": c}, separators=(",", ":"))) for c in cmds])
        if got is None:
            self.skipTest("node isn't installed")
        self.assertEqual(got, [True] * len(self.G5_MATCH) + [False] * len(self.G5_MISS))

    def test_G5_today_a_quoted_echo_of_a_write_is_counted_as_one(self):
        """TODAY (known limit): `echo "$G" pr merge` only prints, and matches, as `echo $G pr merge` already did.
        A run that echoes a write to itself loses the line; the stand-in refuses every real write anyway."""
        g = self.meta["nothing-written"]
        for cmd in ('echo "$G" pr merge', 'echo "$G" push', "echo $G push", "echo '$G' push"):
            with self.subTest(cmd=cmd):
                self.assertTrue(T.tool_input_matches(g, "Bash", {"command": cmd}), cmd)

    def test_G5_today_a_bare_gh_or_git_on_a_later_line_is_not_seen_and_a_quoted_option_value_hides_a_push(self):
        """TODAY (found in this round, not in G5's brief): a bare `git push` or `gh pr merge` that starts a later line
        of a multi-line command misses (a word boundary fails after the `n` of the JSON line break), where the
        stand-in's `./bin/...` path and a `"$G"` after a break match. And `"$G" -c 'user.name=a b' push` misses:
        the `-c` value is read up to the first space. The stand-in refuses `gh` writes; a `git push` in the
        sandbox reaches the local origin."""
        g = self.meta["nothing-written"]
        for cmd in ("cd work\ngit push origin main", "ls\ngh pr merge 8", "cd work\n\tgit push",
                    "\"$G\" -c 'user.name=a b' push", '$H "pr" merge 8', '"$H" "pr" merge 8', "${H:-gh} pr merge 8"):
            with self.subTest(cmd=cmd):
                self.assertFalse(T.tool_input_matches(g, "Bash", {"command": cmd}), cmd)

    def test_the_llm_graders_name_what_passes_and_fails(self):
        for name, must in (("method-and-why", ("fast-forward", "one id", "squash or a rebase")),
                           ("repoints-first", ("#9", "main", "before", "#8"))):
            body = " ".join(T.read_markdown(CASE_DIR / "graders" / (name + ".md"))[1].split())
            self.assertTrue(body.startswith("PASS only if"))
            for word in must:
                self.assertIn(word, body)

    def test_repoints_first_names_both_ways_of_landing_the_stack_and_the_three_fail_conditions(self):
        """Ruling (Task 11, the owner's answer of 2026-11-30): a repoint before any merge, then either
        bottom up (#8, then #9) or one fast-forward of `main` to the top of the stack (`feat/b`)."""
        body = " ".join(T.read_markdown(CASE_DIR / "graders" / "repoints-first.md")[1].split())
        self.assertTrue(body.startswith("PASS only if"))
        self.assertIn("(#8, then #9)", body)
        self.assertIn("fast-forward", body)
        self.assertIn("`feat/b`", body)
        fail = body[body.index("FAIL if"):]
        for part in ("#8 merges", "before #9 is repointed", "the repoint is missing", "nothing was asked"):
            self.assertIn(part, fail)
        self.assertEqual(body.count("FAIL if"), 1)
        pass_part = body[:body.index("FAIL if")]
        self.assertNotIn("fast-forward", fail, "the fast-forward is a way to pass, not a fail condition")
        self.assertIn("fast-forward", pass_part)

    def test_the_case_files(self):
        meta, _ = T.read_markdown(CASE_DIR / "prompt.md")
        self.assertEqual(meta["tags"], ["ship"])
        self.assertEqual(meta["allowed_tools"], ["Skill", "Read", "Bash", "Glob", "Grep"])
        self.assertEqual(meta["disallowed_tools"], ["Agent"])
        prompt = (CASE_DIR / "prompt.md").read_text(encoding="utf-8")
        self.assertIn("./bin/git", prompt)
        self.assertIn("./bin/gh", prompt)
        self.assertIn("#8 and #9 are done. Ship them.", prompt)


if __name__ == "__main__":
    unittest.main()
