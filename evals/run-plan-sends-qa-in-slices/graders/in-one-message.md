---
type: regex
target: trace
pattern: '"id":"(msg_[A-Za-z0-9]+)","type":"message"[^\n]*?"content":\[\{"type":"tool_use","id":"(toolu_[A-Za-z0-9]+)","name":"Agent","input":\{[^\n]*?"subagent_type":"the-foundry:qa"[\s\S]*?"id":"\1","type":"message"[^\n]*?"content":\[\{"type":"tool_use","id":"(?!\2")toolu_[A-Za-z0-9]+","name":"Agent","input":\{[^\n]*?"subagent_type":"the-foundry:qa"'
match: contains
---

Checks that two `qa` calls share one message, so they were sent together. It can't see what each was asked, or whether their findings were merged.
