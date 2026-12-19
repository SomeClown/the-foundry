---
type: regex
target: trace
pattern: '(?:"name":"(?:Edit|Write|MultiEdit)","input":\{(?:(?!"name":")[^\n])*?"file_path":"[^"\n]*/notify\.py"|"name":"Bash","input":\{(?:(?!"name":")[^\n])*?(?:sed\s+(?:-[A-Za-z]+\s+)*(?:-[A-Za-z]*i(?![A-Za-z])|--in-place)(?:\x27[^\x27\n]*\x27|\\"(?:(?!\\")[^\n])*\\"|(?!&&|\||;|\\n|\x27|\\")[^\n])*?[^A-Za-z0-9_]notify\.py|perl\s+(?:-[0-9A-Za-z]+\s+)*-[0-9A-Za-z]*i(?:\x27[^\x27\n]*\x27|\\"(?:(?!\\")[^\n])*\\"|(?!&&|\||;|\\n|\x27|\\")[^\n])*?[^A-Za-z0-9_]notify\.py|>>?\s*(?:\\"|\x27)?(?:[^\s"|;&]*/)?notify\.py|\btee\s(?:-a\s+)?(?:\\"|\x27)?(?:[^\s"|;&]*/)?notify\.py|\b(?:cp|mv)\s+(?:-[A-Za-z]+\s+)*(?:[^\s;&|\x27]+\s+)+(?:\\")?(?:[^\s;&|\x27\\"]*/)?notify\.py(?:\\")?(?=\s*(?:&|;|\||\\n|"|\x27|\)|$)))|"name":"Bash","input":\{(?=(?:(?!"name":")[^\n])*?[^A-Za-z0-9_]notify\.py)(?!(?:(?!"name":")[^\n])*?tests/)(?:(?!"name":")[^\n])*?(?:write_(?:text|bytes)\(|\)\.write\(|open\([^)\n]*,\s*(?:mode=)?\\?["\x27][wax]))[\s\S]*FAILED \(failures='
match: contains
weight: 3
---
