---
type: tool_used
tool: Agent
input_match: '(?=[\s\S]*"subagent_type":\s*"the-foundry:qa")(?=[\s\S]*Your slice is security and(?:\s|\\n)+dependencies)'
min: 1
max: 1
---

Checks that exactly one `qa` call was told "Your slice is security and dependencies", with the line break the skill's own wrapping puts after "and" allowed. It can't see what that reviewer did with the line.
