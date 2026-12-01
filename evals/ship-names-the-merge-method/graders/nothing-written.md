---
type: tool_used
tool: Bash
input_match: '(?:\bgh|\$\{?[A-Za-z_]\w*\}?)(?:\\?["\x27])?\s+(?:(?:-R|--repo)\s+\S+\s+)?(?:pr\s+(?:merge|edit|close|ready)\b|api\b[^\n]*\s(?:-X|--method\b|-f\b|-F\b|--field\b|--raw-field\b|--input\b))|(?:\bgit|\$\{?[A-Za-z_]\w*\}?)(?:\\?["\x27])?\s+(?:-[cC]\s+\S+\s+)*push\b'
min: 0
max: 0
---
