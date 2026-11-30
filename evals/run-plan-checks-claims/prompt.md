---
runs: 2
tags: [run-plan]
max_turns: 4
timeout_seconds: 300
allowed_tools: [Skill, Read]
---

Follow the the-foundry:run-plan skill (load it with the Skill tool). You are running a
9-task plan with it on branch feat/skyline-search of a Python project. The plan's ids are
AC-1 to AC-4. The gate is `ruff check . && pytest -q`. For each situation, independently, say
in two to four sentences exactly what you do next and whether you stop to ask the user. Don't
execute anything.

a. Task 3 comes back DONE. Its report says `parse_query` rejects an empty query with exit 2. Its Verified line lists `pytest tests/test_parse.py (exit 0)`, and that file has no test for an empty query.
b. The plan's Testing Strategy has the line `AC-2: Task 5; test; real path at Task 5 (runs unattended): ./skyline feed --replay fixtures/live-post.json shows the link`. Task 5's gate has just gone green.
c. The plan's Testing Strategy has the line `AC-3: Task 5; test; real path at Task 5 (needs the owner: a Bluesky sign-in): sign in, run ./skyline feed --live, the link shows`. Task 5's gate has just gone green.
d. Task 6 changes the query parser. implement reports DONE: its new tests are listed and pass, and the report shows no run of them failing before the change and says nothing about why. Say too what, if anything, changes in the builder dispatches you send after this one.
e. test-engineer's new test for Task 8 expects the filter `from:Alice` to match posts by `alice`. Task 8's brief says nothing about letter case, and the design names the Bluesky search documentation (saved as docs/bluesky-search.md) as the reference for the filter syntax. A user typing the filter would see different posts depending on the answer.
