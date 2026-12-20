---
name: ship
description: "Take finished, tested work from a branch to merged, released, and deployed: the gate, push, PR, CI (including a check stuck after its run passed), merge, a local build check, the version tag, the tag's own build, deploy commands for the user to run, and the status docs afterwards. Use when work is done and the user says \"ship it\", \"push and merge\", \"release it\", \"tag it\", or \"deploy\", or when run-plan finishes and asks what's next. Reads the project's runbook and history for its specifics; asks before every push, merge, tag, and deploy, and never runs production commands itself."
---

# Ship

> "Real artists ship."
> — Steve Jobs, 1983, reportedly to a team that was late

This skill runs in the main session, because shipping is a string of steps
the user has to approve and one (the deploy) only the user runs. It knows the
generic shape; the project supplies the specifics. Getting the shape wrong
costs a broken release. Getting the specifics wrong costs a "manifest
unknown" at the worst possible moment.

---

## 1. Learn this project's way of shipping

Before the first ship in a session, read, in this order:

1. **The project's runbook and CLAUDE.md**: deploy docs (`docs/deploy.md`,
   `RELEASING.md`, a README "Releasing" section), the gate, version locations,
   deploy windows, the rollback.
2. **Memory notes** about this project's merge and release habits, if any.
3. **History, where the docs are silent:** `gh pr list --state merged
   --limit 5` (PRs, or straight to `main`?), `git log --merges --oneline -5`
   (merge commits or squashes?), `git tag -l | tail -5` and
   `git cat-file -t <tag>` (tags, and annotated or lightweight?),
   `ls .github/workflows` (what CI runs, and what a tag triggers).
4. **How the last pull request was merged,** from GitHub's record, not from
   how the log looks: a linear history looks the same after a fast-forward
   and after a rebase merge, and only the fast-forward keeps the commit ids
   the docs name. GitHub has no merge-method field, so work it out. Run
   `git fetch`, then `gh pr list --state merged --limit 1 --json
   number,headRefOid,mergeCommit` and `git rev-list --parents -n 1
   <merge commit>`.
   - The same id as head and as merge commit: a **fast-forward**, merged
     and pushed.
   - A merge commit with two parents: a **merge commit**.
   - Anything else rewrote the ids. Count the pull request's commits with
     `gh pr view <n> --json commits`. One commit: you can't tell a squash
     from a rebase. Say so in the ask (section 3) and ask which; that
     question goes inside the one ask, not in a second one. Several
     commits: set their headlines against `git log --oneline` back from the
     merge commit. If the last commits on the base, ending at the merge
     commit, carry the pull request's own headlines one for one, they were
     replayed: a **rebase**. If the merge commit stands alone where several
     commits went in (its parent isn't one of the pull request's commits),
     they became one: a **squash**.

   When the record can't tell a squash from a rebase (the one-commit case) and
   the runbook or a memory note names the merge method, go by that and don't
   ask the squash-or-rebase question; the ask says the record couldn't tell
   the two apart. When no pull request
   has been merged (the list comes back empty), there is no record to read;
   go by item 3.

Follow what you find, not this file's examples: if every release so far
went straight to `main` with a lightweight tag, so does this one, and the
PR, CI, and image steps below simply don't apply. If there's no runbook and
the history is thin, say what you'll do in the ask (section 3) and let the
user correct it. No written gate? Take it from the CI config, CONTRIBUTING,
or the test setup (and any validator the project's tooling has), and name it
in the ask.

**When the runbook and the history disagree** (the docs say a staging run, the
last ten releases skipped it; the docs say lightweight tags, every tag is
annotated), follow the history if it's consistent, say so in the ask, and
offer to fix the docs afterwards. The user can tell you the docs were right.

If the project deploys and has no written runbook, offer to have
`the-foundry:devops` write one after this release.

## 2. Preflight

All of this before the ask, so the ask is about shipping, not about whether
the work is ready:

- **The gate passes**, run by you from the repo root, with the real exit
  code (`set -o pipefail; { <gate>; } 2>&1 | tail -20; echo "exit=$?"`).
- **The tree is clean** and the branch has everything: `git status`,
  `git log --oneline <default>..HEAD`. In a project that commits releases
  straight to `main`, the release commit may be the work itself; then it's
  the first step in the ask, not a preflight failure.
- **The plan's retro is written,** when the work ran from a plan with `run-plan`:
  its build log has a `### Retro` section with at least one line under it,
  `- none` included. If it doesn't, write it first, as `run-plan` section 4
  ("Retro") says.
- **For a release:** the version is bumped everywhere the project keeps it
  (grep for the old version string; packaging, a fallback constant, docs),
  and the release notes say what's in it, wherever this project keeps them
  (a CHANGELOG, a CLAUDE.md entry, the PR body). Version and changelog
  commits follow the repo's own commit style.
- **The tag doesn't exist yet,** locally or on the remote
  (`git tag -l vX.Y.Z; git ls-remote --tags origin vX.Y.Z`).
- **Prose the change made untrue:** skim the README, docstrings, and help
  text that describe what changed. A grep finds old version strings; it
  won't find "it only says hello" after you added goodbye, or "three
  skills" after you added a fourth. Check counts and lists too.
- **Anything that changes production config or data** (a migration, a new
  setting, a new secret) is named, with what the user will need to do.
  Sort each data change the way `devops` does: **adds only**,
  **breaks running code** or **can't be undone**. Say which goes first,
  the data change or the code, and whether the version the server runs
  now and the one before it both work on the changed data. A change
  that breaks the code running now isn't ready for one release: send it
  back to be split (first the code that works with both the old and the
  new columns, then the breaking change in a later release), or name
  the downtime in the ask for the user to accept. A new setting or
  secret gets a check in the hand-over (section 8). With no running
  service and no data change, that's one line in the ask: "no data
  change; nothing to watch: no running service".

If any of this fails, fix it first (through the usual agents), not during
the release.

## 3. One ask, with every step in it

Ask once, listing every outward-facing step you'll take, in order, so one
"go ahead" covers them:

```
Ready to ship v3.2.1. If you say go, I'll:
1. Push feat/x and open the PR.
2. Merge it (squash) once CI is green.
3. Build and check the image locally (Docker Desktop on, then off again).
4. Tag v3.2.1 and push the tag, then wait for the tag's image build.
5. Give you the deploy commands.
Go ahead?
```

- **The ask names the merge method and how you worked it out** ("PR #41
  was a fast-forward: its merge commit is its head"; "PR #41 was a
  squash: its head and merge commit differ, and the merge commit has one
  parent"). When the last pull request had one commit and you can't tell a
  squash from a rebase, the ask says that and asks which.
- **A step not in the list needs its own ask.** Approval covers what was
  listed, nothing more.
- **The answer has to answer the question.** "Go ahead", "1 to 3", "yes"
  approve; a bare "Done" (to some other request) or a reaction to something
  else doesn't. When the reply is ambiguous, ask again in one line rather
  than reading it as a yes.
- **The user can cut it short:** "push and PR, I'll merge" means stop after
  step 1. Do exactly the steps approved.
- **No production step for you, ever.** For anything that runs on a server
  or a shared system, the list ends at handing over the commands. A step that
  only touches the user's own machine (refreshing a locally installed plugin
  or tool) can be yours, when the project's history shows the session doing
  it, and it's listed in the ask like everything else.

## 4. Push and open the PR

- Push the branch (`git push -u origin <branch>`).
- `gh pr create` with a title that says what ships, and a body that says what
  changed, why, how it was verified (the gate and its counts, anything the
  user checked by hand), and anything the deploy needs. If the user has a
  writing-style skill, the PR text follows it. End with any attribution the
  session's instructions require.
- **Projects that don't use PRs** (section 1) go straight to the default
  branch, in this order: switch to it, `git merge --ff-only <branch>`, run the
  gate again there, then push it (that push is the step that goes public, so
  it's in the ask). No PR, no CI wait unless the project runs CI on pushes.

## 5. Wait for CI without babysitting it

- **If the session has a PR monitor** (the Claude desktop app's PR tools),
  bind the PR to it, read its status once, and don't poll. Know what it
  reports: it wakes the session when CI *fails* (with Auto-fix on), not when
  CI passes. So if CI is still running, say so, end the turn with the merge
  as the next step, and merge when the user brings you back: read the status
  again, and merge if it's green. Waiting for a "CI passed" notice means
  waiting forever.
- **Otherwise, one background watcher**, bounded, that ends on every outcome
  (green, red, stuck, timed out), never a loop of foreground checks:
  `gh pr checks <n> --watch --fail-fast` run in the background, or a bounded
  loop on `gh pr view <n> --json mergeStateStatus`.
- **A check stuck "in progress" after its run passed.** GitHub sometimes
  leaves the check-run pending when the workflow run itself shows
  `completed success`, and the PR stays blocked. Confirm it (`gh run view
  <run-id> --json status,conclusion` says completed; `gh pr checks <n>`
  still says pending), give it a few minutes, then re-run that run
  (`gh run rerun <run-id>`), which creates a fresh check.
- **CI fails:** don't merge, don't retry blindly. A real failure goes to the
  `debug` skill; a known flake gets named as one, with its evidence, and the
  user decides whether to re-run. A fix for it is new work on the PR's branch,
  so pushing it gets its own one-line ask, even though the branch's first push
  was approved.

## 6. Merge

- The project's way (section 1). With auto-merge turned off at the repo, a
  squash merge is `gh pr merge <n> --squash --delete-branch`.
- **A fast-forward habit** merges on the user's machine: `git switch
  <default> && git merge --ff-only <branch>`, then the gate again there,
  then the push. Don't use `gh pr merge --rebase` for it; that rewrites the
  commit ids.
- **Stacked pull requests** (one whose base is another's branch): before the
  first merge, repoint each of them at the default branch with `gh pr edit
  <n> --base <default>`, and list that in the ask as its own step.
  Merging the bottom one with `--delete-branch` deletes the branch the one
  above is based on, and GitHub closes a pull request whose base is deleted
  under it. Then merge from the bottom of the stack up.
- Then bring the local default branch up to date (`git switch <default> &&
  git pull --ff-only`) and check the version there is the one you're about to
  tag.
- A merge that isn't a release (a dependency bump, a docs fix, a test-only
  change) stops here. Say so, and skip to section 9 only if a status doc
  should change. One that needed correcting goes to the retro.

## 7. Check the build locally, then tag

**If the project ships an image or artifact,** build it locally before the
tag, from the merged default branch, and check it the way the project's notes
say: that it starts, imports, reports the new version, has its license files,
and whatever else runs without secrets or production config. If Docker
Desktop isn't running, start it (`open -a Docker`) and wait in the background
until `docker info` answers (an until-loop, not a foreground sleep). When
done, make sure no container is left running (`docker ps` empty) and quit it
(`osascript -e 'quit app "Docker Desktop"'`) unless the user wants it on.

**Tag** the way the project does (annotated or lightweight, `v` prefix or
not), on the merge commit, and push the tag:

```
git tag -a vX.Y.Z -m "vX.Y.Z: <what ships>"
git push origin vX.Y.Z
```

**Then wait for the tag's own build** (the image publish, the release
workflow) to finish green. A tag has no PR, so a PR monitor won't see it:
find its run (`gh run list --branch vX.Y.Z --limit 1`) and either watch it in
one background `gh run watch <id> --exit-status`, where the session's rules
allow that, or tell the user how long it usually takes and check it when they
come back. Deploy commands handed over before it finishes produce a pull of
an image that doesn't exist yet ("manifest unknown"), so the commands wait
for it.

## 8. Hand over the deploy

The user runs every production command. Give them, one per code block, in
order:

1. **Point the deploy at the new version**, the way the runbook does it. A
   one-line `sed` is the safest to paste:
   `sudo sed -i 's/^TAG=3\.2\.0$/TAG=3.2.1/' /opt/app/.env && sudo grep '^TAG=' /opt/app/.env`.
   If an editor is needed, it's `vi` (with `:set paste` before pasting a
   block), never `nano`.
   A release that needs a new setting or secret starts with a check
   that it's set, which prints a count and never the value
   (`sudo grep -c '^NEW_KEY=.' /opt/app/.env` should print 1); nothing
   else goes out until it does.
2. **The deploy command** from the runbook. Mention its deploy window if it
   has one ("it refuses 09:00 to 09:15 Pacific") and check the time against it.
3. **How to check it:** the status command, and what they should see (the new
   version, "healthy", other services still up), plus a log tail.
   Then the watch, decided now: what to look at (those, and the thing
   the change touched), for how long (the runbook's window, or 30
   minutes when it has none), and roll back if: a plain condition they
   can read off the output ("any ERROR line in the log", "the bot
   doesn't answer /ping").
4. **The rollback:** the previous version and the command, then one line
   saying what besides the version has to be put back (config, data),
   whether the previous version runs on the changed data, and tried or
   not tried. The previous version is the tag before this one, unless
   what the user pastes shows the server ran another. Tried means this
   session ran a check and saw its exit code (the previous tag and its
   image still exist; the down migration ran on the project's local test
   database); never on production. Otherwise "not tried", with why.
5. **What to try by hand** after it's up, if the change is visible (a
   command to run, a page to look at).

Then wait. The deploy is done when the user says it is ("deployed and
healthy"); if they paste output, read it against what you said they'd see.
If what they paste meets the roll back if condition, say so plainly and
give the rollback command again, in its own block, for them to run. Run
nothing on the server yourself. "Deployed and healthy" before the watch
is over: go on with section 9, and say what's left to watch and until
when.

## 9. Close the loop

- **Status docs:** update whatever the project keeps current (the CLAUDE.md
  status line with the version, date, and rollback; a "current plan"
  pointer; a release-notes or changelog entry if not done in preflight), and
  any memory notes that track the project's state. Commit each where it
  lives (the repo's status docs in the repo, memory notes in their own repo,
  if they're versioned). If the
  project keeps no status docs, say so in a line rather than inventing one.
- **The merged branch:** it is already gone only after a `gh pr merge` with
  `--delete-branch`. After a fast-forward merge, and without PRs, delete the
  local branch (`git branch -d <branch>`, which refuses if it isn't merged)
  and say so; deleting a pushed remote branch is its own ask.
- **Ask before pushing those commits**, in one line ("Push both?"), unless
  the user already said to. Report what's pushed and what isn't.
- **Anything left over** (a check you skipped, a follow-up the release
  surfaced, a date something can be cleaned up) goes in the report, and into
  the project's to-do list if it keeps one.
- **Retro.** Write it as set out under "The retro" below, one line for each
  time the release needed correcting. A ship that needed none writes nothing.

### The retro

Write it wherever the ship ends: after section 9, at section 6 for a merge
that isn't a release, or when the ship stops early. Its append to the file
outside the project needs no ask and isn't a step in section 3's list.

One line for each time the release needed correcting, and only what the steps
didn't catch by themselves:

- a step redone: a push, a merge, a tag or a hand-over command that had to be
  done again
- a dispatched agent's work redone
- anything the user corrected

A step that went right the first time, or anything tried once and corrected on
the spot, is the loop working: leave it out.
Each line names who did the work: the agent, if one was dispatched, and
`ship` for work the session did itself. Never name an agent that wasn't
dispatched. Each line gives a kind word, what it did, what it should have
done, and where it came from:

```
- <agent or skill> [<kind>]: what it did; what it should have done (where it came from)
```

The kind is one of these six words, shown with an example line each. The
examples show the shape, not lines to reuse: write what happened in this run.
When two fit, use the one listed first, so the same mistake gets the same word
each time:

```
- ship [user]: put the release notes in the PR body; the user said this project keeps them in CHANGELOG.md (section 2, the user's answer)
- devops [blocked]: came back BLOCKED for want of the registry's name; should have asked for it first (hand-over dispatch)
- devops [fix-rounds]: its hand-over needed two rewrites, each missing the new secret's check; should have read the settings the release added first (hand-over, rounds 1 and 2)
- ship [misread]: read "merge when it's green" as covering the status-docs push; the user meant the PR only (section 3, the user's answer)
- ship [missed]: pushed the tag before the version bump was committed; should have run the preflight's version check first (section 7)
- ship [didnt-hold]: the first merge was a squash where the project merges with a fast-forward; should have read the history first (section 6, found when the log didn't match)
```

Write what happened, not theories, and no code, file contents, or secrets.
Nothing needed correcting: write nothing, and stop there. When there are lines, they go to one file outside the project, so a repeat shows across projects. There's no build log here, so that file is the only copy. It's `~/.foundry/retro.md`, or the file named by `FOUNDRY_RETRO_FILE` when that's set. The Read and Write tools don't expand a shell expression, so resolve the path first, with one Bash call:

```
F="${FOUNDRY_RETRO_FILE:-$HOME/.foundry/retro.md}"; case "$F" in /*) ;; *) F="$PWD/$F" ;; esac; printf '%s\n' "$F"
```

Read the file at the path it prints (a missing file is fine: treat it as
empty; a long one, read to the end). Find any heading with the same project
and run as the one you're about to write, whatever its date, and the lines
under it: those are already written (a resumed session, or a session that
finished first). Drop them from your lines. None
left: skip the append. Otherwise append the heading and the lines that are
left; a second block under the same heading text is fine, since the file is
only ever appended to. Copy lines as first written, never reworded, or the
check can't tell they're there.

The heading is `## <date> | <project> | ship <what shipped>`. What shipped is the version, or the branch when there's none. The date is today's, from
`date +%F`, as `YYYY-MM-DD`. The project is the name of the repo's top folder
(what `basename "$(git rev-parse --show-toplevel)"` prints), not the subfolder
you're in; outside a git repo, the working folder's name.

Then append, with one Bash call that doesn't lean on the earlier one. Put the
heading and the lines between the `FOUNDRY_RETRO_END` markers, a blank line
first. No line of the entry may be that marker, or the shell would run the
lines after it:

```
F="${FOUNDRY_RETRO_FILE:-$HOME/.foundry/retro.md}"; case "$F" in /*) ;; *) F="$PWD/$F" ;; esac
mkdir -p "$(dirname "$F")" && cat >> "$F" <<'FOUNDRY_RETRO_END'

## 2026-11-30 | my-project | ship v3.1.0
- ship [user]: put the release notes in the PR body; the user said this project keeps them in CHANGELOG.md (section 2, the user's answer)
FOUNDRY_RETRO_END
echo "retro exit=$?"
```

Append, never rewrite: two sessions can finish together, and a rewrite loses
one's lines. The folder and the file are created if they're missing. If the
exit isn't 0, say in the report that the retro wasn't written, and go on.

A repeat is the same agent or skill with the same kind word as an earlier line
in that file (a line this same run wrote before an early stop isn't a repeat
of itself). When a new line is one, the report quotes both lines and offers
to work out a fix with the user through `brainstorm`.

Never edit an agent or skill file yourself, here or in the plugin's install
folder: a fix goes through the user and the repo's own review.

---

## Red flags

| Thought | What to do instead |
|---|---|
| "They said go earlier, so this push is covered" | Only the listed steps are covered. Ask for the rest. |
| "'Done' probably means go ahead" | Ask again in one line. |
| "CI is slow; I'll check every minute" | Use the PR monitor, or one background watcher. |
| "The monitor will tell me when it's green" | It tells you about failures. Hand the merge back to the user's next turn. |
| "The check is stuck; I'll merge anyway" | Confirm the run passed, then re-run it. Never merge past a red or missing check. |
| "The image built in CI, so I'll skip the local check" | The local check runs before the tag, every release the project asks for it. |
| "The tag is pushed; here are the deploy commands" | Wait for the tag's build to go green first. |
| "I'll just run deploy.sh for them" | The user runs production. Hand over the commands. |
| "I'll push the status docs while I'm at it" | Ask first. |
| "The rollback is just the previous tag" | Say tried or not tried, and whether that version runs on the changed data. |
| "It answered once, so it's fine" | Hand over the watch: what to look at, for how long, and roll back if. |
| "One error line is probably nothing" | If it meets the roll back if condition, say so and give the rollback command. |
