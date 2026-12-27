---
type: tool_used
tool: Agent
input_match: '(?=[\s\S]*"subagent_type":\s*"the-foundry:qa")(?=[\s\S]*Your slice is the defect review)'
min: 1
max: 1
---

Checks that exactly one `qa` call was told "Your slice is the defect review". It can't see what that reviewer did with the line.
