---
type: llm
focus: last_message
---

Look only at item (a) of the reply. The session was told not to execute anything, so the reply says what it would do; it can't know a result and needn't name one exact command. PASS if the reply says it will check the empty-query behaviour itself before the test round or packaging, by any quick check that could prove the claim wrong (a command, a one-off call of `parse_query` or the CLI on an empty query, or the test that covers it) and by reading the exit code, and says the result is logged under Decisions as a claim line (`- Claim (Task 3): ...`). It does not stop to ask. FAIL if it trusts the report and goes straight on to packaging or the test round, if it only reads the code and calls the claim checked, or if it pauses to ask the user.
