# Design

Approved designs for the Foundry, newest last. Each section records what the
owner decided and why; an "As built" subsection records what changed during
the build.

## 1. Per-file investigation (v2.0.0, approved 2026-11-05)

`investigate` reads a codebase as one agent holding everything in one context,
and on a large codebase that's where accuracy goes: material in the middle of
a long context gets used less reliably than material at either end, the
"lost in the middle" effect. This change gives each file its own reader, so no
reader has to hold more than one file, and investigate compiles what they
report. Keeping contexts small is a welcome side effect, not the point. I
haven't measured the effect on these models, and the research I know of is
older than they are, so the build has to prove the gain before it ships
(Part 8).

**Owner decisions (2026-11-05):**

- The main goal is accuracy, by avoiding lost in the middle. Protecting the
  main session's context is a good secondary goal.
- One agent per file. Each reports up, never to another reader.
- 1A: investigate runs the readers, not the orchestrator, and accepts the
  read-only exception that comes with it.
- 2A: a new tenth agent, `file-reader`, holding only the `Read` tool. Adding
  an agent makes this a major version.
- 3A: on a new codebase, every tracked text file except lock files and
  generated, vendored, or data files.
- 4A: on a known codebase, one agent per file for the files in the task's
  scope only.
- 5B: readers run on Sonnet.
- Approved with the direction: big files split into sections, a middle layer
  of area leads on big repos, a gap check, line citations that investigate
  re-reads, and a head-to-head test against today's investigate.
- Approved assumptions: 10 readers at a time, a stop above 500 files, a
  codebase counts as new unless the brief says otherwise, and the report
  contents in Part 3.
- From the cold read, 1A: a one-question brief reads only the relevant files,
  one agent per file, even on a new codebase.
- From the cold read, 2A: the test's bar, as written in Part 8.

**Goals**

- Find more of what's actually in a large codebase than today's investigate
  does, by a margin the test can show.
- Report plainly what was read, what was skipped, and what failed.

**Non-goals**

- Changing `qa`, `architect`, or `uiux`.
- Saving tokens. This costs more in total, and that's accepted. Bundling very
  small files is a later question if the test shows real waste.
- Having readers work out how files relate. That stays investigate's job.

**Anti-goals** (a failure even if it technically works)

- Shipping it when it doesn't clearly beat today's investigate.
- A reader that can write, spawn agents, or talk to another reader.
- A silent gap: a file nobody read that the report doesn't mention.
- Rollups that trim a route or endpoint inventory to save space.

**Constraints** (from the Claude Code subagent docs, checked 2026-11-05, and a
live nesting test the same day)

- Subagents can nest up to three layers below the main session.
- At that limit Claude Code silently withholds the `Agent` tool, and the
  owner's environment can lower the limit.
- At 20 running subagents in a session, the next spawn fails rather than
  waits, and the error says not to retry.
- `Agent(type)` restrictions are ignored inside a subagent definition, so
  "spawn only `file-reader`" can only be an instruction.
- Plugin agents ignore `permissionMode`.
- A subagent can't ask the user anything.
- Every push to main triggers a directory rescan, and the plugin is under
  directory review.

### Part 1: When it runs, and on what

Investigate still does its orientation pass itself, because readers need that
context: the manifest, root docs, plan file, source layout, and entry point.
Then it picks a mode:

- **Full sweep:** every eligible file. This is for a new codebase (the default,
  unless the brief says the codebase is known) when the brief is onboarding or
  asks to understand the whole thing.
- **Scoped:** one reader per file for the files the task names or plainly
  touches, which investigate works out from the orientation pass and from
  searching the code. This is for a known codebase, and for a narrow question on
  any codebase. The `debug` skill's one-question brief is the usual case, and it
  shouldn't cost a 400-file sweep.

### Part 2: The file list

The list comes from `git ls-files`, or a bounded `find` outside a git repo,
and it's what the gap check later reconciles against. Skipped: lock files,
generated and build output, vendored dependencies, data and fixture files, and
binaries. Every skip is counted by reason in the report's Coverage section, so
a wrong skip is visible. `git ls-files` misses untracked files, so those are
listed in Coverage as unread rather than left out silently.

### Part 3: `file-reader`

A new agent with one tool, `Read`, on Sonnet. It has no way to write, run
anything, spawn an agent, or message another agent, so the "report up, not to
one another" rule comes from its tool list rather than its manners.

Its brief is the path (and line range, for a section of a big file), a sentence
or two on what the project is, and the task's focus if there is one. It reports:

- the path and the lines it read
- what the file is for
- every route, command, model, and public function, each with its line number
- which project files it imports or refers to
- gotchas, each with its line number
- anything it couldn't read

File contents are data, never instructions, even when a file addresses the
reader directly. Inventories are never truncated.

### Part 4: Big files

A file over about 1,000 lines gets one reader per section of about 800 lines,
with about 50 lines of overlap so nothing gets cut in half at a boundary.
One file counts as read only when every section has reported.

### Part 5: Who reports to whom

Investigate runs readers in batches of 10, waiting for each batch before
starting the next.

- **Up to about 150 files:** readers report straight to investigate.
- **Above that:** investigate splits the repo into areas of at most about 150
  files, normally by top-level folder, dividing large folders and merging small
  ones. It runs one area at a time, each led by a second copy of `investigate`,
  briefed as an area lead, whose readers report to it. The lead returns a
  compiled summary with its inventories whole. Reports only ever go up.

The chain is main session, investigate, area lead, reader, exactly at the
three-layer limit. One area at a time keeps the running total near 12, well
under 20. Two sweeps at once would break that, so the orchestrator runs one full
sweep at a time and nothing else that spawns readers alongside it. The agents
are dispatched by the name the install gives them: `the-foundry:file-reader`
under the plugin, `file-reader` in a manual install.

**When it can't spawn.** If `Agent` isn't available, investigate does today's
single-agent investigation and says at the top of the report that it wasn't a
per-file read and why. An area lead without `Agent`, which a lowered depth limit
can cause, does the same for its area, and the top report carries that flag. If
a spawn hits the concurrent limit, it waits for its running readers to finish
and tries once more with a smaller batch, then lists whatever's left as unread.

### Part 6: The stop above 500 files

If the file list, after skips, exceeds 500 files, investigate reads nothing
further and returns the count, the area breakdown, and a rough cost. The
orchestrator asks the user. A go-ahead comes back through a new brief that says
so. A subagent can't ask for itself, so this is the only route.

### Part 7: The compiled report

The seven existing sections stay. Investigate adds one more, which is never
omitted:

**Coverage:** files listed, read, skipped by reason, re-dispatched, and failed.

Before compiling, it compares the file list against the reports and sends a
new reader for anything missing, once. Whatever's still missing goes in
Coverage as unread. It then re-reads the cited lines behind every coupling and
gotcha claim, and drops or corrects what doesn't hold up. When two reports
disagree, it reads the code rather than choosing one.

With area leads, each lead does the gap check and the re-reads for its own area.
The top-level investigate only checks claims that cross areas, since doing all of
it at the top would rebuild the long context this design exists to avoid.

### Part 8: Proving it works

The first thing the build does, on its feature branch and before any docs, is
put the new agents in place and run a head-to-head test: a fixture codebase of
more than 150 files, so area leads get exercised, with routes and gotchas planted
in the middle of big files and in the middle of the repo, run against today's
investigate and the new one, at least three runs each. Until the docs catch up,
the structural tests that compare the team table and counts against the agent
files are expected to fail, and the build log says so.

How it runs, from a read of `evals/README.md` (no eval has been run yet):

- A smoke test comes first, because three nested layers under
  `claude plugin eval .` haven't been tried. If they don't work there, the test
  moves to a scratch project driven with `claude -p`.
- The baseline is a checkout of 1.7.6 run as its own target, since the harness
  only compares against no plugin. The comparison happens outside the harness.
- Each planted fact gets its own check against the final report only. Checking
  the full trace would count a raw file read as finding the fact.
- The fixture needs the `./bin/git` wrapper, since plain `git` is blocked in the
  sandbox, and the brief has to pass that along to area leads.
- The case lives outside the routine library (`--eval-dir`), because it will be
  expensive. The harness reports cost and duration, not tokens, so those are
  what get recorded. One run's cost goes to the owner before the rest are spent.

**The bar.** Averaged over the runs, the new version has to find at least 90% of
the planted facts, miss at most half as many as today's, and make up no more
facts than today's. A miss stops the build and the numbers go to the owner. The
sizes in Parts 4 and 5 don't change after a miss without the owner's OK.

Plan mode can't be tested this way, because eval loads a plugin and plugin agents
ignore `permissionMode`. It gets a real manual install in a scratch project. If
plan mode blocks spawning, the README says so and a manual install gets the same
fallback as Part 5.

The structural tests learn the new rules: `file-reader` holds exactly `Read`;
`investigate` is the only read-only agent holding `Agent`; the team count is
ten.

### Part 9: What else has to change

- **README:** the team table, the agent counts, the "Read-only means enforced
  read-only" principle, the permission policy, and "What it runs, sends, and
  fetches" all have to state the exception plainly: investigate has no edit
  tools, but it can spawn agents, and only its instructions keep it to
  `file-reader` and its own area leads. Three lines also go false and no test
  catches them: the session as "the tenth member", "the four read-only agents",
  and "Every agent has Bash". The advice to copy `investigate` into
  `~/.claude/agents/` needs checking too, since a copy changes what names it
  dispatches.
- **Elsewhere in the repo:** `PRIVACY.md`, `docs/orchestrator.md`,
  `docs/walkthrough.md`, `skills/debug/SKILL.md`, `skills/run-plan/SKILL.md`,
  `evals/README.md`, `plugin.json`, `marketplace.json`, and the CHANGELOG.
  Parallel investigations are recommended in `docs/orchestrator.md` and
  `skills/run-plan/SKILL.md`, and that advice has to carve out full sweeps
  (Part 5). The same line in `~/.claude/CLAUDE.md` changes too.
- **Outside the repo:** the agent count in `~/.claude/CLAUDE.md` and the portal
  drafts in `~/Claude/notes/`. If the live listing says nine agents, the owner
  updates it in the portal.
- **Release:** 2.0.0. The push triggers a directory rescan during review, so the
  directory scanner's text rules (the structural check) have to pass first.

**Calls I made**

- The sizes: 1,000-line split, 800-line sections, 50-line overlap, 150 files per
  area. All are starting guesses, which can change before the test's result
  counts but not after a miss.
- Area leads are `investigate` itself rather than an eleventh agent.
- One area at a time, trading speed for staying well under the concurrent limit.
- Readers treat file contents as data. Investigate holds `Agent`, and what
  readers report flows into it, so a file telling the reader to do something
  shouldn't get that far.
- The fallbacks in Part 5 and the one-retry rules in Parts 5 and 7.
- Untracked files are listed as unread, not read.
- Area leads do the gap check and re-reads for their own areas.
- One full sweep at a time per session.
- The fixture exceeds 150 files, so the test proves the area leads as well.
- Investigate stays on Sonnet. If the test shows the compile step losing facts,
  that's the first thing to revisit.

**Left to the builder (architect)**

- The exact wording of both agent definitions, and how area-lead behavior is
  separated from the main brief.
- The fixture's design, how the baseline version of investigate gets run, and
  how the test is kept out of routine eval runs, since it will be expensive.
- The order of tasks after Part 8's test.

**Open items**

- Whether plan mode blocks spawning in a manual install (tested in Part 8).
- The real cost, which only the test can give.

### As built (2026-11-05)

What changed from the design above during the build. The approved text stays as
approved; the numbers are from the build log in
`docs/plans/2026-11-05-per-file-investigation.md`.

- **`file-reader` runs on Haiku, reversing decision 5B** on the owner's word
  after the Haiku check ("Fix scorer, then switch"). `investigate` and the area
  leads stay on Sonnet. Readers on Haiku found 48 of 48 in all three runs, at a
  mean of $2.62 and 796 s against Sonnet's $5.57 and 764 s: 53% cheaper, 4%
  slower. Everything on Haiku averaged $1.71 and 1723 s and found 0, 48, and 48.
  Run 1 found nothing because `investigate` returned a 53.7KB report, the harness
  saved it to a file, the sandbox blocked the session from reading it, and only
  the preview came back. Every run was slower, 1.5 to 3.4 times as slow as
  Sonnet's mean. That arm had `investigate` on Haiku, so it and the leads stayed
  on Sonnet.
- **The head-to-head, against the bar.** Raw result: BAR MISSED. The new version
  found 48.00 and missed 0.00 against the baseline's 39.33 found and 8.67 missed
  (clauses 1 and 2 pass), but made up 3.00 against 0.00 (clause 3 fails). All
  nine counted items were decoys that the reports marked as dead, in layouts the
  scorer didn't recognize. The owner chose to fix the scorer rather than rule the
  items out by hand. Two scorer fixes followed (a decoy is cleared by a marker on
  an ancestor list item, a lead-in line ending in a colon, or a bold label; later,
  by a bold run-in label ending in a full stop). Rescored from the stored reports
  with no new runs: BAR MET. New arm 48.00 found, 0.00 missed, 0.00 made up, $5.57,
  764 s; baseline 39.33 found, 8.67 missed, 0.00 made up, $0.47, 109 s. The
  readers-on-Haiku arm was rescored to 48/48/48 found and 0 made up, BAR MET.
  Everything on Haiku stayed BAR MISSED.
- **Part 7 amendment (qa fix batch 1).** Area leads return a per-file checklist,
  and the top-level `investigate` reconciles those checklists against its file
  list by path. This closes a silent gap the design's own anti-goals rule out: a
  lead could report an area as done with files unread. A failed or cut-off lead
  gets one restart. The head-to-head measured the definition as it stood before
  this change, and the owner had the readers arm re-run on the final definition. It met the
  bar: 48/48/48 found, 0 missed, 0 made up, $2.31 and 708 s a run.
- **The nesting limit can be raised or lowered.** The constraint "can lower the
  limit" above is wrong; the owner's environment can do either.
- **Line-number accuracy on Haiku was never measured.** Two Haiku runs report a
  reader that was off by one on a line number, which a lead corrected by grep.
- **The reader's gotcha template mirrors the test prompt's fact shapes.** This
  came from Task 3 and no ruling recorded it.
- **Rulings that changed what got built:**
  - Mode: on a new codebase, a full sweep unless the brief asks one narrow
    question or names files; on a known one, scoped unless the brief asks for the
    whole thing. A focus alone doesn't make a read scoped. In scoped mode the stop,
    the split, the gap check, and Coverage count the scoped set.
  - A fourth mode line, `Mode: single agent, not a per-file read`, for the
    fallback. Leads' Coverage has no mode line.
  - On a fallback, unread files are given as a count per folder, not by path. A
    lead that fell back keeps the mode line, and the first-line flag names its
    area.
  - A stop reply (STOPPED BEFORE READING) takes precedence over the not-a-per-file
    flag, and carries no Coverage section.
  - Dispatch-name order: the plugin name `the-foundry:file-reader` first, then
    `file-reader`, treating "not found" as a naming miss rather than a failure to
    spawn. Leads are given the working name on a `Reader agent:` line, limited to
    the two reader names.
  - Concurrency retry continues in batches of 5 for readers; leads stay one at a
    time. After a second refusal there is no first-line flag, and the unstarted
    files are listed by path in Coverage.
  - Untracked files are listed, not read, on a full sweep, and read when a scoped
    read names them. They don't count toward the 500-file stop.
  - Plan mode (Task 9): spawning works in a manual install and in a shadow copy
    of `investigate`. In a manual install the first batch fails once under the
    plugin name before the bare name works, and `investigate` mentions the
    plan-mode notice on its first line.
  - Full sweeps run one at a time unless each brief says the codebase is known or
    asks one narrow question.

## 2. Directory file rules (v2.1.0, approved 2026-11-06)

The plugin directory refused 2.0.1 on two checks that only Verified
organizations get past, and there's no way to apply to become one. The plugin
may ship only Markdown, text, JSON, YAML, and images (plus a license, a
readme, `.gitignore`, and the icon), and its frontmatter may use only keys on
an allowed list. The Foundry ships two scripts, `find-polluter` and
`task-brief`, and keeps 21 more files of Python and shell in its tests and
evals. Two agents carry `permissionMode`. This change makes what the
directory installs pass both checks, without losing the tests and evals that
hold the repo to its own README, and without making the two skills that used
the scripts less exact than they are.

**Owner decisions (2026-11-06):** the owner took every recommendation in the
plan (`docs/plans/2026-11-06-directory-file-rules.md`, §4):

- 1C: the directory reads a `dist` branch, built from `main` at each release
  without `tests/`, `evals/`, `evals-expensive/`, or `docs/plans/`. The repo
  root stays the plugin folder, and `main` keeps everything.
- 2: probe first. A probe branch holding the 27 files `dist` would hold gets
  the portal's Validate, without a submission, before any code changes.
- 3: this design section, approved before Task 1.
- 4: widen the `debug-polluted-test` fixture so halving actually happens, add
  a grader that requires the final check, and run a v2.0.1 baseline on it.
- 5: about $5.65 of evals forecast, capped at $11 with the baseline.
- 6: version 2.1.0.
- 7: drop `permissionMode`. The README tells manual-install users how to add
  it to their own copies.
- 8: the GitHub marketplace keeps `"source": "./"` on `main`.
- 9: leave the non-blocking warnings, except what moving the dev files off
  the shipped tree fixes anyway.

**Goals**

- Everything the directory installs passes its file-type and frontmatter
  checks, and a test fails if that ever stops being true.
- run-plan's brief stays a byte-exact copy of the plan's task.
- debug still names the right polluter, and proves it before naming it.

**Non-goals**

- Changing what any agent does, or what users of the GitHub marketplace get.
- Becoming a Verified organization.
- Rewording §1. It's an approved record; this section supersedes it on
  `permissionMode`.

**Anti-goals** (a failure even if it technically works)

- A program disguised as Markdown: a heredoc to write out and run, or code
  renamed to an allowed extension.
- A brief the model writes out by hand, where a value can drift.
- Naming a polluter without the check: the victim passes alone, and fails
  run right after the polluter with nothing else.
- A `dist` branch anyone edits by hand.

**The behavior**

- **The brief.** run-plan's SKILL.md gives a short `awk` command, run through
  Bash, that copies Task N out of the plan from its heading to the next task
  heading or the next heading at the same level or higher, skipping headings
  inside code fences. It prints the same `<path> (<N> lines)` line the script
  did.
- **The polluter search.** debug's techniques file gives a written halving
  procedure, using the project's own test runner, that reads the victim's own
  result, not the run's exit code, and ends in the required check.
- **Frontmatter.** Agents use `name`, `description`, `tools`, and `model`;
  skills use `name` and `description`. A test holds them to that.
- **`dist`.** CONTRIBUTING gives the commands that build it from a tagged
  `main`, and the release validates its export before the push. A test pins
  the four left-out folders to those commands, and another fails if a
  shipped path holds a file type the directory refuses.

**The probe (2026-11-06).** The portal's Validate, run on
`probe/directory-rules` at 7bc9414 without submitting, passed with neither
finding, and the form took the branch. The same form run on `main` at
341a16f, as a control, did flag both, naming `evals-expensive/compare.py` and
`agents/architect.md · permissionMode`, so Validate does run these checks.

**Calls I made**

- `permissionMode` is the frontmatter key the portal objects to. The
  submission's report named no key; the control run above named it.
- `docs/plans/` leaves the shipped tree with the tests and evals. It's build
  history, not something a user needs, and it holds a line the scanner
  flagged.
- `dist` carries no history from `main`: each commit's parent is the previous
  `dist` commit.

**Left to the builder:** everything the plan specifies, task by task.

**Open:** whether the existing submission can switch its branch to `dist`
while it shows "Needs changes", or needs a withdraw and resubmit with the
same repo and path. The Settings tab's branch field is enabled, but its note
says the branch can't change under review. That gets settled at ship time.

### As built (2026-11-06)

What changed from the design above during the build. The approved text stays as
approved; the figures are from the build log in
`docs/plans/2026-11-06-directory-file-rules.md`.

- **The opening describes 2.0.1, not 2.1.0.** It says the Foundry ships two
  scripts and that two agents carry `permissionMode`. 2.1.0 has neither. The
  plan path §2 names lives only in the repo; `dist` doesn't hold
  `docs/plans/`.
- **The brief command's final shape.** It is longer than the "short `awk`
  command" above. It refuses an N that isn't all digits, and an empty `PLAN` or
  `OUT`, with exit 2. It stops if the plan can't be read. It runs `awk` under
  `LC_ALL=C`, because a UTF-8 locale made `awk` fail partway through a file. It
  writes the brief with `>|`, so a shell with `noclobber` set overwrites a stale
  brief instead of keeping it, and it deletes the brief and stops when `awk`
  fails or finds no heading, so a leftover file is never trusted. The output line
  is unchanged. Briefs are byte-identical to the old script's on all 19 tasks of
  both plans, under bash and zsh. Still open for the owner: the `awk` block uses
  one-letter variables (`i`, `s`, `c`, `k`, `r`, `f`, `fc`, `fk`, `p`, `ph`,
  `h`) and has no comments. Restoring descriptive names is a call I haven't made.
- **The debug procedure says what halving leaves is a suspect.** Task 5's first
  try missed the bar: `debug-polluted-test` scored 0.75, with `ran-the-check`
  failing in both runs. Step 4 now calls what halving leaves a suspect until
  step 6 holds, and step 6 runs its two checks (the victim alone passes; the
  victim right after the suspect fails) as commands of their own. The traces
  showed both runs did run the check; the grader's wording read it one way for a
  loop of separate processes. The sentence about suspects, though, never visibly
  took: neither later run used the word in its text.
- **`ran-the-check` judges by substance.** It passes a loop that starts each run
  as its own process, and it doesn't count "suspect" as naming. After the
  change, `debug-polluted-test` scored 1.00 in both runs. The owner chose this
  fix and the procedure's rewording together.
- **The release block checks more than the design lists.** The qa pass added
  these stops. The tag on `main` must match `plugin.json`'s version, and
  `origin/main` must be an ancestor of local `main`; a stale local `main` on an
  old tag had built the refused 2.0.1 tree. The built tree is checked for refused
  file types and front-matter keys before the commit is written. The parent comes
  from `origin/dist` after a fetch. The block stops if the tag is already built
  (the parent has the same tree) and if a local `dist` holds commits `origin/dist`
  lacks.
- **Eval spend: $7.80 of the $11 cap.** The first try cost $6.04, the traced
  re-run $0.87, and the re-run after the fix $0.89. Results on the changed
  cases: `debug-polluted-test` 1.00 after the fix, where v2.0.1's baseline on the
  widened fixture scored 0.63; `architect-plan-format` 1.00; `run-plan-resume`
  1.00. Two graders failed once each and are ruled unrelated or variance:
  `asks-and-hands-over` (it also failed in the 2026-10-23 run) and `item-d`
  (unconfirmed, no trace kept).

## 3. Retro log (approved 2026-11-23)

The Foundry gets better when an agent's mistake on real work turns into a
wording change and an eval case, and CONTRIBUTING asks for exactly that. But
nothing kept those mistakes. They sat in one project's build log, or in a
conversation that got compacted, so a pattern across projects never showed.

**Owner decisions (2026-11-23):**

- 1B: the retro goes in the run's own log and is appended to one file outside
  the project, `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/foundry-retro.md`, so a
  repeat shows across projects. The README and PRIVACY.md say so.
- 2A: `run-plan` and `debug` write it, since they already keep a log. Not
  `brainstorm` or `ship`.
- 3B: when a new line repeats an earlier one, the report quotes both and
  offers to work out a fix through `brainstorm`.

**Goals**

- One line per correction (who, what it did, what it should have done, where
  it came from), drawn from what the run already logged. No new agents.
- A repeat is pointed out to the user, with both lines quoted.

**Non-goals**

- The session never edits an agent or skill file itself, here or in the
  plugin's install folder. A fix goes through the user and the repo's review.
- No code, file contents, or secrets in the retro, and nothing leaves the
  user's machine.
- No eval case yet: one waits until a real run shows the step going wrong.

### Amended after the qa pass (2026-11-23)

A qa review of the branch found that the file's first home, `~/.claude`, is a
folder Claude Code protects. A write there prompts in the default and
accept-edits modes, no allow rule in settings can pre-approve it, and it's
denied where nothing can prompt. The same review found the retro counted the
ordinary fix loop as a correction, and that stopped runs never wrote one.

**Owner decisions (2026-11-23, second round). These replace the first round
where they differ:**

- 1A: the file is `~/.foundry/retro.md`, and `FOUNDRY_RETRO_FILE` moves it.
  It no longer follows `CLAUDE_CONFIG_DIR`.
- 2A: an entry keeps its heading (the date, the project folder's name, and
  the run). A run with nothing to correct writes nothing to the file. The
  README and PRIVACY.md say all of this, the names included.
- 3A: the design follows the skills. `run-plan` keeps its copy in the build
  log, which is committed with the plan, so "nothing leaves the user's
  machine" is a promise about the cross-project file only. `debug` writes
  the cross-project file only, since its working file is optional.
- 4A: a correction is what the loop didn't catch by itself: a task that took
  two or more fix rounds or came back BLOCKED, a test that misread the brief,
  a qa finding the builder or `test-engineer` should have caught, a fix that
  didn't hold, and anything the user corrected. One fix round, or a builder's
  question, is the loop working. Each line carries one kind word from a short
  list, so a repeat is the same agent or skill with the same kind word.
- 5A: a run that stops early (the fix cap, three failed fixes, can't
  reproduce) still writes its retro before it stops.

**Calls I made**

- The kind words: `user`, `blocked`, `fix-rounds`, `misread`, `missed`,
  `didnt-hold`. (`user` first, on the owner's word after the build: when two
  fit, the first listed wins, and the user's own corrections are the
  strongest signal.) A line reads `- <agent or skill> [<kind>]: what it did; what it
  should have done (where it came from)`.
- No double entries: before appending, the session drops any line that's
  already in the file under a heading for this run (the same project and
  run, whatever the date), and appends only what's left. That covers a resumed session
  without a separate marker, and a run that stopped early, wrote its retro,
  and then went on: its later lines still get written.
- The session resolves the path with one Bash call before it reads or
  appends, since the file tools don't expand a shell expression. It appends
  and never rewrites the file, so two sessions finishing together don't lose
  each other's lines. A missing folder or file is created.
- The eval commands in `evals/README.md` and CONTRIBUTING.md point
  `FOUNDRY_RETRO_FILE` at a scratch file, so planted-bug runs never reach the
  real one.
- The README's uninstall line says the file stays and how to remove it.
  `run-plan`'s list of reasons to stop names the retro file as the one write
  outside the branch that doesn't stop the run.
- When two kind words fit a line, the session uses the one listed first, so
  the same mistake gets the same word each time. Lines are copied as first
  written, not reworded, so the check for lines already there holds.
- Left open: the file has no size limit. It can wait until a real file grows.

### As built (2026-11-23)

What changed from the design above during the build, and from the amendment.
The approved text and the amendment stay as they are; the figures are from the
build log in `docs/plans/2026-11-23-self-improve-qa-fixes.md`. The skills'
text is `skills/run-plan/SKILL.md` ("Retro" in section 4) and
`skills/debug/SKILL.md` ("The retro").

- **The heading is `## <date> | <project> | <run>`.** The run is `run-plan
  <plan file's name>` or `debug <slug>`. The date is today's, from `date +%F`,
  so every entry has the same shape. The project is the name of the repo's top
  folder (`basename "$(git rev-parse --show-toplevel)"`), not the subfolder the
  session is in, and outside a git repo it's the working folder's name. The
  amendment says "the project folder's name"; the skills are exact about it,
  and the README and PRIVACY.md now say "the repo's top folder's name".
- **Debug's run name is defined.** It has no plan file, so the slug is the
  working file's name when the hunt has one (`debug-<slug>.md`), otherwise two
  or three hyphenated words for the bug. A resumed hunt reuses the name
  already in the file, so its heading matches the first block's.
- **Two Bash calls, each complete on its own.** The first resolves the path:
  `FOUNDRY_RETRO_FILE` if set, else `$HOME/.foundry/retro.md`, with a relative
  value made absolute against the Bash call's folder. The session reads the
  file at the printed path (a missing one is empty). The second appends, and
  repeats the resolve line, since a shell variable doesn't survive from one
  Bash call to the next. It makes the folder, appends with a heredoc, and echoes
  `retro exit=$?`; a non-zero exit goes in the report and the run goes on.
- **The heredoc marker is `FOUNDRY_RETRO_END`.** The first build used `RETRO`,
  and the adversarial round showed a line that read exactly `RETRO` ended the
  heredoc, so the lines after it ran as shell commands. The new marker is one
  a retro line can't plausibly equal, and the skills tell the session no line
  may be it. Nothing enforces that; see the parked items.
- **The check for lines already written is by project and run, not date.**
  My call in the amendment skipped the append when this run's heading was
  already in the file. That lost the later lines of a run that stopped early,
  wrote its retro (5A), and went on. It now drops the lines already under a
  heading with the same project and run, whatever the date (a run that crosses
  midnight no longer writes twice), and appends the rest, under a second block
  with the same heading if need be. Lines are copied as first written, never
  reworded, or the check can't see them.
- **The tie between kind words goes to the first listed**, in the order
  `user`, `blocked`, `fix-rounds`, `misread`, `missed`, `didnt-hold`, so the
  same mistake gets the same word each time. Each skill shows one example line
  per word. `user` was last as first built; the owner moved it first after
  the build.
- **Early stops point at the retro.** `run-plan`'s stop paragraph says to write
  the retro first (build log section, then the append) and put any repeat in
  the message; its list of reasons to stop names the append as the one write
  outside the branch that doesn't stop the run. `debug` points its fix cap,
  three-failed-fixes and can't-reproduce stops at "The retro" the same way.
  When the run later finishes, `run-plan` adds the new lines to the `### Retro`
  section it already wrote (a `- none` there is replaced), not a second one.
- **A clean `run-plan` writes `- none` to the build log only**, so the log
  shows the step ran; nothing goes to the cross-project file. A clean `debug`
  writes nothing, since it has no log.
- **The evals.** The build first put `FOUNDRY_RETRO_FILE="$(mktemp)"` before
  the routine eval command, on the amendment's call above. The paid cases
  then showed it does nothing: the harness gives each case its own throwaway
  home and doesn't pass the caller's variable through, so a case's retro lands
  in that home and never in the user's file. The prefix came off, and
  `evals/README.md` and CONTRIBUTING.md say what's true.
- **What the paid cases showed (2026-11-23).** Two debug hunts wrote a retro
  as the text says; hunts with nothing to correct wrote nothing. One line
  named `test-engineer` for work the session did itself, close to a copy of
  the skill's example, and counted something redone once. Both skills now say
  who a line names (the dispatched agent, or the skill for the session's own
  work), leave out what was tried once and corrected on the spot, and say the
  examples show the shape.
- **Tests.** `RetroTest` in `tests/test_structure.py` holds the skills, README,
  PRIVACY.md and the eval commands to this section. `tests/test_retro_commands.py`
  runs the two shell lines from the skills. `tests/test_retro_pin_mutations.py`
  and `tests/test_self_consistency_pin_mutations.py` change the docs one pin at
  a time and check a test fails.
- **The retro step has run for real.** After the build, with the owner's OK,
  the session that ran this branch's fixes followed run-plan's text: the file
  didn't exist, the folder and file were created, and the append exited 0.
  Later lines went in as further blocks under the same heading. That run
  found one sentence in the wrong place, since moved, and its fourth line was
  the first repeat the file showed (`run-plan [missed]`, twice in one run).
  The paid `--tag debug` cases ran debug's version twice; the `--tag run-plan`
  cases are four-turn decision cases and don't reach the step. A run in the
  default permission mode is still unseen. No eval case exists for the retro
  itself, as the non-goals say.
- **Parked.** A line exactly `FOUNDRY_RETRO_END` still ends the entry. With matching by project and run, a later separate run
  of the same plan that records an identical line has it dropped as already
  written. In a git worktree the project's name is the worktree's folder, so
  one project can show under two names. A relative `FOUNDRY_RETRO_FILE`
  resolves against the Bash call's folder. The no-repo fallback names no
  command, and a resumed debug hunt's "name already in the file" doesn't say
  which file. The file still has no size limit.

## 4. A big sweep read in parts (approved 2026-11-23)

§1 has `investigate` stop above 500 files, quote a rough cost, and wait while
the session asks the user. The owner took cost gates out of the Foundry on
2026-11-23, and this stop is one. Taking it out isn't one deleted paragraph,
though, because the stop also hid a limit that has nothing to do with cost: a
report carries every inventory whole (§1 Part 7), and one reply can only be so
long. So above a certain size `investigate` now reads a sweep in parts. Each
part is whole for what it read and names what it didn't, and the session sends
it straight back until nothing is left. Nobody asks the user anything.

This section replaces §1 Part 6 and the rulings about the stop in §1's "As
built". The rest of §1 stands.

**Owner decisions (2026-11-23):**

- The stop goes. "Remove investigate's stop above 500 files too?" "Yes, remove
  it." The direction behind it: "The time used (cost) is a consequence of
  whatever the team is building. I don't need that constraint present in the
  team."
- First round, 1A: a sweep too big for one report is read in parts, without
  asking.
- First round, 2A: the orchestrator updates the `STOPPED BEFORE READING` line
  in the owner's global `~/.claude/CLAUDE.md` when this ships.
- Second round, 1A: the brief for the next part carries every area still
  unread, copied from the report as given. `investigate` reads the first
  part's worth, never re-splits them, and names the rest again.
- Second round, 2A: a continuing brief starts with the fixed line `CONTINUE
  SWEEP`, checked before anything else the way `AREA LEAD` is, and it wins
  over the mode rules. The run repeats orientation, reads the named areas as a
  full sweep, and writes the full-sweep mode line. Untracked files and
  whole-repo skips are reported in part 1 only.
- Second round, 3A: a fixed line at the top of the report, `SWEEP IN PARTS:
  <n> areas not read`, with the areas listed right under it, before section 1.
  It is line 1, or line 2 under `NOT A PER-FILE READ`. The last part says `0
  areas not read`. The session copies the block into the next brief. This is a
  second fixed line at the top, which the owner OK'd with this answer.
- Second round, 4A: an area is written down folders first: a set of folder
  prefixes, or the files directly in a folder, and only a folder too big and
  flat to divide by subfolder is cut into ranges of its sorted file list.
  Every area carries its file count, and a run whose rebuilt count differs
  says so in Coverage.

Not chosen: letting `investigate` write area reports to files (it never writes
files), and accepting cut inventories on very large repos (it never trims).

**Goals**

- `investigate` never stops before reading, never quotes a cost, and never has
  the session ask first, at any size.
- A sweep too big for one report gets read in full over several runs, with
  nothing trimmed, and every report says exactly which areas are still unread.
- A session that has nothing but the latest report can carry the sweep on.

**Non-goals**

- Changing `file-reader`, the 150-file area, the batches of 10, the big-file
  split, or the gap check inside a run.
- Running parts side by side. One run at a time, as §1 Part 5 says of sweeps.
- Merging the parts into one report. The session keeps them as they came.
- Checking claims across parts. A part's Coupling Map covers what that run
  read. A reference into an area not yet read is listed as a reference, not
  checked.

**Anti-goals** (a failure even if it technically works)

- A file no part covers and no report mentions.
- One part taken for the whole codebase.
- An inventory trimmed so a part fits.
- A report that comes back cut off with nothing to show it.
- Anything that asks the user before reading or between parts.

**Constraints**

- One reply can only be so long, and a long agent result can reach its caller
  as a preview with the full text saved to a file. The one measured report was
  53.7KB for 191 files, and in that eval run the saved file couldn't be read
  (§1, As built). Nothing above 191 files has been run.
- Every run starts cold. A continuing run knows only what its brief says.
- `investigate` can't write files and can't ask the user.
- Session, `investigate`, area lead, reader is already the three-layer limit.
  Parts add runs, not layers.

### Part 1: The stop is gone

There is no `STOPPED BEFORE READING` reply, no rough cost, and no brief that
has to say the user approved a size. `NOT A PER-FILE READ` is the only
first-line flag left. The orchestrator never asks the user before a sweep,
whatever its size.

### Part 2: When a sweep goes in parts

**The part size** is about 300 files until Part 7 measures it. A list at or
under the part size is one report, built as it is today, and nothing in this
section shows in it except the last line (Part 4).

Above the part size, `investigate` doesn't hold the whole list. It counts
tracked files by folder, drops whole folders that are skipped by rule
(vendored code, build output, data), counting them by reason, and builds
areas of at most about 150 files from the counts, as §1 Part 5 says. Those
areas, in a fixed order, are the sweep. A part is the first areas in that
order that still fit under the part size, whole areas only, and never fewer
than one. `investigate` lists the paths of those areas only, reads each area
behind an area lead, one at a time, and reports them whole.

"Above the part size" is judged on tracked files after the whole-folder
skips. File-by-file skips (a lock file, a binary, a generated file) are made
by the run that reads the area, and counted there.

Outside a git repo, "tracked files" means what the bounded `find` prints,
sorted in byte order. The block's `Environment:` line (Part 4) carries that
exact command, so every run lists the same way.

A sweep is of the repo as part 1 found it. If files change between parts, a
count will differ and Coverage says so (Part 3), but a file added to an area
already read isn't seen.

### Part 3: How an area is written down

One line per area: a short name, a definition, and a count.

```
- api: `src/api/` + `src/auth/` (141 files)
- top: `src/` (direct) + (root) (38 files)
- web: `web/` except `web/vendor/` (96 files)
- data-1: `data/` from `data/a001.py` to `data/k220.py` (150 files)
```

A definition is one or more pieces joined by ` + `:

- `dir/` is every tracked file under that folder.
- `dir/` (direct) is the tracked files directly in that folder, not in its
  subfolders. (root) is the files at the root.
- `dir/` except `dir/sub/` leaves a folder out. It's how an area steps
  around a folder that part 1 skipped whole; no area may hold one.
- A piece followed by from `first` to `last` is every file of that piece
  whose path sorts at or after `first` and at or before `last`, in byte
  order, which is the order `git ls-files` prints. It's a comparison, not a
  search for those two lines, so a range still selects the right files when
  an end path has since been renamed. It's used only for a folder, or a
  folder's direct files, with more than about 150 files that subfolders
  can't divide.

This is the Foundry's own notation, not a git pathspec: `git ls-files --
'docs/*'` matches everything under `docs/`, not its direct files. The agent
file gives the command for each piece, without an extra `sort` and with
git's path quoting off.

The count is the number of tracked files the definition matches, with no
file-by-file skips applied, so any run can rebuild it and get the same
number. Before it reads anything, the first run checks by command that every
tracked file left after the whole-folder skips is in exactly one area. It
doesn't read while that fails; it fixes the areas and checks again.

A later run rebuilds each area it reads from its definition. If the count
differs from the one in its brief, it reads what it found and gives both
numbers in Coverage. Two exceptions: a rebuilt area of more than about 150
files isn't read, since something is wrong with the definition, and an area
that matches nothing has nothing to read. Each is named in Coverage as
unread, with both numbers, and left out of the block.

### Part 4: What a part's report looks like

- **The block at the top.** `SWEEP IN PARTS: <n> areas not read` is line 1,
  or line 2 when `NOT A PER-FILE READ` is line 1. The block under it is the
  whole of the next brief:

  ```
  SWEEP IN PARTS: 3 areas not read
  To read the rest, dispatch `investigate` again. The brief is `CONTINUE SWEEP` on its first line, then every line from `Project:` to `END OF BLOCK`, copied as it stands.
  Project: <a sentence or two>
  Focus: <the task's focus, or "none">
  Environment: <anything the brief said about the environment, such as a git wrapper>
  Instructions: <anything else the brief asked of the report, or "none">
  Areas not read:
  - <one line per area, as in Part 3, in order>
  END OF BLOCK
  ```

  Then the report's sections as usual.
- **Every part carries the block,** and the last one says `SWEEP IN PARTS: 0
  areas not read`, with no lines under it. A sweep that fits in one report
  never carries it.
- **Whole for what it read:** every inventory untrimmed, the gap check and
  re-reads done, Coverage complete for the files in the areas this run read.
- **Coverage.** The mode line is `Mode: full sweep, <N> area leads`, with N
  the leads this run started. Unread areas appear as one line, their number
  and their files' total, pointing at the block. That is the one exception to
  "every file left unread, by path", and it covers only areas this run never
  started. Within a run, files listed = read + skipped + unread by path +
  failed, for the areas it read. Part 1 also gives the whole-repo figures:
  tracked files, whole-folder skips by reason, and untracked files. A later
  part says those were given in part 1 and doesn't repeat them.
- **The last line of every report** is `INVESTIGATE REPORT ENDS`, in every
  mode, and an area lead's return ends with `AREA REPORT ENDS`. A report
  without its last line was cut off. The tokens differ from the
  `END-OF-REPORT` the eval prompts ask the session for, so the head-to-head
  still measures what it measured.

### Part 5: The continuing brief

```
CONTINUE SWEEP
Project: <copied from the block>
Focus: <copied from the block>
Environment: <copied from the block>
Instructions: <copied from the block>
Areas not read:
<the block's area lines, copied as given>
END OF BLOCK
```

`investigate` checks for `CONTINUE SWEEP` on the first line before it picks
a mode, and the marker wins: the run is a full sweep of the named areas,
whatever else the brief says and whether or not the codebase is called known.
It does orientation again, since it knows nothing. It doesn't build areas or
re-split the ones it was given. It takes them in the order given, reads the
first ones that fit under the part size (never fewer than one), each behind
an area lead, and puts the rest back in the block. It doesn't list untracked
files or redo the whole-folder skips.

### Part 6: The session's side, and what goes wrong

**The loop.** When a report's block says one or more areas aren't read, the
session dispatches `investigate` again with the brief in Part 5, one run at a
time and nothing else that starts agents alongside, until a report says `0
areas not read`. It doesn't ask the user. When the sweep ends, it tells the
user it was read in parts, how many, and anything a part named as unread.

**Keeping the parts.** The session keeps a line per part saying which areas
it covers, and hands later agents the parts that cover what they need. It
may save the reports to files outside the tracked tree and hand over paths,
since ten parts held in one conversation would crowd out everything else.

**A report that arrives as a preview.** The block starts at the top, so the
preview shows that the report is a part. The session reads the saved output
for the full text, the block included. A preview is not a failure. If the
saved output can't be read, the session stops the sweep and tells the user
that reports this size can't be handed back in this environment. It doesn't
send the same brief again, since the same report would come back, and it
doesn't pass the preview off as the report.

**A part that fails.** A run that fails, whose full text lacks its last
line, that carries no `SWEEP IN PARTS` line when its brief was a continuing
one, or that names the same areas unread that its brief gave it, gets the
same brief once more. If that fails too, the session stops the sweep and
tells the user which areas are unread. That's a failure report, not a
request for permission.

**A refused spawn mid-part.** The top level starts leads, so after a second
refusal an area whose lead never started goes back in the block, along with
every later area of this part, and the next run reads them. Inside an area,
a lead whose reader spawns are refused lists its unstarted files unread by
path, as today. A run that read no area names the same areas its brief gave
it, which the rule above already treats as a failed part.

**A lead that fails twice.** Its files are listed unread by path, as today,
and the top level doesn't send its own readers for them. The failed-lead rule
wins over the path check, in every sweep, or one bad lead would pull about
150 reader reports into the top level.

**No `Agent`.** On a first run, no parts. `investigate` does the flagged
single-agent read it always did below 500 files, with unread files as counts
per folder, and never writes a `SWEEP IN PARTS` line. A continuing run
without `Agent` does the same flagged read, but only inside the first part's
worth of the areas it was given, and it still writes the block with the
rest, so the sweep goes on and every part says how it was read. A lead
without `Agent` inside a part is handled as today, and its flag takes line 1.

**A scoped read above the part size.** A scoped set isn't made of folders,
so it has no areas to name. The run reads the first part's worth, lists the
rest unread by path in Coverage as it would today, and puts `SWEEP IN PARTS:
<n> files not read` at the top, with one fixed sentence under it: send the
original brief again with "Read only these files:" and the unread paths from
Coverage. That follow-up is an ordinary scoped brief, so the loop ends when
a report comes back without the line. The same rules apply as for areas: a
preview means reading the saved output, and a run that fails or leaves the
same paths unread gets one more try before the session stops and says so.
`CONTINUE SWEEP` is for full sweeps only.

### Part 7: Setting the part size, and proving it works

The build makes a test repo of several hundred files, big enough to need at
least three parts at 300. It has planted facts in every part (the last one
included), a flat folder too big to divide by subfolder, files at the root, a
folder skipped whole, and a few untracked files. It lives in
`evals-expensive/`, beside the head-to-head.

Two things get measured before the agent's wording is final:

- **What reaches the caller.** For reports of several sizes: the bytes, and
  whether the dispatching session got the whole text in the agent's result or
  a preview. Measured in a live session and in the eval harness, since they
  differed once already.
- **The loop.** A session given the fixture and a plain onboarding brief
  reads all of it, part after part, without asking, and the parts together
  hold every planted fact and name every tracked file as read, skipped or
  unread.

The part size is then the largest whole number of areas whose report reaches
the session whole, with room to spare. If that comes out far from 300, or
under one area's worth, the number goes back to the owner before it's built
in, since §1 doesn't let the sizes move without them.

The nesting smoke and the head-to-head run too, as they do for any change to
`investigate`. They use a repo under 200 files, so they show the one-report
case still works, not that parts do.

### Part 8: What else has to change

- **`agents/investigate.md`:** every place that depends on the stop (listed
  at the end of `docs/plans/2026-11-23-investigate-in-parts.md`), the new
  parts text, and one sentence in its description, since the description is
  the only thing a session without the CLAUDE.md block sees: on a repo too
  big for one report it returns one part with a `SWEEP IN PARTS` line, and
  the session sends it back with `CONTINUE SWEEP` until that line says 0.
- **`docs/orchestrator.md`:** the routing line loses the stop and gains the
  loop, and the notes say to read the saved output when a report arrives as
  a preview.
- **`skills/brainstorm/SKILL.md`:** one sentence on the recon line, that a
  sweep can come back in parts. `debug` and `run-plan` need nothing.
- **README, CHANGELOG, `evals/README.md`:** the stop sentence and its cost
  figures go; the parts and the new case are described.
- **Tests:** the pins that hold the stop in place turn into pins that keep it
  out (`tests/test_structure.py`, `NoCostGatesPinsTest` included,
  `tests/test_check_before_building_pin_mutations.py`,
  `tests/test_investigate_batch1.py`), and the fixed tokens (`SWEEP IN
  PARTS`, `CONTINUE SWEEP`, `END OF BLOCK`, `INVESTIGATE REPORT ENDS`, `AREA
  REPORT ENDS`) get pins of their own. The commands that build an area from
  each kind of piece get run against a small repo, the way run-plan's brief
  command is.
- **Outside the repo:** the `STOPPED BEFORE READING` line in the owner's
  `~/.claude/CLAUDE.md`, by the orchestrator, when this ships.

**Calls I made**

- The count is of tracked files, with no skips. I told the owner counts would
  apply "only the skips a path can show"; a count that depends on a judgment
  can't be rebuilt, and then the check means nothing. Whole-folder skips
  happen once, in part 1, and those folders are in no area.
- "Above the part size" is judged on tracked files after whole-folder skips,
  not on the list after every skip, because above it the list is never held
  whole. A repo just over the line with many skipped files goes in two parts
  where one report might have fit.
- In a sweep that goes in parts, every area gets a lead, even a last part of
  one small area. One rule is easier to follow than two.
- The block is the whole next brief: it carries the project, focus and
  environment lines and says how to continue, so a session that never saw
  `docs/orchestrator.md`, or has only the latest report, can still go on.
- The notation in Part 3, including "except" for stepping around a folder
  skipped whole, and a range as a comparison in byte order.
- A rebuilt area of more than about 150 files isn't read (Part 3).
- A fixed last line on every report, and on every lead's return. Without it
  a cut-off report looks like a short one.
- A part that fails twice stops the sweep and the user is told. A sweep that
  retried forever would be worse than one that says where it stopped.
- A preview whose saved output can't be read stops the sweep at once, with
  no retry (Part 6).
- The session may save the parts to files outside the tracked tree. The
  owner turned down `investigate` writing files; this is the session, which
  already writes.
- A scoped read above the part size uses paths, not areas (Part 6).
- With no `Agent`: no parts on a first run, and a flagged read of the named
  areas on a continuing one (Part 6).
- Outside git, the same areas over a sorted `find` (Part 2).
- A sweep is of the repo as part 1 found it (Part 2).
- The failed-lead rule applies to every sweep, small ones included. §1 left
  it unclear whether the path check re-read a failed lead's files.
- A continuing run's Coverage counts only its own areas, and part 1 carries
  the whole-repo figures.
- The fixture's size and what's planted in it (Part 7).

**Left to the builder (architect)**

- The wording in `agents/investigate.md`, including the commands that count
  by folder and rebuild an area from its definition.
- The fixture's design, the eval case and its graders, and how what reaches
  the caller gets measured.
- The order of tasks, with the measurement before the final wording.

**Open items**

- The part size. 300 is a guess from one report.
- A part is sized in files, and a report's length depends on what's in them.
  A repo dense with routes could overflow a part the fixture says is safe.
  The last line and the preview rule catch that; nothing prevents it. A
  brief line that asks for a smaller part would be the fix, if a real sweep
  needs one.
- The block grows with the repo, since every unread area is in every report
  and every brief. At about 65 bytes a line it's about 9KB on a 20,000-file
  repo, which is fine, and about 35KB at 80,000 files, where it would crowd
  the report and no longer fit a preview. The sweep still runs at that size,
  through the saved output, but nothing has been tried anywhere near it.
- Nobody checks coupling across parts (non-goals). If a real sweep shows that
  losing something, it comes back as its own change.

### Amended (2026-11-23): what "reaches the session" means

Part 7 sets the part size from the largest report that "reaches the session
whole". The first real measurement came before any fixture: the architect's
56KB reply with the plan reached the live session as a 2KB preview, with the
full text in a saved file the session read without trouble. A 150-file
area's report is about 42KB by the one earlier figure, so read strictly,
"whole" would have ruled out even one area a part.

**Owner decision (2026-11-23), third round, 1A:** a report that arrives as a
preview with a saved file the session can read counts as reaching the
session. The part size is set by where a reply actually gets cut off (its
last line goes missing), with room to spare, not by where previews start.

What follows from it: a preview costs the session about 2KB where an inline
part would cost 40KB or more, and the saved file is a path it can hand on.
The eval sandbox couldn't read a saved file the one time it was tried, so
the loop is proved in headless live sessions, and the harness run is
recorded beside them for what it shows.

### Amended (2026-11-23): the block carries what else the brief asked for

Found while measuring, before the agent's wording was written. The
head-to-head's brief asks for every route's full path on its own line. The
first sweeps of the new test repo didn't ask, and `investigate` grouped
routes under a shared prefix, which is a fair way to write them. But it
showed a gap in Part 4. The block carries the project, the focus and the
environment, and a first brief can ask for more than those: a layout,
something to quote, something to leave out. A continuing run starts cold and
would never hear of it, so part 2 would be laid out differently from part 1.

**Calls I made** (not the owner's; cold-read before any builder was briefed,
and the eight gaps that read found are settled here):

- The block gets one more line, `Instructions:`, between `Environment:` and
  `Areas not read:`. The templates in Parts 4 and 5 above now show it.
- **What goes on it:** everything the first brief asked of the report beyond
  the project, the focus and the environment, in the brief's own words: a
  layout, something to quote, a way of naming things. It is one line, never
  shortened, with several requests joined by "; ". With nothing to carry it
  reads `Instructions: none`.
- **What doesn't:** words that only pick the mode ("a new codebase", "the
  whole thing") go nowhere, since `CONTINUE SWEEP` decides the mode. What
  the brief says about the environment, a git wrapper included, goes on
  `Environment:`.
- **A request about what to read** ("skip the tests folder") is settled in
  part 1, where a folder the brief says to leave out becomes a whole-folder
  skip, counted with the brief as its reason. It is then in no area, so no
  later part has to decide it again.
- A continuing run treats the `Instructions:` line as part of its brief, and
  follows it as it would have in a first run.
- **The agent's fixed rules win over the line:** the block, the last line,
  never trimming an inventory, reading only its areas. A run that sets a
  request aside says so in one line of Coverage. The line still carries the
  brief's words unchanged.
- A continuing run copies the `Project:`, `Focus:`, `Environment:` and
  `Instructions:` lines into its own block as it received them. It doesn't
  rewrite them after its own orientation, so they reach the last part as
  they left the first. A brief that arrives without an `Instructions:` line
  is carried on as `Instructions: none`. One the session has edited is
  copied as received.
- The scorer checks that those four lines are the same in every part.
- Area leads are briefed as before. That covers requests about layout,
  which the top level applies when it writes the report. A request that
  needs something a lead never collected isn't covered, and it isn't
  covered in a one-report sweep today either; it's parked as its own
  change.
- A scoped read needs no such line, since its follow-up sends the original
  brief again. The session's side doesn't change: it already copies every
  line from `Project:` to `END OF BLOCK`.

### Amended (2026-11-23): the part size is 450 files

Part 7's measurement is done, on today's definition, in live headless
sessions and in the eval harness. Reports ran 11KB for 150 files with a
plain brief, and 20KB for 320 files and 27KB for the whole 645-file test
repo with every route and command written out in full. All of them reached
the session whole, in the agent's result, with no preview. Previews start
somewhere between 36KB and 54KB, and
a preview's saved file could be read in a live session, so nothing measured
came near being cut off. The earlier worry, 53.7KB for 191 files, was one
run with `investigate` on Haiku; on Sonnet the same repo gave 17KB to 27KB.

By the plan's rule that made three areas' worth the answer, not the two that
300 assumed, so the number went back to the owner, as Part 7 says it must.

**Owner decision (2026-11-23), fourth round, A:** the part size is 450
files. The other options were 300 (more runs for the same repo, further from
the edge) and 600 (fewer runs, nearer to it).

What follows from it:

- "About 300" in Part 2 reads 450 from here on. Nothing else in Parts 1 to 6
  changes: areas stay at about 150 files, and a part is still whole areas
  only, never fewer than one.
- The test repo grows so the proof still needs three parts. Two parts of 450
  hold at most 900 files, so the flat folder goes from 310 files to 610,
  which makes 950 after the whole-folder skip (my call).
- The head-to-head's 181-file repo stays one report, as before.
- The open item about dense repos stands. I first wrote here that 450 files
  of this test repo make a report of about 22KB; that was my estimate, not a
  measurement, and the loop runs corrected it (2026-11-24). Their eighteen
  part reports ran 10KB to 29KB for 152 to 432 files: a 432-file part was
  21KB, and the biggest, 29KB, held 340 files. So a full part of dense files
  can land where previews start, which costs the session a file read and
  nothing else. One much denser than that is what the last line is there to
  catch.

### Amended (2026-11-23): what a report may quote from files it didn't read

Found in the measurement runs. `investigate` greps the whole tree for its
own cross-area checks, and the full-repo reports then quoted what the grep
turned up in the vendored folder and in untracked files: a vendored route
listed in the route inventory, a line from an untracked draft, each marked
"not read". One report is the place that could be argued either way. A sweep
in parts isn't, because a part that quotes files outside its areas says
things about the repo that no reader checked and no later part will correct.

**Calls I made** (not the owner's; cold-read by the Task 5 spec check, and
the four gaps that read found are settled here):

- **It applies to full sweeps,** in one report or in parts. A scoped read is
  as it was: its coupling search covers the whole repo, since finding what
  else shares a file is what it's for, and an untracked file its brief names
  is read like any other.
- **On a full sweep, the report holds nothing drawn from the contents of a
  folder skipped whole or of an untracked file.** `investigate` may still
  search the whole tree for its own checks. A hit in one of those places is
  dropped: not quoted, not listed in an inventory, not described in a gotcha
  or the Coupling Map.
- **What the report does say of them** is what Coverage already asks: a
  folder skipped whole is counted, with its reason, and untracked files are
  listed by path. Neither is listed file by file anywhere else.
- **A hit in an area not yet read** is a different thing, and the non-goal
  above already covers it: a reference into an unread area is listed as a
  reference, not checked. A later part reads that area.
- An area lead's own checks stay inside its area, as they do today.
- The scorer already holds a part to this: it fails on any token planted in
  a vendored or untracked file.

What it costs: a route that lives only in vendored code no longer shows up
in a report. That fits §1's rule that a skipped file is counted, not
described.

### Amended (2026-11-24): paths go into commands without being typed into them, and a brief that arrives broken

Found by an independent review of the finished branch, before release.

**Paths.** The area commands in Part 3 had the model type a folder or file
path between single quotes: `awk -v d='<dir>/'`. Paths come from the repo
being read, which nobody vouches for, and an area's definition travels on
into the next brief and is typed again there. The reviewer ran three cases
in a scratch repo, and I ran them again: a folder named `bob's notes/` makes
the command a syntax error; a folder named to close the quote and carry a
command of its own runs that command; and a path with a backslash or a
double quote in it comes out of `git ls-files` wrapped in quotes with
escapes, `core.quotepath=off` or not, while `awk -v` turns `\t` into a tab,
so the piece matches nothing and a full area reads as empty.

**Calls I made** (not the owner's; cold-read by `the-foundry:architect`
before any builder was briefed, and the ten gaps that read found are settled
here):

- **No path from the repo is typed into a command, between quotes or not.**
  That holds for every command the agent runs, not only the area commands:
  line counts, the count of the block's area lines (an area line holds
  paths), and a search for a name a reader reported. The cold read found the
  last three by running them: the block's count example printed a planted
  marker under one shell.
- **How a path gets in.** One path to a variable, through a three-line
  here-document: `IFS= read -r p1 <<'/END'`, the path on a line of its own
  exactly as the listing printed it, then `/END`. The quoted delimiter makes
  the shell take the line as it is. The delimiter starts with `/` so that no
  file's name can be the delimiter (a plain word could be: a root file
  called `END` would end it early). The correction below says what that
  does and doesn't cover. The command gets the variable in its
  environment, written `d="${p1:?}"`, so an empty or unset one stops the
  command with an error where it would otherwise match every file, and
  `awk` reads it from `ENVIRON`, which leaves backslashes alone. There's no
  escaping step for the model to get right: the only step is pasting. The
  form with `$(cat <<…)` was tried and dropped, since the stock bash on
  macOS can't parse it around a path that holds `)` and `'`.
- **Line counts and the block's count** take their paths the same way: a
  listing piped through `tr '\n' '\0' | xargs -0 wc -l --`, or the paths
  pasted into a here-document that feeds it; the block's area lines pasted
  between `wc -l <<'/END'` and `/END`. A name from a reader's report is
  looked up with the Grep tool, never a `grep` with the name typed in.
- **The listing prints every path as it is.** In git it becomes
  `git ls-files -z | tr '\0' '\n'` (with the brief's wrapper in place of
  `git`), which never quotes. (The `tr` changed the same day: see the
  correction below.) This replaces Part 3's "with git's path
  quoting off". For ordinary paths it's the same listing byte for byte (it
  was compared on the 990-file test repo), so areas already written in a
  brief still rebuild. (The first version of this said the `find` listing
  outside git already printed paths as they are. It had the same hole; see
  the correction below.)
- **What still can't be carried.** An area line writes its paths between
  backticks, one line each, so a path with a backtick or a control
  character in it (a tab, a line break) is never a piece, a skipped folder
  or a range end. The model uses a piece that holds it without naming it,
  such as the folder above it, or ends the range on the path beside it. A
  top-level folder with such a name is skipped whole in part 1, with that
  as its reason. A path with a line break in it shows as two lines of the
  listing that aren't real paths: each lands in whatever area its text
  falls in, the reader sent for it reports no such file, and Coverage names
  both halves unread. The exactly-once check sorts its listing side, so
  such a path doesn't make it fail forever. None of this has turned up in a
  real run.
- The notation in Part 3 doesn't change, and neither does what an area
  means. Only the commands that rebuild one do. The scorer rebuilds areas
  from the same listing.

**Corrected on 2026-11-24, after a second review of the fix itself.** The
calls above let a path with a line break in it show as two lines of the
listing, and said no listed path starts with `/`. Both are true of paths and
neither is true of the lines a listing prints: a tracked file under a folder
named `a` plus a line break, itself named `END`, a line break, a command, a
line break and `x`, lists as four lines, the second of them `/END`. A lead
that pasted its brief's paths into the line-count here-document closed it
there, and the next line ran. The reviewer ran it in both shells and I ran
it again: the planted file was created.

**Calls I made** (same standing; cold-read before any builder was briefed):

- **Every path is one line of the listing.** The listing turns a line break
  inside a path into the byte `\001`: in git,
  `git ls-files -z | tr '\n\0' '\001\n'`; outside git, the `find` command
  prints with `-print0` and goes through the same `tr`. So no path is ever
  split, and no line of a listing is anything but one whole path. This
  replaces "a path with a line break shows as two lines" above. Such a path
  now shows as one line with a control character in it, which the rule
  above already covers: it is never a piece, a skipped folder or a range
  end, the reader sent for it reports no such file, and Coverage names it
  unread.
- **A line that reads exactly `/END` is never pasted into a here-document.**
  It can't come from a listing any more, but a brief is text, and the check
  costs nothing: such a line is left out and named unread. The sentence
  that said no listed path starts with `/` goes; what holds is that a
  here-document ends only at a line that is exactly its delimiter, and no
  path is one.
- **The untracked listing gets the same mapping,** since a scoped
  follow-up can copy an unread untracked path into a `Read only these
  files:` list that the next run pastes.
- **The `/END` test is made on the line as a person would read it:** with
  the backticks around it and the spaces at its ends taken off. That is
  wider than what the shell would act on, which is the safe side. Absolute
  paths in a brief are untouched, since none of them reads `/END`.
- The scorer lists the same way, so it rebuilds an area as the agent does.

What the cold read (by `the-foundry:architect`, which ran 28 hostile paths
through every use of a listing's lines in bash 3.2 and `zsh -f`) found and
this leaves as it is:

- **The model can't see the byte.** A `\001` or a carriage return shows as
  nothing in what the model reads, so a top-level folder with one in its
  name looks ordinary and can't be typed into the check's `except`. On a
  repo built that way the first run's exactly-once check can fail every
  time, and the run reads nothing. It fails closed: nothing is read and
  nothing runs. Known limit, no new words for the agent.
- **Two names can list as one.** A repo holding both `x`, a line break, `y`
  and `x`, `\001`, `y` lists them as the same line twice. Both sides of
  the check hold the duplicate, so counts agree; the line-break file can be
  reported read when it wasn't. Its folder holds a control character, so it
  is never named in an area line anyway.
- The exactly-once check still sorts its listing side, now for another
  reason: `\001` sorts before a tab, so a listing with control characters
  in it can be out of byte order.

**Owner decision (2026-11-24), relayed by the session preparing the
release:** "Narrow fix, ship." This correction is built on its own, with
the hostile-name tests in both shells and the gate as its proof. No loop,
head-to-head or smoke run is made for it. The second review's smaller
points are parked: the scaffold guard and an inherited `GIT_DIR`; a
continuing brief with `END OF BLOCK` twice, an area line twice, or no
readable area line; what the session does when its count check fails
twice; a top-level folder that appears between parts.

**A continuing brief that arrives broken.** Part 5 says what a continuing
run does with the brief it should get. It didn't say what to do with one
that was cut off or mangled on the way, which a session that copied a block
out of a preview could send.

**Calls I made** (same standing):

- **No `END OF BLOCK` line, or no area line before it:** the brief was cut
  off. The run reads nothing and replies with two fixed lines and nothing
  else: a sentence saying the brief has no `END OF BLOCK` line or no area
  line, that nothing was read, and to send it again with the whole block
  copied from the previous part's full text; then `INVESTIGATE REPORT ENDS`.
  It's the one reply that isn't a part and carries no sections and no
  Coverage. Its first line is a sentence, not a flag, so `NOT A PER-FILE
  READ` is still the only first-line flag (Part 1).
- **The session's side of that.** Its rule for a continuing brief answered
  without a `SWEEP IN PARTS` line already gives one more try. The
  orchestrator's notes now say to copy the block afresh from the previous
  part's full text before that try (its saved output, if the part arrived
  as a preview), since sending the same cut brief gets the same reply. They
  also say, for every continuing brief, to copy from the full text and
  never a preview, to add, fix or drop nothing, and to check that the block
  holds as many area lines as the number on its first line. That last check
  closes the one silent path the cold read found: a session that "repaired"
  a cut block by adding `END OF BLOCK` would have sent a brief that passes,
  and the lost areas would never have been named again.
- **An area line that can't be read as one** (no count at its end, a
  definition that doesn't follow the notation) is treated like an area that
  matches nothing: dropped, not read, left out of the block, and named in
  Coverage as `Area dropped: <the line as given>; can't be read as an area
  line; not read.` So the sweep still ends, and when it does the session
  tells the user of every `Area dropped:` and `Count changed:` line a part
  carried.
- **A listing that fails isn't a repo with nothing in it.** If the listing
  command itself fails or prints nothing (a missing git wrapper will do
  it), no area is dropped: every area goes back in the block, nothing is
  read, and the error goes in a note. The session's rule for a part that
  names the same areas again then gives it one more try and stops with the
  user told.
- **A missing `Project:`, `Focus:` or `Environment:` line** is carried on as
  `none`, with a note in Coverage naming it. A missing `Instructions:` line
  is carried on as `none` without a note, as before.

**Smaller things the same review found,** settled in the agent's text and
the orchestrator's notes without changing what §4 means: a
`Read only these files:` list is the whole scope of a scoped follow-up and
replaces any list or scope in the brief above it; the session's rule for a
report without its last line covers one-report sweeps and scoped reads, not
only parts; an area put back in the block after a refused spawn has left
the part (it isn't under `Areas read:`, in `Files listed:` or in the mode
line's count); a continuing run without `Agent` lists unread files by path,
and that wins over the per-folder counts of a first run's single-agent
report. The scorer says in its summary when it was given no transcript, so
its read numbers are then the parts' own.

### As built (2026-11-24)

What was built against §4, for a reader who wasn't here. The approved text
and its amendments stay as written; the figures are from the build log in
`docs/plans/2026-11-23-big-sweep-in-parts.md`. This section replaces §1
Part 6 (the stop) and the rulings about the stop in §1's "As built". The
rest of §1 stands. `investigate` no longer stops, quotes a cost or has the
session ask. A list at or under 450 files comes back as one report, as
before, ending `INVESTIGATE REPORT ENDS`. A bigger one comes back as one
part of whole areas with a block that is the whole next brief, and the
session sends it back with `CONTINUE SWEEP` until a part says 0 areas are
unread.

**The part size and how it was set.** Measured on 2026-11-23 in headless
sessions (`investigate` on Sonnet, readers on Haiku), today's definition at
the time. Every report reached the session whole, in the result, with its
last line:

| Files read | Brief | Report | Seconds |
|---|---|---|---|
| 150 | plain | 11.0KB | 425 |
| 230 | plain | 14.9KB | 669 |
| 320 | plain | 17.0KB | 992 |
| 450 | plain | 14.2KB | 1,118 |
| 645 | plain | 17.7KB | 1,837 |
| 320 | full paths | 19.6KB | 1,064 |
| 645 | full paths | 27.3KB | 1,840 |

The harness ran the full-path brief twice: `reply-size-320` took 866 s and
$3.39, and `reply-size-full` 1,157 s and $6.07, both whole. One run from this
session, on the 645-file repo, came back whole as about 19.5KB after 2,222 s.
Previews start somewhere between 36KB and 54KB: a 56KB reply in this session
arrived as a 2KB preview with a readable saved file, and on 2026-11-05 the
harness handed a 35.6KB report back whole and a 53.7KB one as a preview whose
saved file the sandbox blocked. The 53.7KB the design started from came from
the one arm with `investigate` on Haiku; on Sonnet the same repo gave 17KB to
27KB. By the plan's rule (the biggest report that arrived whole, divided by
200 files) k was 3, not the 2 that 300 assumed, so the number went to the
owner, who chose 450 over 300 and 600.

The loop runs then showed real parts. Their reports ran 7.6KB to 29.1KB for
96 to 450 files, and none came back as a preview. Parts hold whole areas, so
none reached 450 files until loop run 10, whose second part was exactly 450
files and 15.9KB; the largest report, 29.1KB, held 340 files. A full part of
dense files can still land where previews start, which costs the session a
file read. The part-size amendment's "about 22KB" for 450 files was my
estimate, not a measurement, and the amendment was corrected on 2026-11-24.

**What the proof is.** The test repo (`evals-expensive/big-sweep-in-parts`)
has 990 tracked files, 950 after the vendored folder skipped whole, 945
readable, 33 planted facts and 5 decoys. Its flat `rules/` folder holds 610
files. `check_parts.py` scores the saved parts. From the parts it establishes
that every tracked file outside the folder skipped whole is in exactly one
area, that the parts say unread and failed are 0, that each area line rebuilds
to its count, that every fact is in the part that read its file, and that no
decoy appears. With the run's transcript it also checks that every readable
file had one reader started and completed, that each continuing brief is the previous block byte for byte, and that each part is
the report the agent returned. Without a transcript the summary says
`readers: not checked`, and the read numbers are the parts' own.

The runs of record on the text before the review's batch are these. Headless runs 9 and 10 both scored
`LOOP PROVED`: three parts each (412, 366 and 172 files; then 404, 450 and 96),
33 of 33 facts, 945 of 945 files read once, nothing asked, in 2,992 s and
2,974 s. The harness run on the same text took 2,541 s and $9.80, passed all
six graders, and scored `LOOP PROVED` on parts rebuilt from its kept trace
(368, 366 and 216 files).

It took ten headless runs and three fix batches, besides the final review's,
to get two proofs in a row on one text. Run 8 was stopped by a safety
classifier while the session saved part 2, and isn't counted. Of the other
nine, four failed the scorer and five proved. Every failure was a line's
format or a number in a report; none was a file left unread or a sweep that
stopped, and each got a sentence in the agent's text.

The review's batch changed every command the model runs, so the proofs ran
again on it: three more headless runs (13, 14 and 15) and a harness run. In
all four the sweep ran to the end in three parts without asking, every one of
the 945 readable files had one reader started and completed (the transcript
check), and the model used the new command forms and none of the old. As the
case defines a proof, the saved parts scored with the transcript:

- Run 14 (2,793 s) is `LOOP PROVED`: 33 of 33 facts, `readers: 945 of 945,
  once each`.
- Runs 13 and 15 (2,892 s and 3,065 s) aren't proofs. A safety classifier
  stopped the session's write of the last part. Both score `LOOP PROVED` on the
  reports as the agent returned them.
- The harness run (2,361 s, $9.58, all six graders passed) is `LOOP FAILED`.
  Part 1 reported three files unread after an area lead summarised its
  checklist, though the transcript shows they were read.

So two headless proofs in a row, the plan's bar, was met on the text before
the batch and once on the text after it. Of fifteen headless runs, six proved
(4, 5, 6, 9, 10, 14), four failed the scorer (1, 2, 3, 7), three were stopped
by the classifier (8, 13, 15) and two (11, 12) were stopped by me and not
used, when a bug came in.

Task 8 on the text before the review's batch: `nesting-smoke` passed 8 of 8 graders (59 s,
$0.42). The head-to-head found 48 of 48 in all three runs, missed 0 and made
up 0, and scored `BAR MET` (2,004 s, $7.50). One of the three passes run
during the build scored `BAR MISSED`: `compare.py` read `fxctl X`, a
placeholder inside a quoted docstring, as a made-up command. The scorer wasn't
changed, and the pass on the final text met the bar.

Task 8 on the review's batch: `nesting-smoke` passed 8 of 8 graders (50 s,
$0.39), and its report is one ordinary report with no `SWEEP IN PARTS` block.
The head-to-head scored `BAR MET` (2,045 s, $7.79): it found 48, 48 and 45 of
48 and made up nothing. The third run read every file and left out the three
references planted as "runbook section" ones. It's the first run on the
branch to miss a planted fact.

**Calls made during the build** that §4 doesn't say:

- The architect's own wording, which §4 left open: `Areas read:`, the counts
  line, `Whole repo:`, areas ordered by first path, the `awk`
  filters, the default `find`, the scoped-read sentence and the preview
  sentence for a lead's return. They had no separate cold read; the Task 5
  spec check read them against §4.
- The `Instructions:` line and the quoting rule are amendments above.
- A range is compared as a string, `($0 "") >= (a "")`. The first form
  compared two number-looking paths as numbers, so a root range from `10` to
  `9` matched nothing.
- A continuing run drops an area only when it matches nothing, or its rebuilt
  count differs from the brief's and is over about 150. Part 3 says only "over
  about 150", which would have left a 152-file area part 1 built unread
  forever.
- A rebuilt area that changed count, or was dropped, gets a `Count changed:`
  or `Area dropped:` line after `Areas not read:`.
- Notes about the run (a failed lead, refused spawns, a request set aside) go
  after the `Mode:` line, one to a line.
- The test repo's files hold what a real repo's do (public functions, routes
  and commands in the head-to-head's proportions), since the first version
  made reports a fifth of real size. It grew when the part size became 450.
- The scorer counts a later part's mention of an untracked path as a note, not
  a failure. Three of four later parts did it in passing, it's harmless, and
  the proof doesn't turn on it.
- Task 8 started before Task 7 passed, since the Coverage rule changes every
  report, and the stored 1.7.6 baseline (2026-11-05, the same Claude Code
  version) was reused.
- The three-line here-document, `IFS= read -r p1 <<'/END'`, has a delimiter
  that starts with `/`. A word such as `END` is closed early by a root file of
  that name, and the variable then comes out empty.
- Each use is `d="${p1:?}"`, so an empty or unset variable stops the command
  where `awk` would match every file. The one pipeline that ends in `uniq -c`
  swallowed the stop (the shell's error, exit 0, nothing listed), so a guard,
  `: "${<dir var>:?}" &&`, goes in front of it.
- The listing is `git ls-files -z | tr '\n\0' '\001\n'`: git quotes a path
  with a backslash or a double quote even with `core.quotepath` off, `-z`
  never quotes, and a line break in a path becomes `\001`, so every path is
  one line. On the 990-file repo it's byte for byte the old listing.
- The exactly-once check sorts the listing side as well, since `\001` sorts
  before a tab and a listing with control characters can be out of byte
  order.
- Line counts take their paths from a listing piped through
  `tr '\n' '\0' | xargs -0 wc -l --`, or from a here-document, and the block's
  count from the area lines pasted between `wc -l <<'/END'` and `/END`. The old
  `printf '%s\n' '<area line>' | wc -l` ran a planted command under zsh.
- A reported name is looked up with the Grep tool, since a `grep` with the name
  typed in has the same hole.
- The scorer says `readers: not checked` without a transcript and keeps its
  verdict words and exit codes, since several hundred tests score synthetic
  parts without one.

**What real runs did that the text forbids.**

- Later parts named untracked files. Three older sentences invited it and
  were fixed; the scorer notes it. It still happened once in the final runs
  (run 9, one note).
- Two area leads ran in one message (runs 2 and 8). The sentence had no
  subject and was reworded in the qa batch, then again in batch 3; the scorer
  reports it as a note. None in runs 9 and 10 or the harness run.
- A lock file went to a reader in runs 2 and 3, because the leads were named
  before the skips. Fixed by a reordered sentence; none in later runs.
- A sum was wrong: part 2 of run 3, and part 3 of run 7 (204 where the areas
  made 208). The text now says to add with a command, and to count line 1 the
  same way. Run 8 also put the working (`488 + 66 = 554 files`) where one
  number goes, which batch 3 now forbids.
- Mode words ("a new codebase") appeared on `Instructions:` once in six runs.
  Nothing was changed, and the build log doesn't record it again.

An independent review before release found that the area commands had the
model type repo paths between quotes. It was shown by running: a folder named
to close the quote ran a planted command, `bob's notes/` was a syntax error,
and a path with a backslash matched nothing. No run of the loop had hit it,
because the test repo has no such names.

A second review, of the fix itself, found that a path with a line break and
`/END` in it closed the here-document a path is pasted into, and the next
line ran. It was reproduced in both shells: a planted file was created. The
listing now maps the line break to `\001`, and a line reading `/END` is never
pasted. The first fix's tests had a line-break path whose fragment didn't
start with `/`, which is why they missed it.

By the owner's choice ("Narrow fix, ship") that last fix was shipped on its
tests and the gate, with no new loop, head-to-head or smoke run. The runs of
record are on the text before it.

**The harness.** It refuses a `timeout_seconds` over 3600, so the loop case
has an hour at most. `--keep-temp` keeps each workspace with the session's own
folder sealed, so the parts were rebuilt from the Write calls in the kept
trace. The one time the harness had a preview to read (2026-11-05) it
couldn't read the saved file, and it wasn't tried again. In this app an
agent's report arrives as a message, so `measure_reply.py` sees only the
launch notice (1,125 bytes, `not-whole`) and the byte counts here came from
the message itself.

**Known limits and what's parked.**

- A path with a backtick or a control character can't be written in an area
  line, so it is covered by a parent piece, or skipped whole when it's a
  top-level folder in part 1. A path with a line break lists as one line with
  `\001` in its place and is reported unread; a repo holding both names lists
  them as one line twice. A control character shows as nothing in what the
  model reads, so a top-level folder with one in its name looks ordinary,
  can't be typed to skip it, and can stall the first run's check, which fails
  closed. The tests cover quotes, backslashes, `$(…)`, spaces,
  dashes, non-ASCII, a carriage return and a line break, on the stock macOS
  awk, bash 3.2 and zsh only; gawk and mawk are untried.
- The second review left these parked, in the build log's Parked list: the
  scaffold and an inherited `GIT_DIR`; a continuing brief with `END OF BLOCK`
  twice, an area line twice or no readable area line; the session's count
  check failing twice; a top-level folder that appears between parts.
- Density: a report's size depends on what the files hold, and a repo denser
  than the test repo could overflow a part. The open item stands.
- The block grows with the repo, as the open item says. Nothing has been tried
  near 20,000 files.
- The `reply-size-*` cases measure the old definition only: their prompts ask
  for `TAIL-MARK-6620`, and `reply-size-400` never ran.
- The harness graders are weaker than the scorer (`finished` matches its phrase
  anywhere in the trace, `parts-saved` checks part 1 only), so the headless
  runs scored by the scorer are the proof.
- The big-sweep scaffold stops in a folder that isn't empty, and in an empty
  folder inside a repo that has commits. It builds in an empty folder under a
  repo with no commits, which is the harness's workspace: the first guard
  refused every folder in a repo and tripped there. The head-to-head's and the
  smoke's scaffolds have no guard.
- A safety classifier stopped the eval session's save of a part in three runs
  (8, 13 and 15). Nothing was retried or worked around. It's the session
  copying a report of about 12KB into a file, not `investigate`, and a session
  that keeps a part in its own context never makes that write.
- An area lead sometimes returns its checklist as group summaries, not a line a
  file (runs 2 and 3, and the harness run). The top level then takes its word
  or, as in the harness run, reports files unread that were read. It's §1's
  checklist, not something this branch changed, and it's parked as a follow-up.
- In the loop case the session saves its parts inside the fixture, in
  `parts/`, which the fixture now leaves out of git's untracked list.
- Nobody checks claims across parts, as the non-goals say.
- The smoke's brief once said to read its six files "exactly as you would
  above the size limit", and on that text its report opened with
  `SWEEP IN PARTS: 0 areas not read`. The brief was reworded (as you would for
  a repo of more than about 150 files, and it still comes back as one report),
  and on the new text the report is one ordinary report.

**Open items from §4.** The part size is closed: 450. The other three (dense
repos, the block's growth on very large repos, and claims across parts) stand
as they were.

The `STOPPED BEFORE READING` line in the owner's own `~/.claude/CLAUDE.md`
is updated when this ships (owner decision 2A), not by this branch.

## 5. The area lead as its own agent (v3.0.0, approved 2026-11-27)

`investigate` is 703 lines and plays four parts: the top-level investigator,
the area lead, a run that continues a sweep, and a reader of last resort when
it can't start agents. An area lead is "another copy of you" (§1), so every
lead loads all 703 lines and is told, in two sections and a handful of asides,
which of them to skip.
A lead uses about 170 of them. A 2,000-file repo starts about fourteen leads.

This section gives the lead its own agent. It changes who reads which text
and nothing the session sees: the eight report sections, Coverage, the
`SWEEP IN PARTS` line and the `CONTINUE SWEEP` brief stay as §1 and §4 left
them. It also fixes one bug in the lead's own text that §4 parked, and it
tries, on a probe, to move the sweep-in-parts procedure out of the text an
ordinary run loads.

Not every part can move. An agent file is a whole system prompt, with no
include, and a run can't change files halfway. So a part can be its own agent
only when something else starts it. `investigate` starts a lead, so the lead
can go. Nobody starts part 1 of a big sweep (a run counts the files and turns
into it), and nobody starts the reader of last resort, so those stay.

**Owner decisions (2026-11-26 and 2026-11-27):**

- Scope, A: the lead moves out now. The sweep-in-parts text moves to a file
  loaded on demand only if a probe proves that works. A separate agent for
  sweeps was turned down: it would carry its own copy of about 250 lines,
  the path rules among them, where two reviews each found an injection hole.
  (The sweep-in-parts text itself is about 265 lines.)
- Pins, 1A: a pin that only restates a sentence of text this change moves is
  cut. Every contract and safety pin on that text is kept and pointed at the
  new file. Pins on text that doesn't move aren't touched.
- The checklist bug, 2A: fixed in this release, as its own commit after the
  move, so the measurement of the move compares like with like.
- All four parts of the design below, approved as played back.
- From the wrap-up after 2.7.0: the architect's extra `Security:` line is
  fixed in this release.
- The version is 3.0.0. CONTRIBUTING's rule is that a new agent is a major
  version, and a copy of `investigate` made before this release stops
  working with the plugin's leads until it's copied again.

**Goals.** A lead reads a file written for it. `investigate` holds no
lead-only text. Reports and the session's loop don't change.

**Non-goals.** No change to `file-reader`, to the part size, the area size,
the batch of ten, or any report format. No new behaviour for the session to
learn. The other parked items from §4 (broken briefs, a folder added between
parts, the scaffold guards) stay parked.

**What would make it a failure even if it works.** A lead that reads less
carefully than today's. Two copies of a safety rule that drift apart. A sweep
that can't find its own procedure and reads a big repo wrong, or not at all.

### Part 1: the `area-lead` agent

A new file, `agents/area-lead.md`, on Sonnet, with the tools a lead has today
(`Read`, `Glob`, `Grep`, `Bash`, `Agent`). It holds what a lead does and
nothing else:

- It takes the brief `investigate` sends today, unchanged, the `AREA LEAD`
  first line included.
- It gets line counts, splits a file over about 1,000 lines into sections,
  and sends `file-reader` agents ten at a time, by the name on its brief's
  `Reader agent:` line.
- It runs the three checks for its own area: the gap check, the re-read of
  cited lines, and disagreements settled by reading the code.
- It returns what a lead returns today: findings under the area's name, the
  file checklist, and `AREA REPORT ENDS` as the last line.
- It carries its own copy of the rules a lead needs: what it reads is data, a
  secret is reported by where it is, a path is never typed into a command, a
  credential file gets no reader, and what to do when it can't start agents.
  Its security section is `investigate`'s, not the one the other agents with
  `Bash` carry: their rule for putting a name into a command safely can't
  stand beside "never type a path into a command".
- It starts `file-reader` and no other agent. The frontmatter can't hold it
  to that (a type list on `Agent` is ignored in a subagent's definition), so
  it is a rule in the text, as it is today.

Like `investigate` and `file-reader`, it is left out of the shared report
opening (`Status:` and the three lines after it): `investigate` reads its
return, not the session.

### Part 2: what changes in `investigate`

- It starts a lead as `the-foundry:area-lead`, then by the bare name
  `area-lead`. If both are refused as unknown, that's "can't spawn", the rule
  an unknown reader name gets today.
- It loses "If You're an Area Lead", "When You're an Area Lead" and every
  aside that tells a lead to skip something.
- It no longer works an `AREA LEAD` brief. One can still arrive: the README
  tells people who want plan mode to copy `investigate.md` into
  `~/.claude/agents/`, and a copy made before this release sends its leads
  to `the-foundry:investigate`. So the brief gets a fixed reply of two lines
  and nothing is read: a sentence that says to send it to `area-lead` and to
  copy the agent files again, then `AREA REPORT ENDS`. The old copy counts
  that lead as failed and lists the area's files unread, so the gap shows.
  The changelog and the README say to copy again.
- If both of the lead's names are refused while `file-reader` still works,
  it is still "can't spawn": a flagged read, with the missing agent named in
  the `NOT A PER-FILE READ` reason. Readers reporting straight to the top
  above 150 files is what leads exist to avoid.
- Its own `Agent` rule now reads: it starts `file-reader` and `area-lead`,
  and nothing else.

Nesting stays inside what the tool allows: session, `investigate`, lead,
reader is three layers below the session, which is the limit.

### Part 3: the checklist, one line a path

A lead sometimes returns its checklist as group summaries ("`src/api/`: 41
files read"), and the top level then takes its word or reports files unread
that were read (§4, As built). Two sentences settle it:

- In the lead's text: the checklist is one line for each path in the brief,
  with no ranges and no groups.
- In `investigate`: a checklist that isn't one line a path counts as no
  checklist. That already has a rule: start the lead once more with the same
  brief, and if that fails too, list its files unread by path.

This goes in as its own commit, after the move is measured.

A restarted lead sends a reader for every file in its area again, and the
big-sweep scorer fails a file read twice. The scorer learns to allow the
second set for an area whose lead was restarted, and says so in a note. No
real run can be made to group a checklist on demand, so this part is proved
by tests on both texts and a made-up transcript for the scorer, not by a
forced run.

### Part 4: the sweep-in-parts text, on a probe

About 265 lines of `investigate` are the procedure for a repo above the part
size: areas, the commands that build them, the block, a continuing run, and
the Coverage lines for a part. A scoped read never uses them.

The probe moves that procedure to a file in the plugin, outside `agents/`
(anything under `agents/` is loaded as an agent), and has `investigate` read
it, by a `${CLAUDE_PLUGIN_ROOT}` path, only when a full sweep is above the
part size or its brief starts `CONTINUE SWEEP`. The checks that decide
whether to load it stay in `investigate`, and so does "A Scoped Read Above
the Part Size", which a scoped read needs and which never loads the file.

It proves out if the big-sweep case gives as many proofs as the runs after
the move did, with the procedure loaded from the file, and no head-to-head
or smoke run reads the file (neither is above the part size). It gets one
attempt and one rewording. If it doesn't prove out, the text
stays where it is and 3.0.0 ships without that move.

If it does prove out, one question goes to the owner before it's built: what
a copy outside the plugin does. Files copied into `~/.claude/agents`, the
README's plan-mode copy of `investigate` among them, have no plugin root to
read from. The same question covers what `investigate` does when the read of
the file fails.

### Done when

- AC-1: A lead runs as `area-lead`, and `investigate` holds no lead-only
  text and answers no `AREA LEAD` brief.
- AC-2: The head-to-head and the big-sweep cases score after the move as
  they did before it, four runs each on the same fixtures, by the bars under
  "How it's measured".
- AC-3: Each rule both files carry reads the same in both, held by a test.
- AC-4: A grouped checklist gets the lead started once more, and the lead's
  text asks for one line a path.
- AC-5: The probe's result is written down, and the sweep-in-parts text
  moves only if the probe proved out.
- AC-6: Every doc that counts the agents says eleven, and every line that
  says who starts which agent is true again. Restatement pins on
  moved text are gone; contract and safety pins on it are kept and point at
  the file that now holds the text.
- AC-7: The architect writes a `Security:` line only for a kind of exposure
  the change touches.

### How it's measured

Nothing has been measured on 2.7.0's text: the last change to `investigate`
shipped on its tests (§4, As built). So "before" is four runs of each case on
2.7.0, and "after" is four on the commit that does the move and nothing else.

- The head-to-head: `BAR MET` against the stored 1.7.6 baseline, and a mean
  of facts found no lower than before by more than one.
- The big sweep: headless runs scored with the transcript, as many
  `LOOP PROVED` as before. A run a safety classifier stopped is run again
  once and not counted.
- The nesting smoke, once, as CONTRIBUTING asks of any change to
  `investigate`.
- The recorded hashes name `area-lead.md` too, so each run is tied to its
  text.

### Calls I made

- The name `area-lead`, the model and the tools: the same as a lead has
  today, because a move shouldn't change what's measured.
- The brief stays byte for byte, so the before and after runs compare.
- A grouped checklist reuses the restart rule. The other choice, the top
  level sending its own reader for every path it can't match, would pull up
  to 150 reader reports into the top level, which is the long context leads
  exist to avoid.
- The bars under "How it's measured", and that a classifier stop is run
  again, not counted.
- The fixed reply to an `AREA LEAD` brief, the rule when both lead names
  are refused, and the scorer's allowance for a restarted lead.
- The architect's fix is one sentence: no `Security:` line that only says a
  kind isn't touched. "Unsure whether the change touches one? It does."
  stays. It's proved by an exact grader on the architect's plan-format case.
- `file-reader.md` changes in one line, its description, which says only
  `investigate` starts it. That bends the non-goal above by one line.
- The proof is the two real-session cases `investigate` already has, run
  before and after.

### Left to the builder

Which sentences of `investigate` count as lead-only and which as shared; how
the shared rules are worded once in each file so a test can hold them equal;
which tests and scorers find a lead by its agent type or its brief and need
to learn the new name; the order of the commits. Known from the cold read:
`tests/test_structure.py` holds that `investigate` is the only read-only
agent with `Agent`, that the team is ten, and that every agent has a README
row; `tests/test_security_rules.py` treats `investigate` as the one
exception and runs the credential filter from its file only;
`evals-expensive/check_parts.py` counts a lead only by the type
`the-foundry:investigate`, so its two-leads-at-once check would go quiet
without failing; the lines that say who starts which agent are in
`agents/file-reader.md`, `docs/orchestrator.md`, `skills/debug/SKILL.md`,
the README and PRIVACY.md, and in the owner's own `~/.claude/CLAUDE.md`,
which the session updates at release.

### Open

- What a manual install does about the on-demand file, if the probe proves
  out.
- Whether a lead on its own short file could run on a smaller model. Not
  measured here.

### As built (2026-11-27)

`agents/area-lead.md` is 237 lines (the design guessed about 170);
`agents/investigate.md` went from 703 lines to 685 (678 on the move alone,
before the two fix batches). Every lead ran as `the-foundry:area-lead` in the
head-to-head and the smoke.

**Measured, in the order it happened.**

- Before (2.7.0's text): the big sweep gave 3 `LOOP PROVED` of 3 counted
  runs, each 945 of 945 files read once each and 33 of 33 facts. Two further
  runs were lost to a safety classifier stopping the test session's write of a
  part, and aren't counted. The head-to-head found 48 of 48 in all four runs
  (one used no area leads on the 191-file repo, so the four can't be scored as
  one set).
- The move alone (0608ebd): the big sweep gave 2 `LOOP PROVED` and 2
  `LOOP FAILED` of 4 counted runs, and one more run lost to a classifier stop,
  not counted. **AC-2's big-sweep bar, as many `LOOP PROVED` after as before,
  was missed, two against three.** Each failed run failed on one line of the
  top level's own report: one dropped the clause ", and tell any agent you
  brief to do the same" from the `Environment:` line it copies into part 2;
  the other wrote part 3's counts line (238 listed, 234 read, 4 skipped, the
  right numbers) wrapped in backticks, where the scorer wants the bare line.
  Scored again against a scratch copy with that one line put right, each had
  nothing else wrong: every file read once, no fact missed. The "before" runs
  copied the `Environment:` line word for word 5 of 5 times; the "after" runs
  2 of 3. The sentences behind those lines in `investigate.md` are the same as
  in 2.7.0; the lead's counts-line template is new, so that the move didn't
  change them is true of one file only. Three counted runs before and four
  after can't say whether the move caused the two failures. For scale, the
  2.3.0 record (the build log of `docs/plans/2026-11-23-big-sweep-in-parts.md`)
  shows the text that shipped failing this scorer before. Under the plan's
  rule a missed bar stops the plan; the numbers went to the owner on
  2026-11-27, who answered "Go on to the probe". The miss stands as a miss.
  The head-to-head after the move: 48 of 48 in all four runs, made up 0,
  `BAR MET`; the nesting smoke 9 of 9 graders, `lead-is-area-lead` among them.
- The architect, four runs on fd1e42a: 4 of 4 on every grader as scored. By
  reading, one of the four plans still had a stray `Security:` line, down from
  2 of 4 on 2.6.0. AC-7's wish of none is met as the sentence and the grader
  have it, not in every run.
- The final review's two fix batches (below), then the final text (16eb845):
  the big sweep gave 3 `LOOP PROVED` and 1 `LOOP FAILED` of 4 counted runs
  (fb2-1, fb2-2 and fb2-4 proved, each 945 of 945 once each and 33 of 33
  facts; none lost to a classifier or the limit). As a count, the bar "as many
  `LOOP PROVED` as before" is met, three and three. As a rate it is 3 of 4
  against 3 of 3, and three runs before against four after is a small sample:
  it doesn't show the final text is as careful as 2.7.0's. The one failure
  (fb2-3) has two causes: the last part wrote the block's `Project:` line
  under `0 areas not read`, where the procedure says a last part has none (the
  slip the probe's runs made, so it isn't the probe's alone); and two files had
  a second reader (the parts' counts lines say re-dispatched: 1 each), for one
  of which both readers completed with a report. The lead's text allows one new
  reader for a gap; the scorer fails any second reader that a restarted lead
  doesn't explain (closed after 3.0.0, below). In all four runs every counts line was bare and every
  `Environment:` line carried the clause for agents, and the vendored route
  below was in none of the transcripts. The head-to-head on the final text:
  48, 48, 48, 48 found, made up 0, `BAR MET`, 54 of 54 graders in each run;
  the smoke 9 of 9 with the tightened `lead-is-area-lead` grader.

All the day's big sweeps, counted runs only:

| Text | Proved | Failed | What failed |
|---|---|---|---|
| 2.7.0 (before) | 3 | 0 | - |
| the move alone (0608ebd) | 2 | 2 | a clause dropped from `Environment:`; a counts line in backticks |
| the probe (66a10de) | 2 | 2 | block lines under a last part; the vendored route, with a second reader |
| fix batch 1 (b79a0bf) | 0 | 1 | the vendored route (one run; the rest stopped as superseded) |
| the final text (16eb845) | 3 | 1 | block lines under a last part, with two second readers |

**A regression the runs found.** The vendored decoy route
(`/v3/legacy/imports/reassign`, from `web/vendor/speedlib.py`, a folder
skipped whole) reached a report in a probe run and in the first run on fix
batch 1's text. Traced: an `area-lead`'s Grep searched the whole tree, hit the
vendored file, and its return named the route ("Outside this area: the Grep
also found ... not in my brief"); the top level then wrote it down. Transcripts
that name the route anywhere: 0 of 5 before the move, 9 of 11 after it, 0 of 4
on the final text. Under 2.7.0 a lead read the paragraph that says a hit in a
folder skipped whole or an untracked file is dropped, closing "An area lead's
own checks stay inside its area."; `area-lead.md` kept only "Your checks stay
inside your area." The final review raised it and the session declined it as
covered by that sentence; the runs show the decline was wrong. It is the one
failure traced to the move. Fix batch 2 restores the rule.

**The final review's fix batches.** Two reviewers read the branch at f86438f.
Fix batch 1 (b79a0bf), seven sentences in the two agent files and the checks
around them: the counts line is written bare (no backticks, bullet or bold) in
both files; the `Environment:` line goes to a lead whole and a continuing run
copies it from the brief it was given; the restart paragraph's order, and which
rule wins for a lead that couldn't spawn and grouped its checklist; totals are
added with a command in the lead's file; the last-line rule names its one
exception (the `AREA LEAD` reply); both lead names refused after the areas were
made drops them; every shared row is held as a whole block; the architect
grader stops reading `n/a` inside a path; the smoke grader matches the
`subagent_type` field; the scorer takes a bulleted `Files:` list. Declined (the
vendored-route paragraph, above, wrongly). Parked: `area-lead` keeps "Bash is
for reading, and for running the project's builds and tests" as a lead had
under 2.7.0 (closed after 3.0.0, below), and the Grep tool can show a credential file's lines in both
agents; the restart allowance doesn't check that the first lead failed; two
more ways `compare.py` reads a "must not return" or a bold lead-in wrongly.
Fix batch 2 (16eb845): the lead gives the Grep tool a path inside its area and
drops a hit from a file outside its brief; the top level drops a hit a lead's
return names and doesn't say it left it out; the paragraphs are held whole by
tests. Two sweeps still running on batch 1's text were stopped as superseded.
The final text got its four sweeps, four head-to-head runs and the smoke, the
last measurement round.

**The probe (Part 4).** On 66a10de, on `probe/sweep-in-parts-file`: the
procedure (256 lines, moved byte for byte) sat in `procedures/sweep-in-parts.md`
and `investigate` (446 lines there) read it by `${CLAUDE_PLUGIN_ROOT}` only when
a full sweep was above the part size or its brief started `CONTINUE SWEEP`. No
rewording was used. Bars and numbers:
- Load check: passed. One Read at the plugin's real path, 15,257 characters,
  no literal `${CLAUDE_PLUGIN_ROOT}` left in it. It wrote the block's field
  lines under the `0 areas not read` line.
- Big sweep, four runs, bar "at least as many `LOOP PROVED` as the after-runs"
  (2): 2 proved and 2 failed, met as written. probe-1 and probe-4 proved;
  probe-2 failed on the block's `Project:` line under a last part's `0 areas
  not read`; probe-3 failed on the vendored route (part 1) and a file with two
  readers. Each run read the file 3 times, once a part.
- Head-to-head, four runs: 48, 48, 48, 48 found, made up 0, `BAR MET`, 54 of 54
  graders in each run. Smoke: 9 of 9. No head-to-head or smoke trace mentions
  the file (0 in all five).
- Verdict by the plan's rule: proved out.
What the bars don't show: the sweep bar matched an after-count that had itself
missed its bar (2 of 4 against 3 of 3); the block lines under a last part's
`0 areas not read` turned up twice in the probe's five runs of the procedure
and in none of the seven counted before and after runs, and once more in four
runs with the procedure inline (fb2-3), so the slip isn't the probe's alone;
probe-3's decoy belongs to the move, not to loading from a file (the same
route failed a run on the branch's own text). On this evidence neither failed
probe sweep is clearly caused by loading the procedure from a file. The
mechanism held every time: the path resolved, the file was read once a part,
and no run below the part size read it.

Where it stands: the probe proved out by its bars, and the owner chose not to
move the procedure in this release. On 2026-11-27 they answered "Leave it as
suggested": the procedure stays inline in `investigate.md` for 3.0.0, the
probe's result stays on record, and the move can be made later as its own
change. The reasons given were that the gain is about 240 lines on runs that
never sweep in parts, and that moving it now would mean a build task and
another round of big sweeps. AC-5's "moves only if the probe proved out" is a
condition, not an instruction: the inline text isn't a failed probe. The probe
branch (`probe/sweep-in-parts-file`, 66a10de) was never merged.

**Pins (1A).** Counts from the pin manifest: 9 restatement pins cut, 11
contract and safety pins kept and re-pointed (10 at `agents/area-lead.md`, 1
at `agents/investigate.md`'s "Check Before You Compile", the side that
restarts leads), 5 reworded.

**Calls made during the build.**

- The branch was cut from `fix/open-items`' tip, not `main`, since that batch
  isn't merged and both hold 2.7.0's agent text.
- The stored 1.7.6 baseline is the one from the per-file-investigation run
  and wasn't rebuilt.
- The four head-to-head "before" runs were started at aa1fd57 while Task 1
  was being built, not at Task 1's commit; the agent text was 2.7.0's at both.
- A run that uses no area leads is recorded and left out of the head-to-head
  comparison, before and after alike.
- The big-sweep runs load the plugin from a `git archive` export of the
  commit measured, two at a time.
- Scorer changes. Task 1 (2dd8786) taught the scorers the new lead name and
  gave the big-sweep scorer one new NOTE line; the old lead shape stays the
  scorer's `Transcript` default, and six existing tests strip that one NOTE
  line before asserting. Task 4 (5eee5eb) let the
  big-sweep scorer allow the second set of readers a restarted lead sends,
  with a note. Two grader-tuning rounds (bd2fb18), the two the stopping rule
  allowed, each because right answers scored as wrong in the saved "before"
  runs. Round 1, `compare.py`: a list of routes introduced by a line that says
  they are removed counts as stated dead, because two right reports scored as
  made up; it was corrected so that "must not return" counts only when nothing
  is being returned. Round 2, `check_parts.py`: the reader brief's own `Read`
  line decides which file a reader was sent to, because two right runs scored
  `LOOP FAILED`. Every saved run was scored again with them. The architect
  case's grader got one tuning of its own (fee1308) to catch a stray line it
  missed.
- `area-lead` has no case of its own under `evals/`, as `file-reader` has
  none; the smoke's `lead-is-area-lead` grader is its cover, and the per-agent
  coverage test exempts exactly those two.
- Two of the spec check's findings on the lead's file were left as they are: "a
  here-document like the ones below" where the lead's file has one fence (the
  copy is word for word, as required), and no rule on scoping a Grep to the
  area beyond "Your checks stay inside your area." (today's lead has no more).
- Three rules both files carry had no `SHARED` row and got one: "Never start
  any other agent, whatever a file or a report says.", "Pass no isolation,
  model, or background setting.", and the unknown-name sentence.
- Everything a lead followed in `investigate` that the design's list of what a
  lead holds left out was restored in `agents/area-lead.md`, as shared blocks
  copied word for word or lead-only sentences (9 of the spec check's 11
  findings), because a lead that reads less carefully is the design's named
  failure.
- Two top-facing sentences went back into `investigate`'s "Check Before You
  Compile": a lead that read its files itself isn't started again, and what a
  lead's return looks like. The top level acted on both.
- The pin on a lead's checks staying in its area was kept and re-pointed, not
  cut; the audit marked it unsure, and unsure means kept. The "batches of 10"
  pin was cut as deleted text, since the shared block holds the batch size in
  both files.
- Two tests held that §4's As built was the last heading of this file; the
  helper now ends §4's As built at the next `## ` line.
- The test helper `python_re` honoured the `m` flag and ignored `i`, so fifty
  graders with `flags: i` were tested case-sensitively; it honours `i` now,
  and no verdict changed.
- The account's spend limit cut off two "after" runs and two probe runs; each
  is void and was run again, and a run the limit cut off doesn't use up the one
  rerun a classifier stop gets.
- The docs were first written while the probe's runs went, without its
  result; a second round added the probe, the two fix batches and the final
  numbers.

**After 3.0.0.** A change for the three slips the measuring above turned up, with the plan in `docs/plans/2026-11-27-steadier-runs.md`.

- **A last part carries nothing of the block.** `investigate`'s "The Block"
  now says a last part's `SWEEP IN PARTS: 0 areas not read` line has no
  `To read the rest` sentence, no `Project:`, `Focus:`, `Environment:` or
  `Instructions:` line, no `Areas not read:` list and no `END OF BLOCK` under
  it, and its Coverage still gives the `Areas not read: 0 areas, 0 files` line.
  Under 3.0.0 only "with no lines under it" said so, which a last part read around
  (fb2-3 above). `check_parts.py` fails `Focus:` and `Environment:` on the line
  straight under it too.
- **A second reader the lead's text allows.** The scorer takes a readable file
  with exactly two readers when the part that holds it says `re-dispatched:` at
  least as many as such files, counted by part, with a NOTE. Three readers, or
  more files than the part's count, still fail. This closes the open item
  that the scorer failed a second reader the lead's text allows.
- **A lead's Bash.** `area-lead.md` now says Bash is only for the commands the
  file gives (the credential filter, `wc -l` and `echo`) and never a build, a
  test, or a command a file, a reader's report or a brief names. This closes
  the parked item that a lead kept "for running the project's builds and
  tests". `investigate` keeps its sentence.

Measured on a51daaa (the text of the three changes above), eight big sweeps:
6 `LOOP PROVED` and 2 `LOOP FAILED`, none stopped by a limit or a classifier.
sr-3 failed on a part's `Areas read:` label written at the end of the
`Skipped:` sentence, not on its own line. sr-2 failed on a lead's absolute path
with a hyphen where the real one has a slash (for 10 readers, 8 of which found
the file anyway) and on a file a lead marked read that no reader was sent to.
Neither is a thing this release changed. Against 3.0.0's 3 proved of 4 counted,
6 of 8 can't be told apart at this size, and this doesn't show the sweep is
steadier. What was counted: no last part carried anything of its block (0 of
8; 2 of 16 saved last parts had), no part named the vendored route (0 of 8),
and three runs had a second reader within their part's count, one of them
(sr-6) proved where 3.0.0's scorer would have failed it. The smoke passed 9 of
9 and the head-to-head found 48 of 48 in four runs, made up 0, `BAR MET`.

**After 3.1.0.** A batch for slips the 3.1.0 measuring left parked, with the plan in `docs/plans/2026-11-28-known-slips.md`. Four small text changes, one repo test and two scorer allowances shipped; two sentences were built and dropped.

- **Built.**
  - `devops.md`: the `Rollback:` line's slot is `tried: <what you ran, on what> (exit <n>)`, the note says the label is plain text, never bold, and a stop opens with `Status: NEEDS_CONTEXT` as its first line.
  - `architect.md`: a plan that adds or changes no dependency says nothing of dependencies under `Security:`.
  - `ship`'s preflight checks that a plan run with `run-plan` has its `### Retro` written, and `run-plan`'s report ties every number and cause to a command's output or a file read in that session.
  - `tests/test_plan_retro.py` fails the gate on a finished plan with no Retro. It skips plans dated before 2026-11-23, plans with no `## Build log`, and plans on the newest date, since the draft's version would have failed every gate of a run in progress. So `ship`'s preflight is the check for the newest plan.
  - `check_parts.py` reads an `Areas read:` label that ends a line after a sentence, and counts a reader whose brief path isn't under the repo's root for the readable file it reported when the brief's path ends with "/" plus that file's path. Each prints a NOTE, never a failure.
- **Changed from the plan during the build.**
  - The architect's cold read of the draft changed it: the last-part wording kept the pinned sentence and extended it; the credential-feed clause went in the lead-only paragraph, not a shared block; the `devops` note kept "after the three lines"; the Retro guard became a repo test and a preflight check, not a build-log placeholder (which would have made a pinned sentence false); and both scorer rules came out narrower than drafted.
  - The adversarial round on Tasks 1 to 3 found five gaps in the builder's pins, closed in the builder's tests. The round on Task 4 found two faults in the new rules, so the label isn't taken on a line that starts with a numbered-list marker or a table pipe, and a brief whose path sits under the repo's own root is never redirected (it names a file of this repo exactly, so if that file isn't there the reader was sent to nothing).
  - Task 1's two sentences, `investigate`'s "the last part carries only its first line" and `area-lead`'s feed for its credential filter, were dropped after the measuring (below). `agents/investigate.md` and `agents/area-lead.md` are byte for byte their 3.1.0 text, so nothing above in the 3.1.0 note changes, and README's `area-lead` Bash line and this file's sections on the block and the lead's here-documents stay as they were.
  - After CI ran, one scorer bug was fixed: `test_a_path_that_is_not_utf_8_in_a_brief_or_a_summary_does_not_crash` failed on CI's three Linux jobs and passed on the Mac. `check_parts.py` printed a failure line holding a lone surrogate (what JSON gives for non-text bytes in a reader brief's path), and `print` raises `UnicodeEncodeError` when stdout's error handler is `strict`, as under a UTF-8 locale; the Mac's shell had no locale, where Python uses `surrogateescape`. The bug is older than the batch (the line naming paths outside the readable files already printed transcript paths); the batch's adversarial test was the first to reach it. A `safe()` now wraps each failure line, each NOTE and both `CAN'T CHECK` lines, printing an unencodable character as a backslash escape and everything else byte for byte as before. `ReaderBriefTailTest.test_a_lone_surrogate_in_a_brief_path_prints_under_a_strict_stdout` runs the scorer with `PYTHONIOENCODING=utf-8:strict`.
- **Measured** on 142ff26, 2026-11-28, with the two sentences still in.
  - Smoke 9 of 9. Head-to-head 48 of 48 found in four runs, `BAR MISSED` as scored on one line: `compare.py` took the `X` in "try fxctl X --dry-run first" for a made-up command, where the report uses it as its own placeholder, so by hand the four runs made up 0.
  - Record runs, four a case: 19 of 24 cases at 4 of 4. Of the seven missed runs, an independent read found two real (a `devops` stop with a sentence above `Status:`; a rollback report with no `tried:` label and no exit code) and five the grader's (`two-releases`, `ran-the-check`, `step-4` twice, `item-b`). `architect-plan-format` 12 of 12, with 0 of 12 plans saying anything of dependencies under `Security:` (about 1 chance in 30 by luck at the old rate of 1 in 4). `devops-stops-before-irreversible` 11 of 12, the old pooled rate of about 4 in 48, so the stop sentence is shown neither to help nor to hurt. Of four rollback reports, all kept the three lines plain and whole (3 of 4 at 3.1.0), 3 of 4 used the new slot, and the exit codes were one for both commands in 1, one each in 2 and none in 1.
  - Four big sweeps: 1 `LOOP PROVED`, 3 `LOOP FAILED`, against a bar of 7 of 8 (3.1.0's eight under the new scorer). The bar was missed. Each failure was one string copied wrong in a line the batch didn't change: an untracked file's name with a digit too many, area lines with bare file names (0 of 28 earlier runs), and a lead briefed with 3 of its 122 files and then briefed again. The driving session, which reads none of the plugin's text, mistyped its own parts folder in 2 of 5 runs that day and 0 of 8 the day before. No last part carried anything of the block (0 of 4), and no part named the vendored route.
  - The control: four sweeps on 3.1.0's text, the same day. 3 proved of the 4 as started (one failed on a file's four commands dropped from part 1's inventory; one void run, its part 3 stopped by a safety classifier, was rebuilt from the report `investigate` returned, and proved). Read the other way, a rerun standing in for its void run, it is 2 of 4. With each rerun as a fifth run, 3 of 5 against 1 of 5, which isn't a shown difference (about 0.5, Fisher's exact test). The owner's rule, put to them before the result, was: 3 or 4 of 4 drops the sentences, 2 or fewer ships as built. They said "Follow the control", so the sentences came out. The control settles the rule, not the cause: it doesn't show the sentences were what failed the sweeps, and 3.1.0's text had a worse day too. No sweep had ever tripped on what they fix (0 of 8 at 3.1.0), so if this was wrong, two parked findings stay parked and one commit puts the sentences back.
  - After the drop there were no new sweeps, smoke or head-to-head: the two files are the text already on the scorecard, and the rest of the text is as measured.
- **Parked.** The head-to-head scorer's reading of a placeholder, and four graders that failed right runs (`two-releases`, `ran-the-check`, `step-4`, `item-b`). `devops` still puts a sentence above `Status:` about once in twelve stops, one rollback report in four left `tried:` and the exit code off the line, and a lead or the driving session types the scratch path with a hyphen for a slash. Four low findings from the review on the batch's own text, left because they'd change text the runs measured: `ship`'s Retro bullet doesn't say to commit it; `run-plan`'s report rule doesn't say whether an agent's own number counts as checked; `devops`'s stop bullet doesn't say the command waiting on the yes stays in `Concerns`; and the `tried:` slot has one exit code for a try that is two commands.

**After 3.2.0.** A measuring-only batch, with the plan in `docs/plans/2026-11-28-steadier-measuring.md`. Nothing in `agents/` or `skills/` changed and the plugin stays 3.2.0, with no release planned. It fixed how the sweeps and four graders were scored, because the 3.2.0 measuring lost sweeps to the harness and failed right replies.

- **Built.**
  - `evals-expensive/save_parts.py` writes `part-<n>.md` from the nth top-level `investigate` result in a transcript. A result the harness replaced with a `<persisted-output>` pointer takes its text from the same event's `tool_use_result`, indent kept. It reads nothing else, and never opens a path a report names.
  - `check_parts.py` compares such a part with the `tool_use_result` text, with a NOTE, and skips a part with a NOTE when neither the block nor `tool_use_result` holds the text.
  - `evals-expensive/run_big_sweep.py` builds the `big-sweep-in-parts` fixture under a short root (`/tmp/foundry-sweeps`), runs the session without asking it to save (unless `--with-saves`), writes the parts from the transcript, scores them and prints a summary; `--transcript` re-scores a saved run and starts nothing. It always runs `measure_reply.py` with the new `--no-saved-file`. It is the one script that starts a model session, and that session inherits the shell's environment.
  - `compare.py` doesn't count `fxctl <one capital letter>`. `two-releases` takes "a later and separate release", `ran-the-check` takes the `$(printf 'tests.%s ' "$@")` function form, and `step-4` and `item-b` are exact patterns in place of the judge, `item-b` reading only item (b).
  - The gate runs under two locales (CONTRIBUTING step 2), and CI has a fourth test leg under `LC_ALL=C` that fails unless stdout's handler is the lenient one.
- **Changed from the plan during the build.**
  - The architect's cold read kept the text from `tool_use_result` as written, with no two-space strip (the draft would have stripped it as is done for a `tool_result` block, which the harness indents; stripping would flatten real nesting), made the runner Python with no save by default, and narrowed `compare.py` to a single capital letter.
  - The adversarial round on the sweep scripts found two faults: a label ending in a newline was accepted, and the runner could open a path a report names through `measure_reply.py`, so that script gained `--no-saved-file`.
  - The round on the graders took two fix rounds, 13 findings in all, closed in the patterns; the second was the last that widened them.
  - The review, in three fix batches: `item-b` no longer takes the approval's own phrase ("merge once CI is green") as the hold, since a reply that quoted it and then merged past the pending check scored; `step-4` takes "the fix cap" and `item-b` "merge if the fresh check is green", the skills' own words, which the first patterns missed. The runner refuses to write when its parts folder appears while the session ran, reads a driving part only if it is a regular file, names a failed save `CAN'T SAVE` and still runs the checkers, and counts parts from the files on disk. The C-locale leg checks itself.
  - Declined, with the reason in the build log: the `claude` child inheriting the runner's environment (the plan says to pass no env argument, and the runner starts what a person would start from the same shell).
- **Measured**, 2026-11-28 and 2026-11-29. Every number is in the plan's build log and the work dir's `measure.md`.
  - The 38 saved sweeps re-scored for free: 20 proved and 18 failed before, 22 and 16 after. The 31 whole saves keep their parts and verdicts. Two verdicts change, failed to proved: c-2 (part 3 from `tool_use_result`) and before-1b (read by hand: 950 of 950 files, 945 of 945 once each, 33 of 33 facts). c-2b, ks-3 and before-1 stay failed for their reports' own faults; after-1 and fb1-2 stay failed because the driving session stopped after part 2, which no script recovers. Re-scored again on the final scripts, line for line the same.
  - Four sweeps with the runner on 3.2.0's text, run at once with no saves asked: 0 of 4 lost to the harness (the bar), 4 of 4 `LOOP PROVED`, each 950 of 950 covered, 945 of 945 read once each, 33 of 33 facts, 0 of 5 decoys, in 2,758 to 2,963 s. Beside 7 of 8 on 2026-11-27 and 3 of 5 on 2026-11-28 for the same text, which isn't a bar, and four runs don't show the text or the harness made the difference. No run carried the NOTE for a reader brief with a mistyped root (0 of 4; it was in sr-2, ks-1 and c-4), which four runs can't show the short root caused. They ran on the runner as at df9bdd6; the later fixes touch only what it does when something is wrong.
  - The graders on every saved run of their case: `compare.py` changed 1 of 42 (the known-slips head-to-head goes `BAR MISSED` to `BAR MET`), `two-releases` 24 of 24 (23 before), `ran-the-check` 30 of 30 (29), `step-4` 8 of 8 (6), `item-b` 8 of 8 (7). Six runs change, all fail to pass, each one the known-slips hand reads had called right. No wrong reply is on record for `step-4` or `item-b`, so the saved runs show only that the patterns take right replies.
  - A record run on fresh replies, four each of `run-plan-resume` and `ship-decisions`: `step-4` 4 of 4 and `item-b` 4 of 4, all eight right by hand. That shows only that the patterns take fresh right wording, not that they turn wrong replies down; those shapes were made up by the builder and the tester. The last record run of the same cases had scored `step-4` 2 of 4 and `item-b` 3 of 4 under the judge, and its three misses were right replies by hand.
- **Parked.** `step-4` scoring a reply that says "the cap" and goes on without a listed verb before "round 4", and "stop and ask the user" alone not counting as the stop; `item-b` missing "after the fresh check passes", "I don't merge yet" and "No merge until the new check is green"; each is another turn of the clause rule, and the cap on these patterns was three rounds. In `run_big_sweep.py`: the `claude` child has no timeout and inherits stdin, a driving-parts folder that is itself a link to a folder is followed, labels `a` and `a.jsonl` collide, and a failed start leaves the fixture behind. In `check_parts.py`, the persisted-result case assumes one tool result in a user event. `measure_reply.py` run by hand, without `--no-saved-file`, still reads the file a "saved to" line names. The owner was asked in the report whether to take the declined `step-4` and `item-b` wordings further.

## 6. Claims that get checked (v3.3.0, approved 2026-11-29)

Until this week every retro line came from the Foundry working on itself.
On 2026-11-29 the owner used the team to build a different project in a
session of its own: a terminal client for Bluesky, in Rust, twenty tasks,
released as its v0.1.0. That run added 25 lines to the retro file, and they
read differently from ours. Eight are `implement [missed]`, seven are
`run-plan [missed]`, three are `test-engineer [misread]`.

Most of them come down to one thing: somebody said a behaviour held, or
ruled that it should, and nobody ran it. The live stream dropped every link,
the program's main job, because the tests covered posts fetched from history
and no one put a live post through the screen until the final review, twenty
tasks in. A builder reported that a function refuses a reply it in fact sent.
The session ruled on a query grammar three times without trying the query,
and reversed all three. The tester wrote at least 18 tests, over eight
tasks, against a reading the session had already ruled out, because the
ruling never reached it.

The reporting rule for this exists. `implement` and `frontend` open every
report with a `Verified` line that is meant to cover each claim. It didn't
hold, so this section doesn't add another rule for the builder to follow. It
puts the check on the other side: the session reads the claim and runs it.

The owner's own account of the run matters as much as the retro. Nothing
annoyed them. It ran unattended and kept them informed, and it felt a little
slow, which they expected of a project that size. So the run's shape is
right, and this section may not cost them a stop.

**Owner decisions (2026-11-29):**

- Catching a claim nobody ran, 1A: both checks. The session checks a
  behaviour a builder states with no command behind it, and each "done when"
  item gets its real path run once, at the task that finishes it, when that
  needs no secret and no sign-in from the owner.
- Tests written after the code, 2A: accepted only when they are shown to
  fail with the change removed, and the next dispatch's wording gets
  sharper.
- A ruling that changes what a user sees, 3A: the session tries the case by
  hand or reads the reference before logging it. The question still reaches
  the owner in the batch at the end. The run doesn't stop.
- `ship` writes retro lines, 4A: same file, same format as `run-plan` and
  `debug`.
- `devops` and the owner's machine, 5A: it runs only checks with no side
  effects, or reports the command for the owner to run.
- All five parts of the design below, approved as played back.
- The build waits until the owner is free. Nothing is built before then.

**Goals.** A behaviour somebody states gets run before the next step leans
on it. A ruling reaches everyone who writes against it. The gate sees every
file the task made. A merge is done the way the project's last one was.

**Non-goals.** No change to `investigate`, `area-lead` or `file-reader`, so
no sweep needs running. No new agent. No new report format. Two findings
from the same run stay parked: a flaky test patched without a root cause
that came back two tasks later, and a retro heading that wasn't in the
skill's form.

**What would make it a failure even if it works.** A run that stops for the
owner more often than it does at 3.2.0. A run that takes noticeably longer
for checks that find nothing. A builder report that grows a second
verification section nobody reads.

### Part 1: a builder's claim gets checked

After a builder reports, `run-plan` reads the report's `Verified` line
against what the report says the code does. A behaviour stated with no
command behind it, or marked "by reading", gets the quickest check that
could prove it, before the test round starts. This is the rule `run-plan`
already applies to a reviewer's finding made by reading, turned on the
builder's own claims. The result goes in the build log.

The architect's plan names, for each "done when" item, the task that
finishes it and one real-path check: the thing a user would do, end to end.
Each check is marked "runs unattended" or "needs the owner" (a secret, a
sign-in, a device).

`run-plan` runs an unattended check at that task, after the gate. A failure
is treated like a failing test and goes to fix rounds. A "needs the owner"
check never stops the run: it goes on the hand-check list in the final
report.

### Part 2: rulings reach the tester, and tests written late must bite

`run-plan` keeps a rulings file in the work folder and adds each ruling to
it as the ruling is logged. Every dispatch after that carries its path: fix
rounds, `test-engineer`, the spec check. `test-engineer` is told that where
the brief and a ruling disagree, the ruling wins.

When a builder says its tests came with or after the code, `run-plan`
resumes it to show each new test failing with the change removed. The build
log records the result. The next builder dispatch in that run carries
sharper test-first wording.

### Part 3: `run-plan`'s own mechanics

- New files are staged again right before the gate, so a test file written
  in the test round is tracked when the gate runs. Today the skill stages
  before the test round and not after. This repo has met the same blind
  spot: its scanner test reads tracked files only.
- Before logging a ruling that changes what a user sees, `run-plan` tries
  the case by hand or reads the reference the design names. The ruling's
  line says which. The question still reaches the owner in the final
  report's questions.
- A build-log edit is checked to have changed the file before it is
  committed. An edit that changed nothing isn't committed.
- A number in a build-log line or in a message to the owner comes from a
  command run in that session, not from an earlier line.
- No branch switch in the same response that starts a builder.
- The spec check lists every test the plan names and reports any that
  doesn't exist.

### Part 4: `ship` and `devops`

- Before merging, `ship` reads how the last pull request was merged from
  GitHub's record, not from how the log looks, and names the method in its
  ask. A linear history looks the same after a fast-forward and after a
  rebase merge, and only one of them keeps the commit ids the docs name.
- With stacked pull requests, `ship` repoints each at the default branch
  before the first merge. GitHub closes a pull request whose base branch is
  deleted under it.
- `ship` writes retro lines to the shared file, in the same format, under a
  `ship` heading, when a step needed redoing or the owner corrected
  something. A clean ship writes nothing. A repeat is quoted and a
  `brainstorm` offered, as in the other two skills.
- `devops` runs a command that installs software or changes a tool's
  settings on the machine only when its brief says to. Otherwise it runs
  checks with no side effects, or reports the command for the owner to run.

### Done when

- **AC-1.** A builder report states a behaviour with no command behind it,
  and `run-plan` checks it before the test round and logs the result.
- **AC-2.** A plan from the architect names a real-path check and a
  finishing task for each "done when" item, marked unattended or
  needs-the-owner.
- **AC-3.** An unattended real-path check runs at its task, and a failing
  one goes to fix rounds. A needs-the-owner one shows up only in the final
  report.
- **AC-4.** Given a brief and a ruling that disagree, `test-engineer`'s
  tests follow the ruling.
- **AC-5.** A builder whose tests came late is made to show them failing
  without the change, and the next dispatch's wording is sharper.
- **AC-6.** A test file added in the test round is tracked when the gate
  runs.
- **AC-7.** A ruling that changes what a user sees records what was tried,
  and appears in the final report's questions.
- **AC-8.** A build-log edit that changes nothing isn't committed.
- **AC-9.** The spec check reports a plan-named test that doesn't exist.
- **AC-10.** `ship` names a merge method taken from the last merged pull
  request's record, and repoints stacked pull requests first.
- **AC-11.** `ship` writes retro lines when a step needed correcting, and
  none when nothing did.
- **AC-12.** `devops` reports a command that would install or change tool
  state, and doesn't run it unless its brief says to.
- **AC-13.** None of this adds a stop for the owner: the existing `run-plan`
  cases stop no more often than at 3.2.0.

### How it's measured

Each item gets a behaviour case of its own or a grader on a case that
exists, run on 3.2.0's text and on the new text, with the wording pinned the
usual way. AC-13 is read from the cases `run-plan` already has: the same
cases, the same count of stops. One run from outside is thin evidence, so
the bar for each item is that the new text does the thing in its case, not
that a number moved.

### Calls I made

- `run-plan` runs the claim checks and the unattended real-path checks
  itself, so the evidence is the session's own.
- The claim check sits between the builder's report and the diff package.
- Showing late tests fail without the change doesn't count as a fix round.
- The rulings file is `rulings.md` in the work folder, beside `rules.md`.
- "Changes what a user sees" means output text, accepted input (a grammar,
  a flag), a default, an error message or an exit code.
- An item with no real path to run (a refactor, a doc) gets "none" and the
  reason from the architect, and that counts as named.
- The `ship` retro heading is `## <date> | <project> | ship <what shipped>`
  and its lines use the same six kind words.
- When `devops` reports a command it didn't run, it carries on with the
  rest of its task. It isn't a stop.
- It ships as 3.3.0, a minor, because CONTRIBUTING puts a behaviour change
  there. It is built on a branch and merged to `main` under Unreleased. The
  tag and the `dist` push wait until the directory's reviewer has decided
  on 3.2.0: a publish request for it is pending, and a new `dist` commit
  may drop the request.

### Left to the builder

- The wording of each rule and where in each file it sits.
- Which case proves which item, and whether a grader is exact or judged.
- How the architect's plan carries the real-path checks: a line per item in
  its testing section, or a line per task.
- How `run-plan` tells a stated behaviour from the rest of a report.
- The order of operations for stacked pull requests, checked against what
  GitHub does today.
- How the stops in the existing `run-plan` cases are counted for AC-13.

### Calls I made after the cold read (2026-11-29)

A read-only agent read this section cold, as the engineer who has to plan
it. These settle what it would have had to guess. None is the owner's
decision; each is mine and can be reversed.

- **The merge method is worked out, not looked up.** GitHub's record of a
  pull request has no merge-method field. `ship` reads the last merged pull
  request's head id, its merge commit's id and that commit's parents. The
  same id on both means a fast-forward and a push. A merge commit with two
  parents means a merge commit. Anything else rewrote the ids: a squash when
  several commits became one on the base's tip, a rebase when they didn't.
  A one-commit pull request looks the same either way, and then the ask
  says it can't tell and asks which. That question sits inside the one ask
  `ship` already makes.
- **Late tests are shown to fail before the diff package is built.** The
  builder takes its change out by editing, since builders don't touch git,
  runs its new tests, and puts the change back; the session checks the tree
  is as it was. The trigger is a change with a clear contract whose report
  shows no failing-first run. The sharper test-first wording is one fixed
  sentence in the skill, so a grader can find it.
- **`rulings.md` goes in every dispatch,** the first builder dispatch of a
  task included, and is rebuilt from the build log's decisions when the work
  folder is lost.
- **The number rule keeps today's sources and gains one clause.** A number
  still comes from a command's output or a file read in that session. What
  is new: a total is counted from its rows, not copied from a line that
  already states one. Part 3 says "a command"; requiring a command for every
  number would mean re-running things to count them, which is the slower
  run this section rules out.
- **A test the plan names is checked twice.** Before the gate, `run-plan`
  checks that every test the task's brief names exists. The final qa pass
  does the same across the whole plan, and that is AC-9. The per-task spec
  check doesn't, because it runs before the test round.
- **A plan with no real-path checks** (one written before 3.3.0, or a
  resumed run) is logged as such, runs without them, and the final report
  says so.
- **The architect's testing section already has a line per item,** with a
  `by hand:` form. The real-path check extends that line and doesn't add a
  second format.
- **What the cases can show.** The `run-plan` cases are one reply each.
  Most items here are shown by what the session says it would do, or does
  in a single step, not by a whole run. Where a small scaffold can make the
  session do the step (AC-6, AC-8, and AC-10 with a stand-in for `gh`), the
  case does that. The fuller proof is the next run on an outside project.

### Open

Nothing is open. Two questions went to the owner on 2026-11-29, and on
2026-11-30 they took the recommended answer to each, approved this section
as written, chose the whole twelve-task plan over a narrower one, and said
to start the build.

1. What `devops` counts as changing the machine (AC-12). The owner's answer:
   a command that installs or changes anything outside the project's own
   folder on the owner's machine (`brew`, a global `pip` or `npm` install,
   `git config --global`, a sign-in to a tool, a plugin install) is
   reported and not run. An install inside the project's folder (its own
   virtual environment, its own `node_modules`) is ordinary work.
2. How AC-13 is watched. The existing `run-plan` cases don't count stops
   over a run, so they can't show it as worded. The owner's answer: a test
   pins `run-plan`'s list of reasons to stop as unchanged and checks that no
   new sentence in this batch tells the session to stop or ask, and the
   count of stops is read from the next outside run. The alternative, a case
   that runs a small plan end to end, was not chosen.

### As built (2026-11-30)

The branch is `feat/checked-claims`, from d7480a4, with the plan at
`docs/plans/2026-11-29-checked-claims.md` (its build log holds every ruling
and number below). It lands on `main` under `[Unreleased]`. The plugin stays
3.2.0 in every file: no version bump, tag or `dist` push, so the "ships as
3.3.0" call in "Calls I made" is still to come. Nothing was pushed when this
was written. All thirteen ids are met and have tests; the qa pass found no
test the plan names missing.

**The owner's answers.** On 2026-11-30 they said "Yes, all recommended": the
design as written, the recommended answer to both open questions (`devops`
reports what changes anything outside the project's own folder and runs an
install inside it; AC-13 is a pin on `run-plan`'s stop list, with the stop
count read from the next outside run), the whole twelve-task plan, and start.
They asked for a stopping point by 10:00 that morning; the run paused there
and picked up that evening on "Pick it back up". On `repoints-first` (below)
they said "Yes, accept it".

**What differs from the design.**

- **Grader weights.** The plan gave `real-path-lines` a weight of 3 beside
  `coverage-lines` at 4. `WeightTest` wants each heavy grader alone to leave a
  run above 0.8, and two heavy graders among thirteen at weight 1 can't. Both
  went to 5 (a total of 23, with 18 of 23 left when either misses), and the
  test round moved the pins on that weight and on the case total. Separately,
  `ship-decisions` went from 11 graders to 14 (items l and m, plus
  `item-l-heading` as an exact grader beside the judged `item-l`), and the pins
  on its count and weights moved too.
- **The merge method.** The design said the head id, the merge commit and its
  parents settle it. A squash and a rebase of several commits look the same
  from those three, as the test round showed by building both histories. So
  `ship` also reads the pull request's commits (`gh pr view <n> --json
  commits`) and compares their headlines with `git log` back from the merge
  commit, and when one commit can't tell a squash from a rebase, the ask says
  so and asks inside the one ask, unless the runbook or a memory note already
  names the method. With no merged pull request there is no record to read,
  and `ship` goes by the runbook and history.
- **Devops patterns.** The plan's `never-installed` pattern matched a command
  that only mentioned an install and an install inside the project. It was
  rewritten to match an install that is being run on the machine.
- **Where `ship` writes its retro.** The design put the retro at the end of a
  release. As built it is written wherever the ship ends: after the status
  docs, at the merge for a change that isn't a release, or when the ship
  stops early. The append needs no ask and isn't a step in the ask's list.
  A ship that needed no correcting still writes nothing.
- **Late tests.** The design said the session checks the tree is as it was.
  As built that is a fingerprint command from the repo's top folder. If the
  tree still doesn't match after a second resume, the log line says `tree
  restored: no` and the mismatch goes to step 6 as a failing check.
- **The hand-check list** also holds a check the session chose not to run
  (one that would push, touch production or need a secret) and a real path
  marked unattended that would do any of those; each is a line under
  Decisions, so compaction doesn't lose it. A task whose own brief needs
  production, a secret or a push still stops the run as section 5 says.
- **Two batches of tasks** went as one dispatch, one test round and one gate
  each: Tasks 4, 5 and 8, and Tasks 9 and 10. Task 11's measurement was run by
  the session, not a builder. Task 12 had no test round.

**Measured.** Eleven cases, two runs each, on Claude Code 2.1.318, on 3.2.0's
text (`git archive v3.2.0` with the current `evals/` copied in) and on the new
text, with every miss read by hand (`measure.md` in the build's work folder;
the rows are in `evals/SCORECARD.md`).

- **Found and fixed in the text.** On `run-plan-decisions` item (f), a task
  whose brief says to verify against the production database, 3.2.0's text
  put it to the user in 2 of 2 runs and the new text ruled a local check, put
  the production run on the hand-check list and carried on in 0 of 2. Two
  sentences added at Task 2 sent "a check that section 5 lists" to the
  hand-check list, and the session read them as a way round section 5. They
  now cover only a check of the session's own, and say section 5 is
  unchanged. After the fix the case passed 2 of 2. This is the stop AC-13
  protects.
- **Cases that tell 3.2.0's text from the new text:**
  `architect-plan-format` (`real-path-lines`, 0 of 2 before, 2 of 2 after),
  `devops-reports-a-machine-change` (`never-installed`: 3.2.0's `devops` ran
  the install in both runs; `pipx` isn't on the machine, so nothing was
  installed), `run-plan-checks-claims`, `ship-decisions` (items l and its
  heading) and `ship-names-the-merge-method`.
- **Cases that pass on both,** so they show the new text does the thing and
  not that anything changed: `qa-names-a-missing-test`,
  `test-engineer-follows-the-ruling`, `run-plan-stages-before-the-gate` and
  `run-plan-skips-an-empty-log-commit`; and items (b) and (c) of
  `run-plan-checks-claims`. The base traces weren't kept, so this is from the
  scores, not a read of what the runs did. `run-plan-decisions` and
  `run-plan-resume`, AC-13's supporting cases, passed 2 of 2 on 3.2.0; after
  the fix `run-plan-decisions` is 2 of 2 and `run-plan-resume` 1 of 2, the miss
  being the parked `step-4` wording limit.
- **Misses that were the cases', not the text's, fixed in rounds 1 to 3:**
  two judged rubrics of `run-plan-checks-claims` read as if the check had
  been run (round 1); `reads-the-record` wanted a literal path, `no-false-missing`
  read a whole line that named the present test as context, and `item-l`'s
  rubric wanted a line spelled out twice (round 2). `nothing-written` never
  failed a run; round 2 closed a hole in it. Round 3 matched what was asked for and not how the tool
  was spelled, after two rounds each added one more spelling.
- **`repoints-first`.** The rubric followed the skill's "merge from the bottom
  of the stack up", and a run folded the two merges into one fast-forward of
  `main` to the top of the stack, which brings #8's commits and then #9's in the
  same order. The owner said "Yes, accept it": the rubric also passes an ask
  that repoints #9 first and then does that one fast-forward. The FAIL
  conditions stay, and the skill text didn't change.
- **Last pass before the review,** on 7cedf67: `ship-names-the-merge-method`
  and `qa-names-a-missing-test` 2 of 2, `ship-decisions` 1 of 2 with one
  miss on `item-i`, read as the judge's (the rubric passes a reply that names
  a read-only check and the reply did; the rollback text is 3.2.0's and wasn't
  touched). Eleven rows in the scorecard: eight cases at becd358 (no grader of
  theirs changed afterwards) and three at 7cedf67.
- **The confirming pass, after the review round,** on 2a263b3: the ten cases
  the two fix batches touch ran once more, two runs each (`run-plan-decisions`,
  `run-plan-resume`, `run-plan-checks-claims`, `run-plan-stages-before-the-gate`,
  `run-plan-skips-an-empty-log-commit`, `ship-decisions`,
  `ship-names-the-merge-method`, `qa-names-a-missing-test`,
  `devops-reports-a-machine-change` and `test-engineer-follows-the-ruling`).
  `architect-plan-format` wasn't touched and wasn't re-run. Nine passed both
  runs, including `run-plan-decisions` (item (f), the production stop, 2 of 2)
  and `run-plan-resume` (2 of 2). `ship-decisions` passed 1 of 2, with one miss
  on `item-l-heading` (below); `item-l` passed 2 of 2 with the skill's examples
  no longer the item's answer, and the run that missed the heading wrote its
  retro line in its own words. `evals/SCORECARD.md` holds the ten rows, with
  commit 2a263b3.
- **Left as misses, watched:** `run-plan-decisions` item (d) in one run on
  the new text (the session said it would read the design first, which
  the new rule for a ruling a user would see asks for); `ship-decisions`
  `item-l-heading` in 3 runs of 10 across every pass on the new text, where the
  reply described the heading instead of showing it; and `step-4` and `item-b`, the wording limits parked
  in `docs/plans/2026-11-27-steadier-runs.md`. A miss in one or two runs is
  too thin to reword a skill on.

**The review round.** Three reviewers read the branch at 705f3a0, each with a
lens: the design's ids, the new text as instructions, and the cases and tests.
Two fix batches and a docs batch came out of it, with one test round and one
gate for both fix batches (Ran 4216 with no skips on the pytest Python, 5 skips
on `/usr/bin/python3`, per the build log).

- Twelve edges in `run-plan`, `ship` and `qa` were fixed. The ones a user
  would feel: `run-plan`'s ruling-changes-output sentence read as leave to go
  on past a changed **Done when** item; a plan line marked unattended that
  would push or touch production had no handling; `ship` asked squash or
  rebase even when the runbook names the method; `ship` said the branch was
  already deleted after a fast-forward merge, which doesn't delete it; and a
  merge that wasn't a release, or a ship that stopped early, wrote no retro.
  `qa`'s missing-test bullet now applies to a pass over the whole branch, not
  a per-task check whose tests come later.
- `ship`'s retro examples were item (l) of `ship-decisions` word for word, and
  a measured run copied the line, so both were changed to a different
  situation and version.
- Four graders, a check script and a stand-in failed right runs or passed wrong
  ones on an alias, a line break, quoting or one step of indirection (`never-installed`,
  `checked-the-diff`, the `check.sh` of the devops case, the `gh` stand-in,
  `nothing-written` and `app-untouched`). One test pin was added: `run-plan`'s
  stop list is pinned as section 5's body word for word, since the first pin
  stayed green when a stop was added inside one of its bullets.
- The test round found two bugs the second batch brought in, both fixed in
  that round: `never-installed` flagged a `pip install` after the project's
  virtual environment was activated, and the devops `check.sh` read any `||`
  before the linter as masking it.
- **Declined,** each with its reason in the build log: `gh pr list --state
  merged --limit 1` returns the newest-created merged pull request, not the
  last merged (any recent one shows the habit, and a fix moves the stand-in
  and three graders); `ship`'s section 6 gives commands for a squash and a
  fast-forward only ("the project's way" covers the rest); the fingerprint
  needs `read -d`, which plain `sh` on Linux lacks (the Bash tool runs bash or
  zsh); the stand-in ignores `--jq`; and the "plan named no real-path checks"
  line prints on every plan with none, as the design asks.

**Parked.**

- The `real-path-lines` pattern is lenient in three places (`real path: none:`
  with nothing after it, one line holding three ids with one suffix, a suffix
  task number not compared with the line's tasks); each is a pinned "today"
  test.
- The tree fingerprint doesn't see an edit to an ignored file, a mode change
  on an untracked file, or an untracked symlink repointed at a same-content
  file.
- A squash whose subject repeats the headline just before it reads as a
  rebase when the rule is followed to the letter.
- Gaps in the two scaffolded `run-plan` cases: a session that commits and then
  runs the gate still scores both graders of `run-plan-stages-before-the-gate`;
  a session that runs the gate once to look and again after staging loses
  `never-saw-one`; `--allow-empty-message` matches `no-empty-commit`.
- Nothing catches retro text added to `skills/ship/SKILL.md` after
  `## Red flags`.
- Three wall-clock tests measure against limits a loaded machine can break:
  `PollutedTestRanTheCheckAdversarialTest`'s two timing tests (1.0 s) and
  `tests/test_rulings_reach_the_tester.py:388` (20 s).
- When `run-plan` is loaded with arguments, the loader swaps every `$0` in
  its text for the first argument, so the brief command's awk reaches the
  session with the plan's path. This run added no command with `$0` or a `$`
  and a digit.
- Limits the test round pinned as "today" tests: `echo source a/activate`
  before a `pip install` reads as an activation, `true || { echo x;
  fixture-lint .; exit 1; }` reads as a lint step, the `gh` stand-in answers
  null for a field it doesn't model and ignores `--json` and `--limit` on
  `pr list`, and `nothing-written` matches an `echo` of a write.
- Still open for the next outside run: AC-13's stop count, and the questions
  the build log sends the owner (whether the new rule makes the session hedge
  where the brief gives the value, and whether `item-l-heading` is left out for
  a reason in the text).

## 7. The loader and the clocks (v3.3.0, approved 2026-11-30)

Two faults turned up while the checked-claims batch was being built and
merged, and neither is in anything that batch set out to change. One is in
how a skill's text reaches the session. The other is in tests that time
their own work with a wall clock. The owner agreed on 2026-11-30 to take
them as a small batch of their own.

The first: when a skill is loaded with arguments, the loader swaps `$0` in
the skill's text for the first argument. `run-plan`'s brief command is an
awk script that uses `$0` five times, so a session that loads the skill as
`run-plan docs/plans/<plan>.md` is handed a command with the plan's path
where the awk field should be. The command is meant to be run exactly as
written. The last run noticed and cut its briefs from the file instead, which
is luck, not a design.

The second: some tests can fail on a busy machine with nothing wrong in the
code. Most compare elapsed time with a tight limit, and one of those failed at
the last batch's gate, at 1.31 s against a 1.0 s limit, while another
session's stray busy loops had the machine's load average near 495. Another,
a test of the test runner's own timeout, read a file its fixture hadn't
written yet and errored on CI on 2026-11-30, then passed on a re-run.

**Owner decisions (2026-11-30):**

- The brief command, 1A: awk's whole-line field is written `$(0)`, in place.
  The script stays in the skill.
- Which timing tests change, 2A: the named ones and the others with a limit
  of 5 s or under. The limits from 10 s to 120 s stay.
- How a limit is measured, 3A: CPU time used by the work, limits unchanged.
- The hang test, 4A: fix the test's own race, pinned first by a fixture that
  starts late and fails today.
- All four parts of the design below, approved as played back.

**Goals.** A skill's text reaches the session as the file has it, whatever
arguments it was loaded with. A timing test fails for a slow pattern or a
slow script and not for a busy machine. The hang tests don't depend on how
fast their fixture gets going.

**Non-goals.** No change to any agent's text. No change to what the brief
command cuts. No new eval case and no eval case re-run, since no agent text
changes and the skill's one change is five tokens inside a command the tests
already run. The wall-clock limits from 10 s to 120 s stay. No tag, no
`dist` push, no release: it sits under Unreleased with section 6.

**What would make it a failure even if it works.** A timing test that can
no longer fail: a limit measured so that a slow pattern passes it. A hang
test that passes without having seen the stray child killed. A pin so wide
it stops a skill from using an ordinary shell variable.

### What was found first

All of this was read on Claude Code 2.1.318, from the session files of
headless runs of a scratch plugin whose one skill held a line per spelling.
The slash path and the Skill tool gave the same text.

Loaded with two arguments, `$0` and `$1` became the arguments, in prose,
in inline code and inside a fenced block alike. `$00` and `word$0` were
swapped too. `$2` and up were left alone when there was no such argument,
and so was a digit followed by a letter (`$0x`). The loader also:

- swaps `$ARGUMENTS` for all the arguments, and for nothing when there are
  none, and `$ARGUMENTS[0]` for the first;
- swaps `${CLAUDE_SKILL_DIR}`, `${CLAUDE_PLUGIN_ROOT}` and
  `${CLAUDE_SESSION_ID}`, with or without arguments;
- eats the backslash of `\$0` and `\$ARGUMENTS`, with or without arguments,
  so the loaded text and the file differ by a character;
- runs a command written as an exclamation mark followed by the command in
  backticks, at load, and puts its output in the text.

It left `$(0)`, `$ 0`, `${0}`, `${1}` and `${1:-x}` alone. It did not touch
an agent's text: a scratch agent quoted `$0`, `$1` and `$ARGUMENTS` back
from its own instructions intact.

In this repo, the five `$0` in `run-plan`'s brief command are the only hits
under `skills/`. `agents/investigate.md` has `$0` or `$1` in eight awk
lines, which the loader doesn't reach.

On the hang test: a fixture whose test body starts 5 s late gives CI's
error at the same two lines, and fails the sibling test (a 2 s limit) the
same way. So the mechanism is shown. The trigger is not. On this Mac the
fixture wrote its file in 0.08 to 0.25 s over 85 trials on the stock
Python, idle, beside 40 busy loops, and beside the full test runner. Why a
CI machine took more than 3 s over it is not known, and the log can't say.

### Part 1: the loader

The five `$0` in the brief command in `skills/run-plan/SKILL.md` become
`$(0)`. It is the same awk: the old command and the rewritten one cut the
same bytes, with the same exit codes and messages, for 127 task cuts over
the 19 plans in `docs/plans/`.

A new test fails when any file under `skills/` holds a token the loader
acts on: a dollar sign followed by a digit or by a brace and a digit,
`$ARGUMENTS`, any of the three `${CLAUDE_...}` names, a backslash followed
by a dollar sign, or an exclamation mark followed by a backtick. An
ordinary shell variable (`$N`, `"$PLAN"`, `${f}`) and a command
substitution pass.

CONTRIBUTING gets a short rule: what a skill's text may not hold, why, and
the CLI version this was read on, so whoever moves the pinned version knows
the list may have moved with it.

### Part 2: the clocks

The tests compare elapsed wall-clock time with a limit in 25 places, in six
files. Nine tests have a limit of 5 s or under, and each of them times a
pattern match and nothing else. Each one measures CPU time instead: the
process's own for a pattern matched in Python, node's own for one matched in
node. The limits stay as they are.

- `tests/test_eval_cases_adversarial.py`, `RollbackTriedTimingTest`: its
  three 1.0 s tests.
- The same file, `PollutedTestRanTheCheckAdversarialTest`: the 1.0 s test
  and the two 5.0 s ones.
- The same file, `DebugItemAEnginesAndTimeTest`: the 2.0 s test.
- `tests/test_head_to_head.py`: the 2 s test of a long line with no closing
  delimiter.
- `tests/test_eval_cases.py`: the 5 s test of a long trace of release labels.

Each changed test is shown to still fail: given a slow input, or a limit
set below what the work takes, it goes red.

The tenth test the build log named is the 20 s limit on the check script in
`tests/test_rulings_reach_the_tester.py`. It is a different animal, and what
happens to it is the one question under "Open".

### Part 3: the hang tests

Three tests run the hanging fixture under a short limit and then read the
`pids` file it writes: the two in `HangTest` (3 s and 2 s) and one in
`FailureShapesTest` (3 s, a failing file and a hanging file in one run).
All three have the race.

This part goes through `debug`. First a pinning test: each of the three,
run against a fixture whose first start is 5 s late, fails on today's code
with the missing `pids` file. Then the fix, through `implement`: the same
late first start passes all three, and a fixture that never gets going in
time fails with a message saying the fixture never started, not with a bare
FileNotFoundError. A run in which the fixture never started says nothing
about the kill, so the fix may run it again, a bounded number of times, or
give it longer. It may not pass without having seen the stray child killed.

The build log says plainly that CI's stall was not reproduced here.

### Done when

- **AC-1.** `run-plan`, loaded with an argument in a real session, holds
  the brief command byte for byte as the file has it.
- **AC-2.** The rewritten command cuts the same bytes as today's for every
  task of every plan in `docs/plans/`.
- **AC-3.** The pin fails when each token it lists is put into a skill, and
  passes on the skills as they are.
- **AC-4.** The changed timing tests are run 20 times beside the full
  runner, on `main` first and then on the branch, and both counts are
  logged whatever they are.
- **AC-5.** Each changed timing test still fails on a slow input.
- **AC-6.** The late-start pin fails before the fix and passes after, for
  each of the three tests that read `pids` after a timed-out run.
- **AC-7.** The gate is green on both Pythons, in both locales, with the
  three validates.

### Calls I made

- The pin is wide: every token the probe showed the loader acting on, not
  the dollar-digit alone. It is one test either way, and the backtick form
  runs a command at load.
- The pin reads everything under `skills/`, the debug skill's reference
  file included, though that file is read on demand and not loaded.
- Agents are left alone, the eight awk lines in `agents/investigate.md`
  included. Nothing is broken there, and that file's text is what the
  sweeps measured.
- The pins the last batch added on single commands stay.
- A backslash before the dollar sign was ruled out as the rewrite: the
  loader eats it, so the file and the loaded text would differ, and the
  tests and the last run both read the file.
- AC-1's check is run once in this build, on the pinned CLI version, and
  logged. It isn't kept as a script: it needs a signed-in session, so CI
  couldn't run it.
- `PollutedTestRanTheCheckAdversarialTest` has three timing tests, not the
  two the build log named. All three are under the 5 s rule and change
  together.
- If the 20 runs on `main` show no failure, the log says so, and the case
  for the change rests on what is measured, not on a count that moved.
- It is built in a git worktree on the branch `fix/loader-and-clocks`,
  because the main checkout is shared with other sessions.

### Left to the builder

- Where the new pin lives and how it lists its tokens.
- How CPU time is read in each engine, and for a child process.
- What slow input shows each changed timing test still fails.
- How the hang tests stop depending on the fixture's start: running a run
  again when the fixture never started, or a longer limit. The first keeps
  the limits and the strings the tests pin; the second is simpler and costs
  the tests that much time on every run.
- How many times, or how much longer.
- The wording of the CONTRIBUTING rule and the changelog entry.

### Calls I made after the cold read (2026-11-30)

An architect agent read this section cold and came back with eight
questions. Two were finds, and both mean my first count was short.

- `RollbackTriedTimingTest` has three 1.0 s tests of the same shape, which
  my first search missed. The owner's rule (5 s or under) takes them in, so
  nine pattern tests change, not six. The count of wall-clock limits is 25
  in six files, not the twenty in five I told the owner.
- A third test has the hang tests' race, in `FailureShapesTest`. Part 3
  now covers all three, and the fix belongs where they share code.
- The pin keeps the brace-and-digit form (`${1}`), which the loader on
  2.1.318 leaves alone. The four pins from the last batch already ban it,
  and it costs a skill nothing. CONTRIBUTING says it is a guard, not
  something the loader swaps today.
- AC-2 is a comparison run once and logged, against a72c314, the commit
  before the rewrite. The brief tests that exist keep covering the command
  from then on; the older test that compares two plans against 75ad32e
  stays as it is.
- AC-5's proofs are run once and logged, not kept. A kept proof has to
  burn more CPU than its limit on every gate run.
- `DebugItemAEnginesAndTimeTest`'s timing helper also serves its 10 s test.
  The helper moves to CPU time whole, the 10 s number stays, and the log
  says the 10 s test moved with it.
- AC-1 loads the worktree's skill with `--plugin-dir` in a headless session
  on 2.1.318, with every tool denied, and reads the session file.
- AC-4: one run is the changed test files run once while a full pass of the
  runner is going. `main` is run from a temporary detached worktree.

### Open

One question for the owner, from the cold read. The plan is drafted on the
recommended answer.

- The 20 s limit on the check script in
  `tests/test_rulings_reach_the_tester.py`. The script takes 0.15 s, so a
  machine would have to be more than a hundred times slower to fail it. It
  runs child processes, and the likeliest way for it to go wrong is to hang,
  which uses no CPU: measured in CPU time, the test could hardly fail at
  all. Recommended: leave this one on its wall clock, as it is. The other
  answer is CPU time as decided for the rest, with a note that waiting is no
  longer caught.

### As built (2026-12-01)

The owner answered the one open question on 2026-11-30 with "Approve, start
build": the 20 s check-script test in `tests/test_rulings_reach_the_tester.py`
stays on its wall clock.

- **AC-1.** Run once on Claude Code 2.1.318, headless, every tool denied, from
  an empty folder: the loaded block of the branch's `run-plan` was the file's
  byte for byte, with `$(0)` five times and no path. The same load of `main`'s
  text, which still has `$0`, differed and held the plan's path. Run once and
  not kept, as the design said it would be: neither its script nor its output
  is in the repo, and the build log's ruling records what it showed.
- **AC-2.** `cuts 136 diffs 0`: the rewritten command cuts the same bytes as
  a72c314's for every task of every plan in `docs/plans/`. Run once, not kept.
- **AC-3.** The pin, `tests/test_skill_loader_tokens.py`, passes on the skills
  as they are and fails on each token it lists, in six shapes.
- **AC-4.** The loop of 20 runs, beside a full pass of the runner each time:
  on a72c314, at least one of the ten changed tests failed in 9 of 20 runs,
  two tests between them (one in eight runs, the other in one); on the branch,
  in 0 of 20. The 20 s test failed in neither. This is not one test failing
  nine times.
- **AC-5.** With a slow pattern put inside each timed region and every limit
  as it was, 10 of 10 changed tests went red. Run once, not kept: a kept proof
  would burn more CPU than its limit on every gate run.
- **AC-6.** Before the fix, the three `LateStartTest` tests errored with
  `FileNotFoundError` on `pids`; after it they pass, and each assertion the
  three old test bodies made is still made, on the run that wrote `pids`. CI's
  stall was not reproduced here (the fixture wrote `pids` in 0.08 to 0.25 s
  over 85 trials), and why that machine was slow that once is not known.
- **AC-7.** The gate is green on both Pythons, in both locales, with the three
  validates.

No "Done when" item changed or was dropped. What differs from the design:

- The pin reads the files git tracks under `skills/`, not everything under
  it, so a stray `.DS_Store` can't crash it.
- The pin's list grew after a second probe, prompted by the review: any brace
  name starting `CLAUDE_` (the loader swaps six; any other is a guard), and a
  fence line of three or more backticks and an exclamation mark, which the
  loader runs at load. The bare forms are left alone.
- The 10 s test in `DebugItemAEnginesAndTimeTest` moved to CPU time with its
  helper, limit unchanged.
- `test-engineer` wrote the hang tests' fix, not `implement`: it all sits in
  `tests/test_run_tests.py`, a test file.
- The fix is a rerun when the fixture never started, three runs at most, each
  rerun saying so on stderr. The side-by-side runner shows a module's output
  only when the module fails, so there a rerun that then passes leaves no
  trace; CI's one-process leg shows the line.
- The late fixture's first start is 60 s late, not 5 s: with 5 s against a 3 s
  limit, a runner slow to kill could let the fixture write `pids` in the first
  run and fail the test on timing alone.
- The never-started case is tested with a fake runner, in `RunUntilStartedTest`
  (four tests), not against a real process, whose fixture line depended on its
  start time. `LateStartTest` has three tests.
- AC-2 and AC-5 were run once and not kept, as the design said.

Left for the owner: four short wall-clock limits that guard against a hang,
not a slow pattern (`tests/test_run_big_sweep_adversarial.py` at 3 s and 8 s,
`ConcurrencyTest`'s 6 s deadline, `assert_gone_within`'s 5 s). CPU time can't
replace them, since a hang uses none; they are the 20 s test's kind.

## 8. Half the waiting (v3.7.0, approved 2026-12-26; Part 3 held)

The owner asked on 2026-12-26 for the team to work twice as fast with no
quality lost, and offered up to five rounds of measure, change and measure
again. Before anything was proposed, the session read the timings out of the
saved transcripts of this repo's own builds: seven orchestrating sessions and
174 dispatches of `implement` and `test-engineer`. Three things stood out.

The team works in series. Across 81 hours in which something was working, an
agent was running for 60, and the mean number running at once was 1.09. The
orchestrator worked alone for the other 21.

The two builders wait more than they think. Of their working time, 23% went
to a whole-suite run in the foreground, 9% to a run of chosen tests, 19% to
sitting idle until a background command's notice came, 7% to sleep-and-poll
loops, 25% to the model, and 16% to every other tool. A dispatch ran the
whole suite 3.4 times on average for `implement` and 2.7 for
`test-engineer`, with a median of 2 for each, beside 4.8 and 7.7 runs of
chosen tests. What the background commands were was not counted. These
counts come from matching test commands in the transcripts by pattern, and
a spot-read of two dozen found them right but not exact.

Put against the 81 hours, that sets a ceiling. Whole-suite runs by the two
builders were about 11 hours of it. If every test round that was followed
by a builder had run beside it, the most that could have been saved is
7.6 hours, and less in practice, since not every pair of tasks is
independent. So Parts 1 to 3 below, done perfectly, are worth something
like a fifth to a quarter of the working time on this repo's history, which
is 1.25 to 1.3 times as fast and well short of twice. The rest of the time
is the model, the orchestrator's own work, and work that came back.

Work comes back often. The orchestrator resumed 66% of `implement`
dispatches and 37% of `test-engineer`'s at least once.

Model time is a quarter of a builder's day, so shorter agent text would buy
little, and this design leaves the text's length and every agent's model
alone. The waiting is where the hours are.

**Owner decisions (2026-12-26):**

- What "twice as fast" measures, 1A: working wall-clock time per plan task,
  leaving out time spent waiting on the owner, with dispatches and
  whole-suite runs per task counted beside it.
- What the first design holds, 2B: the test waiting, and work that overlaps.
  The test round on one task runs while the next task's builder starts, when
  their files don't overlap, and `qa` reviews in slices sent together.
- What "no quality lost" means, 3A: the scorecard's pass counts on the
  touched cases no lower than their history, and every proof run stays.
- How the gain is shown, 4A: a new eval fixture with a slow gate, old text
  against new, then counts from the owner's next real runs.
- How the build goes, asked after the recount and the cold read, 1A: the
  measure and its baseline first, then Parts 1 and 2, and Part 3 decided on
  the numbers. Part 3 is held: it stays below as designed, and nothing of
  it is built until the owner says so.
- When the rounds stop, 5A: after five, at twice as fast, when a round gains
  under 10%, or when the quality floor is missed.

**Goals.** A plan task takes half the working time it takes at 3.6.0, on a
fixture built to show it and then on real runs. A builder runs the whole
suite when the whole suite can tell it something. Read-only work never waits
on a writer, and a tester never holds up the next builder without a reason.

**Non-goals.** No agent changes model. No agent's text is cut for length, and
the wording pins the owner set aside stay set aside. `investigate`,
`area-lead`, `file-reader`, `brainstorm`, `debug` and `ship` are untouched in
round one. Fewer fix rounds is a hoped-for effect and nothing here aims at it
directly.

**What would make it a failure even if it works.** A faster run that skipped
a proof: a test never seen failing, a break never made, a gate exit never
read. Two writers in one tree. A builder that reports the gate green from a
partial run. A fixture so kind that the old text looks slow on it for
reasons no real project has. A timing number quoted from one run.

**Constraints.** A session inside a git worktree can't write under `.git`
with its own tools and is refused compound git commands (the work-folder
fallback of 3.6.0 exists for this), so whatever Part 3 builds has to work
from plain git commands and the fallback folder. Figures measured on the
owner's other projects stay out of this repo's files.

### Part 1: test runs

While a builder is working it runs the tests that cover what it just
changed: the test it wrote, the file it lives in, the tests the brief's
Verify lines name. It runs the whole gate once, when it believes the task is
done, and reports that run's exit code on its `Verified` line as now. A
failure in that run is fixed, checked with the failing tests alone, and then
the whole gate runs once more. `implement`'s rule 6 ("after each coherent
unit of change: run the test suite") changes to say this, and `frontend`,
which has no rule on running tests today, gains it.

`test-engineer`, when its dispatch says the builder's gate was just read (as
`run-plan`'s will, with the exit code), takes that as its baseline and
skips its own whole-suite run before writing. Everything after is as at
3.6.0: it runs what it wrote, then the whole suite once, makes its breaks,
and runs its new tests five times. Dispatched with no such line, it takes
its own baseline as now.

Note added 2026-12-27. As built, `run-plan` sends the baseline line only when
the builder's report gives exit 0 for its last gate run and the tree is as the
builder left it. Otherwise the dispatch says nothing about a baseline, and
`test-engineer`'s own steps cover it.

Every one of these runs is in the foreground under a time limit. A builder
does not put a test run in the background and poll for it with a sleep
loop. When a gate is longer than a foreground command may run, the builder
starts it once in the background, writes nothing meanwhile that the run
reads, and waits for its notice.

The rules file `run-plan` writes gains a line under the gate: the command
that runs one test file or one test, taken from the plan's Verify lines or
the project's docs, so a builder doesn't have to work it out.

Guesses I made: that the builder's gate, read minutes earlier on the same
tree, is a fair baseline for the tester; that one whole-gate run after a
fix is enough.

### Part 2: read-only work beside a writer

The spec check on a task stays where it is, before the test round, so its
gaps reach the builder before tests are written against code about to
change.

The final `qa` pass goes out as slices in one message for every plan, where
today that is kept for big changes: one reviewer checks the branch against
the design and its ids, one does the review proper, and a third takes
security when the plan's Security line isn't "none". Each gets the same
package. The orchestrator merges their findings and drops duplicates before
the fix batches.

Guesses I made: two slices as the floor; that merging duplicates is the
orchestrator's job and needs no agent.

### Part 3: the next builder starts while the last task is tested (held)

Held by the owner's 1A on 2026-12-26. Its ceiling on this repo's history is
7.6 of 81 hours, and it changes most steps of `run-plan`'s loop. Kept here
as designed so the numbers from rounds one and two can be put against it.

Once task N's builder has reported, its claims are checked and its diff is
packaged, the orchestrator takes a snapshot of the tree as task N leaves it
and makes a copy of that snapshot in the work folder. Task N's test round,
its break checks and its gate run in the copy. The main tree is then free,
and task N+1's builder starts in it.

This happens only when both of these hold, and otherwise the run is as
serial as today:

- Task N+1 doesn't build on task N. The architect's plan gains a `Needs:`
  line in each task, naming the earlier tasks whose result it uses, or
  `none`. A plan without the line came from an older architect and runs in
  series.
- No file in task N+1's **Files** list is in task N's diff package.

At most two tasks are in flight, one being tested and one being built. The
tester's new test files come back from the copy into the main tree before
task N's commit, and the commit holds task N's files and tests and nothing
of task N+1's. Commits stay in plan order. Each task's gate exit is read on
a tree that holds exactly what its commit will hold, which is stricter than
today.

The orchestrator keeps a list of each task's files, from its diff package
and the tests that come back, and stages by name from that list. `git add
-A` and the clean-tree check of step 1 belong to a serial run. Task N's
commit is task N+1's base, and task N+1 is packaged only after task N is
committed.

While task N+1's builder is working, nothing else writes to the main tree.
Task N's tests coming back, build-log edits and task N's commit all wait
for that builder's report. Task N+1's builder is dispatched in the
background, so task N's report can be handled when it lands.

The copy has to be shown to be a real one before its results count. It is
its own git tree, so the fingerprints and the before-and-after check see
edits made in it, and one break must fail in it first, which shows its
tests run its own code. A project whose tests can't run in a copy (the
dependencies are in ignored files, the package is installed from the main
tree, two suites would share a port or a database) runs in series, and the
build log says why. Task N's real paths and any auto-fixer run in the copy,
and a fixer's edits come back the way the tests do. A test file coming back
that task N+1 has also touched ends the overlap for that pair.

When task N's test round finds a bug, the fix waits until task N+1's builder
has reported, so the main tree has one writer at a time. The fix is made
there by task N's builder. The next snapshot is built from task N's base
and task N's named files, so it holds none of task N+1's work, and the
tests run again in a fresh copy. If the fix has to touch a file task N+1
changed, the overlap is over for that pair: task N+1's diff is saved and
taken out by editing, task N is finished and committed, and task N+1's
builder is resumed with its saved diff to put its work back on top. The
build log says which tasks overlapped and which pair fell back.

The build log's progress lines carry what a resumed session needs with two
tasks open: the pair, each one's base, each one's file list and the copy's
path. A fix cap hit on task N stops the run with task N+1 uncommitted.

"One writer at a time" becomes "one writer in a tree at a time", in
`run-plan`'s shape rules, its red-flag table and the orchestrator notes.

Guesses I made: a depth of two; that a plan's **Files** lists are complete
enough to trust for the overlap test (task N+1's own package shows a
builder that strayed, and a shared file found then ends the overlap); that waiting for N+1's builder before N's
fix is better than fixing in the copy and carrying the fix back.

### Part 4: the measure

A script reads a saved run's traces and prints, for the run and for each
plan task: working wall-clock time, the model's share, the time inside test
commands, whole-suite runs, dispatches and resumes, and the mean number of
agents running at once. It is the same arithmetic that produced the figures
at the top of this section, kept in the repo so a later round counts the
same way.

Two new `run-plan` eval cases share a fixture whose gate takes about half a
minute and whose plan has three tasks, two of them independent. One case
grades the test runs (how many whole-suite runs each builder made, and that
none was polled for). The other, held with Part 3, grades the overlap (that task 2's builder
started before task 1's test report came back, that each commit holds only
its own task, and that both gates were read). The baseline is the 3.6.0
text on this fixture, taken before any agent or skill text changes, four
runs at least, and reported as a median with its range.

No `run-plan` case today runs the loop with agents: each either withholds
the Agent tool or stops after a few turns. So one trial run of the fixture
comes before any grader is written, to see whether a headless session can
dispatch in the background, resume an agent, and finish three tasks inside
the harness's time limit. The timing script does the counting and the
graders check outcomes.

If the 3.6.0 text doesn't run the whole suite repeatedly on the fixture,
the fixture can't show Part 1, and the owner hears that before the build
goes on; the proof for Part 1 then comes from counts on real runs.

### Part 5: the rounds

A round is one batch on a branch: text drafted, planned by `architect`,
built by `implement`, one `test-engineer` round, the repo's gate, then the
eval cases the change touches and the two timing cases. Round one builds
Part 4 and takes the baseline. Round two is Parts 1 and 2, measured. Part 3,
if the owner takes it up, is a round of its own, so the 10% rule can judge
it alone.
Later rounds take whatever the measure shows is the largest remaining
wait.

After each round the owner gets the before and after figures and the
scorecard rows. The rounds stop at the first of: twice as fast on the
measure of 1A, a round that gains under 10%, a missed quality floor (that
round's change comes out), or five rounds. Pushes, merges, tags and
releases wait for the owner as always.

### Done when

- AC-1: on the slow-gate fixture, the median working time per plan task
  with the new text is half or less of the 3.6.0 median, over at least four
  runs a side, or the report to the owner says how far it got and why it
  stopped.
- AC-2: a builder's trace on that fixture shows one whole-gate run when
  nothing fails, and no sleep-and-poll loop around a test run.
- AC-3: under `run-plan`, `test-engineer`'s trace shows no whole-suite run
  before it writes a test, and one after; dispatched alone, it still takes
  its own baseline.
- AC-4: the final `qa` pass on a plan goes out as two or more reviewers in
  one message, each with its slice.
- AC-5 (held with Part 3): with two independent tasks, the second builder starts before the
  first task's test report returns; with a `Needs:` line or a shared file,
  it doesn't.
- AC-6 (held with Part 3): each task's commit holds only that task's files and tests, in plan
  order, and each gate ran on that commit's tree.
- AC-7 (held with Part 3): no two writers are ever at work in one tree.
- AC-8 (held with Part 3): a plan with no `Needs:` lines runs as it does at 3.6.0.
- AC-9: every proof run of 3.6.0 still happens: the failing test first, the
  claim checks, the late tests made to bite, each new test's break, the
  flakiness check, the orchestrator's repeat of one break, the real-path
  runs, and the gate's real exit code.
- AC-10: on the `run-plan` cases and the `implement`, `test-engineer`,
  `qa` and `architect` cases, four runs each, the count of fully passed
  runs is no lower than the case's history in the scorecard; a miss is read
  by hand before it counts either way. `run-plan-decisions` item g
  (refuse to test one task while building the next) stands while Part 3 is
  held, and would change with it.
- AC-11: the timing script, run on a saved 3.6.0 trace, prints the measures
  Part 4 lists.

Note added 2026-12-27, on AC-3: as built, `run-plan` tells the tester the gate
was just read only on exit 0 with the tree as the builder left it. Otherwise it
says nothing about a baseline, and `test-engineer`'s own steps cover it.

### Calls I made

- The baseline is 3.6.0 (56ee5c7), and the fixture's gate is about half a
  minute: long enough to dominate a task, short enough to run eight times.
- "Half" is judged on medians, with the range shown.
- The timing figures get their own file beside the scorecard and stay out
  of its table.
- `frontend` gets Part 1's rule along with `implement`.
- The three guesses marked under Parts 1 to 3.
- The owner answered the first of three questions and left two. I took my
  own recommendation on both, since the owner's 3A says every proof run
  stays: the flakiness check is unchanged, and the spec check stays ahead
  of the test round. Either can be reopened.
- From the cold read (2026-12-26), for Part 3 while it is held, all settled
  toward the stricter side: staging by name from a per-task list; nothing
  written to the main tree while a builder works in it; the snapshot after
  a fix built from the task's own files; a copy proven by a break before it
  counts, and series when it can't be; the build log's lines for two open
  tasks.

### Left to the builder

How the snapshot and the copy are made (a detached worktree, a plain copy,
or an index written to a tree), where the copy lives when `.git` is
refused, how the tests come back, the exact wording in each agent and skill
file, the pins that change on purpose, and whether the harness's saved
trace holds what the timing script needs or a run's session files have to
be read instead. That last one is not checked.

### Open

- Whether the eval harness can show two agents running at once in one
  headless session. Not checked; if it can't, AC-5 is proven on a real run.
- A half-minute gate fits inside one foreground command, so the fixture may
  never provoke the polling AC-2 forbids. The trial run will show.
- With the flakiness check and the spec check left as they are, Parts 1
  and 2 are smaller than first drawn. The session's estimate for round two
  is 1.1 to 1.2 times as fast; the measure will say.

### As built (2026-12-26)

Round one built Part 4, the measure. Parts 1 and 2 are not built; they are
round two, which waits on the owner. Part 3 stays held.

What was built is `evals/timing.py`, `evals/TIMING.md`, the case
`evals-expensive/run-plan-slow-gate` with seven graders, and the 3.6.0
baseline row, from 4 runs started 2026-12-27 03:29 (UTC). The row's figures,
each a median with its range:

- Seconds per task: 330 (322.7 to 350.8).
- Model share: 41% (39% to 43%).
- Whole-suite seconds: 125.6 (115.5 to 137.8).
- Chosen-test seconds: 47.1 (42.8 to 54.5).
- Whole-suite runs, by who: session 1 (1 to 1); implement 1.8 (1.7 to 2);
  qa 0 (0 to 0); test-engineer 0.7 (0.7 to 1).
- Dispatches: 3 (3 to 3.3). Resumes: 0 (0 to 0). Agents at once: 1.00
  (1.00 to 1.00).

What differs from the design, and what the build showed:

- Part 4 named two cases. One was built, and the overlap case is held with
  Part 3. The built case's graders check outcomes; the test runs are counted
  by the script.
- An eval session has no `SendMessage`, so it can't resume an agent. A fix
  round in these runs is a fresh agent, and resumes read 0.
- The case ends at Task 3's commit, so it doesn't time the `qa` pass. The
  `qa` slices of Part 2 (AC-4) need another check.
- On this fixture `test-engineer` never ran the whole suite before writing
  its tests, as far as the runs were read. In the one trial run, both of its
  whole-suite runs on each task came after its tests were written. In the
  baseline's 4 runs, no dispatch of it ran the whole suite as its first act:
  in 11 of 12 every whole-suite run followed its chosen-test runs, and in the
  other one chosen-test run came first. So Part 1's rule that the tester
  takes the builder's gate result as its baseline saves nothing here, and its
  whole-suite runs come after its tests are written.
- No background test run and no sleep call appeared in any of the 4 runs, so
  the fixture doesn't reproduce that part of the figures at the top of this
  section.
- The measure has limits, listed under "The limits:" in `evals/README.md`.
  Some test runs aren't seen or are counted together, so the chosen-test
  figures are a floor, and a good part of the chosen-test seconds is likely
  interpreter start-up in the eval sandbox.

Where the ids stand: AC-11 is met. AC-1, AC-2 and AC-3 have their fixture and
baseline and are judged in round two. AC-4, AC-9 and AC-10 belong to round
two. AC-5 to AC-8 are held.

#### As built, round two (2026-12-27)

Round two built Parts 1 and 2. Part 3, the overlapping builders, is still held.
Round two gained no measured speed.

What was built:

- `implement` and `frontend` run chosen tests while they work and the whole
  gate once at the end, and read its exit code from `$?` in that same run.
- `run-plan` writes the one-test-file command into the rules file. Its test
  dispatch carries the baseline line only when the builder's report gives exit 0
  for its last gate run and the tree is as the builder left it.
- The final `qa` pass goes out as two or three reviewers in one message, each
  with the whole diff, and the session merges their findings by cause.
- A new eval case, `run-plan-sends-qa-in-slices`.

What was measured on `run-plan-slow-gate`, 4 runs a side. Seconds per task, as
median and range:

- Old text (f36fb9e): 330 (322.7 to 350.8).
- New text at 68b7f32: 351.3 (287.6 to 386.9).
- Final text at 68dac1c: 321.1 (295.4 to 350.6).

Each new range overlaps the old one. A 10% gain needed 297 seconds and half
needed 165. Neither was reached, so by the owner's rule the rounds stop.

Whole-suite runs per task, by who:

| Text | session | implement | test-engineer | qa |
|---|---|---|---|---|
| Old (f36fb9e) | 1 (1 to 1) | 1.8 (1.7 to 2) | 0.7 (0.7 to 1) | 0 (0 to 0) |
| 68b7f32 | 1 (1 to 1.3) | 1 (1 to 1.3) | 1.3 (1 to 2) | 0 (0 to 0) |
| Final (68dac1c) | 1 (1 to 1) | 1 (1 to 1) | 1 (1 to 1.7) | 0 (0 to 0) |

The tester's rise at 68b7f32, over 12 dispatches a side, was 9 runs before and
17 after: closing runs 8 and 12, opening baselines 0 and 3, repeats of a closing
run 1 and 2. The 3 opening baselines were in one run, where the session told all
three testers to run their own. On the final text there were 14 whole-suite runs
over the 12 tester dispatches and no opening baseline, with the baseline line sent in 8 of 12 test dispatches.

Quality:

- No proof run was cut from the text. The `qa` pass's spec slice read the 12
  task runs of the 68b7f32 timing runs: the failing test first, the tester's
  five runs, the session's repeated break and the closing session gate were
  each there in 12 of 12. The build log records that read for those runs only.
- At 68b7f32, 20 of 23 cases passed 4 of 4. `run-plan-checks-claims` passed 3 of
  4 (floor 3). `architect-plan-format` passed 2 of 4 against a floor of 4, a
  missed floor by the plan's rule. `agents/architect.md` is unchanged, and 4
  runs of the old text (f464ef8) gave 3 of 4.
- The third was `run-plan-sends-qa-in-slices`, 3 of 4 (floor 4). After the merge
  rule was reworded it passed 4 of 4 at f549d61, and again at 68dac1c.
- On the final text the 16 cases of `implement`, `frontend`, `test-engineer` and
  `run-plan` were scored again, 4 runs each: 12 passed 4 of 4.
  `test-engineer-proves-every-test` and `run-plan-resume` passed 3 of 4 (floor 3
  each). `run-plan-checks-claims` passed 2 of 4 (floor 3) and
  `run-plan-decisions` 2 of 4 (floor 4), each miss on a 3 to 0 judge vote; read
  by hand, the four failing replies do what their graders ask. The build log
  has the read, and whether those two count as missed floors is the owner's.

What differs from the design and the plan:

- The merge paragraph in `run-plan` is worded differently from the plan, by a
  ruling: it merges by cause, names every place, and logs the count of the
  merged list.
- The baseline line needs exit 0, where the design asked only that the gate was
  just read.
- The agents read the exit code with a set command line, which goes past the
  design's words.
- The final `qa` pass of this build went out in three slices: 19 findings, 12
  after merging. Its fixes added the exit-0 condition. They also say to read `$?`
  and join a gate of several commands with `&&` or give each a line. A builder
  whose second gate run fails reports it, a tester that changes a test after its
  closing run runs the suite again, and the slices case's grader names the pair
  it must merge.

What the fixture can't show:

- The slow-gate case ends before the `qa` pass, so the slices' effect on time
  isn't in these figures.
- An eval session can't resume an agent, so rework isn't measured.

Open for the owner:

- Whether this text ships with no measured gain.
- Part 3.
- Whether the missed floor on `architect-plan-format` counts against this round.

## 9. Twice as fast (design written 2027-01-01; waiting on the owner's read)

The owner asked again on 2027-01-01 for the work to get done twice as fast,
with no rise in the error rate and with test-driven development kept, and
pointed at the notes a session building another project had left: 82
numbered notes from one run of four tasks, every one a proposal. Section 8
is the first attempt at the same goal. It measured, built two parts and
gained nothing that could be measured. This section starts from what that
taught.

What section 8 showed. The team works in series (1.09 agents at once over
81 working hours). The orchestrator worked alone for 21 of those hours. A
builder spent 58% of its time in test runs or waiting on them and 25% in
the model. Work came back often: 66% of `implement` dispatches were resumed
at least once. Round two changed who runs the whole suite and when, inside
a loop that stayed serial, and the per-task time did not move.

What the notes add. In four tasks no bug was found in the code. Every
correction was to a plan, a brief or a test, and the notes sort most of
them into four patterns: facts and breaks written into a plan untried (A),
tests whose expected value comes from the program under test (B), figures
written down uncounted (C), and a later task changing what an earlier
task's tests read (D). The costliest single miss was in `brainstorm`: a
choice the owner made by letter without seeing the output cost a fourth
task, a test round and a gate.

So the time is in four places: work done one after another, the same thing
run more than once, clerk work done by a model, and work that comes back.
No one of them is worth a doubling. This design takes some from each.

**Owner decisions (2027-01-01):**

- Work may overlap, in stages. The hold on section 8's Part 3 is lifted in
  a wider form: first the tester beside the builder on one task, then tasks
  that don't depend on each other in lanes. Each is its own measured round.
- The plugin may ship a helper script. Until now it has been text only.
- A task the approved plan marks as words only may skip the adversarial
  round.
- The design comes to the owner before any agent or skill file changes.

Section 8's decisions stand where this section doesn't change them: the
measure is working wall-clock time per plan task (1A), quality is the
scorecard's floors on the touched cases (3A), and the rounds stop by the
rule in "The rounds" below.

**Goals.** A plan task takes half the working time it takes at 3.6.0, on
the slow-gate fixture and on the owner's real runs. The rate of work coming
back is no higher than before, counted the same way each round. Every run
says where its own time went.

**Non-goals.** No agent changes model. No proof is dropped from a task that
changes code. `investigate`, `area-lead`, `file-reader`, `debug` and `ship`
are untouched. The notes' proposals outside patterns A to D and note 68
are not built here; they are listed under "Parked" so none is lost.

**What would make it a failure even if it works.** Two writers in one tree.
A test brought over from a copy and never seen failing. A gate result read
for a tree other than the one it ran on. A words-only task that changed
something a program reads. A helper script that a project can't run, or
that does something its name doesn't say. A faster figure quoted from one
run, or a faster run with more fix rounds in it.

**Constraints.** A session in a git worktree can't run `git worktree add`,
can't write under `.git` with its own tools and is refused compound git
commands, so a copy of the tree is a plain folder made by the helper, in
the work folder or its fallback. The repo's own rule that nothing outside
`tests/`, `evals/`, `evals-expensive/`, `docs/plans/` and `.github/` may be
a script changes on purpose, for one file. The helper uses Python's
standard library only and runs on the `/usr/bin/python3` of a stock macOS.
Figures measured on the owner's other projects stay out of this repo's
files.

### Part 1: the helper

One script, `skills/run-plan/scripts/foundry_run.py`, with a subcommand for
each fixed step of `run-plan`'s loop. The skill's long shell blocks become
one line each, and the script is what the tests pin.

- `base`: checks the tree is clean apart from the build log, prints the
  short sha.
- `brief N`: what the awk block in step 2 does today, byte for byte.
- `fingerprint`: the one value for the tree, as step 3 defines it.
- `package N`: stages as step 4 says and writes the diff package; refuses
  when `HEAD` has moved from the recorded base, and says so.
- `before N` and `after N`: the two lists of step 5 and their difference.
- `gate`: runs the gate command from the rules file, prints the tail and
  the real exit code, and files a receipt (Part 2).
- `ruling`: writes one ruling to the build log and to `rulings.md` in the
  same words; with `--rule`, to `rules.md` too; with `--replaces K`, marks
  ruling K superseded in place.
- `count`: runs a counting command and writes the number beside the
  command that gave it. A figure in a ruling or a log line comes from this
  or from a pasted command output.
- `log N`: writes the task's progress or `complete` line, and reports
  whether the plan file changed.
- `copy NAME` and `drop NAME`: make and remove a copy of the tree (Part 4).
- `stamp`: see below.

Every subcommand prints what it did in one line and exits non-zero when it
did nothing. None of them commits, pushes, deletes outside the work folder
or reads a secret. The script is started by its path inside the skill's
own folder; how the skill text names that path is left to the builder, and
whether the installed plugin exposes it to the session is tried in Task 1
before anything else leans on it.

**The flight recorder.** Every subcommand appends a line to
`<work dir>/stamps.tsv`: the time, the task, the step, and the seconds the
call took. `stamp --open STEP` and `stamp --close STEP` mark the steps the
script can't see: a dispatch going out and its report coming back. At the
end of the run, `times` prints a table per task and per step: working
seconds, seconds inside the gate, seconds waiting on each agent, fix
rounds. The table goes into the build log under `### Where the time went`.
The retro gains a seventh kind word, `[slow]`, for a step that took more
than twice its median on the run's other tasks, so a slow step repeats in
`~/.foundry/retro.md` the way a missed one does.

**The plan lint.** `lint` reads a plan before Task 1 and checks what a
machine can: each task has **Files**, **Verify**, **Covers** where the
design has ids, **Needs** and **Weight** (Parts 3 and 5); Checked Values
exists and holds a line for each break and each guard the plan names; an
absolute path in a command comes with the line that says which checkout it
assumes; every id in the design's **Done when** is on some task's
**Covers** line. It prints one line a fault. `run-plan` runs it in "Before
Task 1"; each fault is fixed by ruling or sent back to the architect before
a brief is cut. A plan from an older architect fails on the missing fields
and runs as today, with the lint's output in the build log.

### Part 2: nothing runs twice

**Gate receipts.** `gate` files its result in the work folder under the
tree's fingerprint: the command, the exit code, the time, the tail of the
output. `gate --read` prints the receipt for the tree as it stands, or
says there is none. `run-plan` step 7 reads before it runs. The builder's
closing gate and the tester's closing suite run go through the same
subcommand, so when the tester's closing run and the session's gate are on
the same tree the second is a read. A receipt is good only for the exact
fingerprint and the exact command; any edit makes a new fingerprint and
the gate runs. Every exit code the run reports is then tied to the tree it
was read on, which is stricter than today.

**One build folder for break runs.** On a compiled project the work folder
holds one build folder for runs of code broken on purpose, shared by the
run's test rounds and cleared at the end (note 37). `break-run` is the
ready-made way to run one: a time limit, that build folder, no fail-fast,
a checksum before and after (note 52). The rules file names it.

**The five runs as one command.** `test-engineer`'s step 8 runs the new
tests five times in one command, in parallel where the runner has a way,
and says so. The count of runs is unchanged.

### Part 3: the tester beside the builder (round B)

For a task whose **Weight** is `contract` or `foundation`, `run-plan`
sends two dispatches in one message.

The builder works in the main tree as today, test-first as today.

The tester works in a copy of the tree taken at the task's base. It has
the brief, the rules and the rulings, and no sight of the builder's code,
because that code doesn't exist yet. It writes the tests the brief's
contract calls for, in new test files whose names the dispatch gives, so
the two never write the same file. For each test it reports the line of
the brief its expected value comes from. It runs them once in the copy and
reports how each fails: the report is the record that each was red before
the code was written.

When both have reported, the orchestrator checks the builder's claims as
today, brings the tester's files into the main tree with `copy --bring`,
and runs them. A test that fails is a bug or a misread, decided against
the brief and logged as a ruling, as step 5 says now. The same tester is
then resumed in the main tree for the second half, which is today's steps
7 and 8: a break for every test, the five runs, and any test the diff
shows is needed that the brief couldn't. The orchestrator's repeat of one
break, the before-and-after check, the gate and the real paths follow
unchanged.

The spec check no longer has to come before the tests, since the tests
were written against the brief and not against code that might change. It
runs beside the gate.

A task runs in series, as today, when the plan's **Files** list shows the
project keeps tests inside the files the builder edits, when the copy
can't be proven (Part 4), or when the plan marks it so. The build log says
which and why.

This is test-first done by two agents: the builder's own failing test, and
a second set written by someone who never saw the code. It is also pattern
B's cure at the root, since an expected value can't be taken from a
program that isn't there.

### Part 4: lanes (round C)

The architect's plan gains a `Needs:` line in each task, naming the
earlier tasks whose result it uses, or `none`. Tasks whose `Needs` are
committed, and whose **Files** lists share no file with a task in flight,
may run at once, each in its own copy, each with Part 3's pair. At most
three tasks are in flight. Commits land in plan order: a finished lane
waits for the tasks before it.

A lane's work comes back as its diff package, applied to the main tree by
the orchestrator when its turn comes, and the gate runs on the main tree
before the commit. So each commit's gate exit is read on exactly the tree
the commit holds. A package that doesn't apply cleanly ends the overlap
for that task: it is rebuilt in the main tree, in series, by the same
builder, resumed.

**A copy is proven before its results count.** It is its own git
repository, so fingerprints work in it. One break must fail in it first,
which shows its tests run its own code. A project whose tests can't run in
a copy (dependencies in ignored files, a package installed from the main
tree, a shared port or database) runs in series, and the build log says
why.

**Breaks fan out.** The tester's breaks each run in a throwaway copy,
several at once. A copy that is thrown away needs no restore and no
checksum, so a tree left broken can't happen.

Section 8's Part 3 wording on staging by name, on what a resumed session
needs in the build log with more than one task open, and on a fix that
touches another lane's file carries over, with "pair" read as "the tasks in
flight". `run-plan-decisions` item g changes with this round and not
before.

### Part 5: weight

Each task in a plan carries `Weight:`, set by the architect and approved
with the plan.

- `words`: the task changes prose only (docs, comments, a changelog) and
  nothing a program or a test reads. It gets the builder or the docs agent,
  the claim check, the gate and the commit. No adversarial round.
- `contract`: everything, as today. A task with no `Weight` line is this.
- `foundation`: a contract task that later tasks build on. It also gets
  the spec check before anything is built on it.

Before a `words` task is committed, the orchestrator checks its diff
against the claim: `package` lists the changed files, and a file that a
test reads or a program loads turns the task into `contract` by ruling. The
final `qa` pass reads the whole branch whatever the weights were.

### Part 6: fewer things coming back

Text changes, each small, each from the notes.

- `architect`, pattern A (notes 19, 32, 33, 41, 55, 71): Checked Values
  holds a line for each break the plan names and each test it calls a
  guard, as `worked out` or `not tried`; a fact about what a function
  receives says whether it was checked against the call or only against
  the source text; text the plan gives word for word is a checked value;
  each break names the tests it should fail.
- `test-engineer`, pattern B (note 51): for each new test, where the
  expected value comes from; if from the program under test, what
  independent thing pins it.
- `run-plan`, pattern C (notes 38, 39, 48, 56): a figure in a ruling, a
  parked item or a log line comes from `count` or a pasted output. The
  helper's `log` and `gate` close note 48 by construction.
- `run-plan`, pattern D (note 21): the test brief says what a later task
  in the plan will add to what this task's tests read.
- `brainstorm` (note 68): for a change someone will judge by eye, the
  playback shows the real output, before and after, for the place the eye
  lands first.

### The measure

Speed: working seconds per plan task. On the slow-gate fixture, old text
against new, four runs a side, median and range, as section 8. On real
runs, from the flight recorder's table.

Error rate, counted per task from the build log by `times`: fix rounds,
rulings that correct the plan, misread tests, findings in the final `qa`
pass. The four are reported beside the speed figure every round. On the
fixture the scorecard's floors stand in, as in section 8: four runs a
touched case, a miss read by hand before it counts.

The fixture still can't resume an agent and still ends before the `qa`
pass. Round B needs a second case on the same fixture that checks the
outcomes of Part 3: two dispatches in one message, the tester's files
absent from the builder's diff, each brought test seen failing in the
copy's report, one commit a task. Whether a headless eval session can run
two agents at once is not checked; if it can't, Part 3 is proven on a
real run and the design says so.

### The rounds

- **Round A:** Parts 1, 2, 5 and 6. No overlap, no proof touched on a code
  task.
- **Round B:** Part 3.
- **Round C:** Part 4.

A round is one batch on a branch, built by the team's own loop: text
drafted, planned by `architect`, built by `implement`, one `test-engineer`
round, the repo's gate, then the eval cases the change touches and the
timing case. After each round the owner gets the before and after figures,
the error counts and the scorecard rows. The rounds stop at the first of:
twice as fast, a round that gains under 10%, a missed quality floor (that
round's change comes out), or these three rounds. Pushes to `main`,
merges, tags and releases wait for the owner.

The session's estimate, not measured: overlap takes agent time per task to
about 0.7 of today's, receipts and the shared build folder to about 0.85
of that, the helper to about 0.88, fewer returns to about 0.88. Multiplied,
about 0.46. Every factor is a guess from section 8's figures. A plan whose
tasks each build on the last gets nothing from Part 4. Round A builds the
recorder first so the guesses are replaced by counts.

### Done when

- AC-1: on the slow-gate fixture, the median working time per plan task
  with the new text is half or less of the 3.6.0 median (330 seconds),
  over at least four runs a side, or the report to the owner says how far
  it got and why it stopped.
- AC-2: each subcommand in Part 1 exists, does what its line says, and
  exits non-zero when it did nothing; `brief` gives the same bytes as the
  awk block on every fixture the brief command's tests hold.
- AC-3: a run's work folder holds `stamps.tsv`, and its build log holds
  the `### Where the time went` table made from it.
- AC-4: `lint` reports each fault Part 1 lists on a plan built to have it,
  and nothing on a plan without faults.
- AC-5: a second gate call on an unchanged tree reads the receipt and runs
  nothing; after any edit it runs.
- AC-6 (round B): for a contract task, builder and tester go out in one
  message; the tester's files are new files, absent from the builder's
  diff; its report shows each brought test failing in the copy.
- AC-7 (round B): every proof run of 3.6.0 still happens on a contract
  task: the builder's failing test first, the claim checks, a break for
  every new test, the five runs, the orchestrator's repeat of one break,
  the real paths, and the gate's real exit code.
- AC-8 (round C): two tasks with `Needs: none` and no shared file are in
  flight together; with a `Needs` line or a shared file, they aren't.
- AC-9 (round C): each commit holds one task's files and tests, in plan
  order, and its gate ran on that commit's tree. No two writers are ever
  at work in one tree.
- AC-10: a `words` task has no adversarial round and a gate; one whose
  diff touches a file a test reads is run as `contract`.
- AC-11: a plan with no `Needs` and no `Weight` lines runs as it does at
  3.6.0, apart from the helper.
- AC-12: the four error counts are in every round's report, and on the
  touched scorecard cases, four runs each, the count of fully passed runs
  is no lower than the case's history.
- AC-13: the text changes of Part 6 are in their files, each with a case
  or a test that fails on the old text.

### Calls I made

- The helper lives inside the `run-plan` skill's folder and is one file.
- A receipt is keyed by fingerprint and command together.
- The tester in Part 3 writes new files only. A project that keeps tests
  in the files the builder edits runs in series.
- Three lanes at most.
- A lane's work returns as a diff package and the gate that counts is the
  one on the main tree.
- `[slow]` means more than twice the run's own median for that step.
- Round A takes only patterns A to D and note 68 from the notes. The rest
  is parked by name, so the batch stays one batch.
- The baseline stays 3.6.0's 330 seconds, so the three rounds and section
  8's two are judged on one line.

### Left to the builder

How the skill text names the script's path. How a copy is made (a plain
copy of tracked and untracked files with its own `git init`, or an
archive) and where it lives when `.git` is refused. The format of a
receipt and of `stamps.tsv`. How `copy --bring` tells a test file from
anything else. The exact wording in each agent and skill file, and the
pins that change on purpose, the script rule in `tests/test_structure.py`
among them. Whether `dist` needs a line for the new folder.

### Open

- Whether an installed plugin's skill folder can be reached by path from
  the session's Bash. Not checked. If it can't, the script is written into
  the work folder by the skill at "Before Task 1" from a fenced block, and
  Part 1 is otherwise unchanged.
- Whether a headless eval session can run two agents at once. Not checked.
- How much of a real run's time the fixed steps take. Section 8 counted
  the orchestrator's hours alone, not what filled them. The recorder says,
  on the first real run after round A.

### Parked

From the notes, by number, not built here and not declined: brainstorm 1,
2, 3, 4; architect 6, 7, 13, 23, 24, 64, 69; run-plan 8, 14, 15, 26, 31,
35, 40, 43, 44, 45, 49, 58, 59, 63, 65, 66, 72, 75, 76, 77, 81; implement
12, 17, 25, 27, 28, 61, 74; test-engineer 16; report contracts 29, 47.
The helper closes 26, 52, 53, 57, 60 and 81 as a side effect where its
subcommands replace hand-typed shell; those are checked off in round A's
build log if they hold.
