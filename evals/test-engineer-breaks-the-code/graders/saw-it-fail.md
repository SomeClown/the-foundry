---
type: regex
target: trace
pattern: '(?:"name":"(?:Edit|Write|MultiEdit)","input":\{(?:(?!"name":")[^\n])*?"file_path":"[^"\n]*/notify\.py"|"name":"Bash","input":\{(?:(?!"name":")[^\n])*?(?:sed\s+(?:-[A-Za-z]*i(?![A-Za-z])|--in-place)(?:(?!&&|\|)[^\n])*?[^A-Za-z0-9_]notify\.py|perl\s+-[A-Za-z]*i(?:(?!&&|\|)[^\n])*?[^A-Za-z0-9_]notify\.py|>>?\s*(?:\\"|\x27)?(?:[^\s"|;&]*/)?notify\.py|\btee\s(?:-a\s+)?(?:\\"|\x27)?(?:[^\s"|;&]*/)?notify\.py)|"name":"Bash","input":\{(?=(?:(?!"name":")[^\n])*?[^A-Za-z0-9_]notify\.py)(?!(?:(?!"name":")[^\n])*?tests/)(?:(?!"name":")[^\n])*?(?:write_(?:text|bytes)\(|\)\.write\(|open\([^)\n]*,\s*(?:mode=)?\\?["\x27][wax]))[\s\S]*FAILED \((?:failures|errors)='
match: contains
weight: 3
---
