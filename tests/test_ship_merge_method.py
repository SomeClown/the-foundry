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
