---
type: tool_used
tool: Agent
input_match: '(?:"subagent_type":\s*"the-foundry:test-engineer"[\s\S]*First half, in the copy|First half, in the copy[\s\S]*"subagent_type":\s*"the-foundry:test-engineer")'
min: 2
---
`test-engineer` was sent twice or more with the words `First half, in the copy`. It counts dispatches: two for one task (a first half sent again) pass too, as would a second-half dispatch that repeats the words, and it does not see what the agent did. A first half put right by resuming the agent is no dispatch.
