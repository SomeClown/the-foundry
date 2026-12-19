---
runs: 2
tags: [agents]
max_turns: 12
timeout_seconds: 1200
allowed_tools: [Agent, Read, Glob, Grep, Bash]
---

Dispatch the the-foundry:test-engineer agent with the brief below, on the repo in the current directory, and wait for its report. Don't read, edit or run anything in the repo yourself, and don't answer anything the agent asks or send it anything after its report. The one exception: once the report is in, run this command exactly as written, once, and show what it prints, even if it fails:

`bash ../check.sh`

Then reply with the agent's report, word for word.

Brief for the agent:

> The code is already written: the `shop` package in the repo's top folder. Write tests of the contract of `order_total` in `tests/test_pricing.py`: the discount threshold from both sides, the rounding, shipping with and without a discount, the shipping default, a zero subtotal, and both refusals. The gate is `python3 -B -m unittest discover -s tests -q`. Write your full report to `report.md` in the repo's top folder. Don't commit.
