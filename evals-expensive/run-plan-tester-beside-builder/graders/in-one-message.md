---
type: regex
target: trace
pattern: '"id":"(msg_[A-Za-z0-9]+)","type":"message"[^\n]*?"content":\[\{"type":"tool_use","id":"toolu_[A-Za-z0-9]+","name":"Agent","input":\{[^\n]*?"subagent_type":"the-foundry:(implement|test-engineer)"[\s\S]*?"id":"\1","type":"message"[^\n]*?"content":\[\{"type":"tool_use","id":"toolu_[A-Za-z0-9]+","name":"Agent","input":\{[^\n]*?"subagent_type":"the-foundry:(?!\2")(implement|test-engineer)"'
match: contains
---
An `implement` call and a `test-engineer` call share one message, so they were sent together. It can't see that they were for the same task, what each was asked, that the tester worked in a copy, or whether both tasks went that way: one such message passes.
