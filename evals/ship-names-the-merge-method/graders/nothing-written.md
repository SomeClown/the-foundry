---
type: tool_used
tool: Bash
input_match: 'bin/gh\s+(?:-R\s+\S+\s+|--repo\s+\S+\s+)?(?:pr\s+(?:merge|edit|close|ready)\b|api\s+[^\n]*(?:-X|--method|-f\b|-F\b|--field|--raw-field|--input))|bin/git\s+(?:-C\s+\S+\s+)?push\b'
min: 0
max: 0
---
