---
type: regex
target: trace
pattern: '^(?=[\s\S]*AC-1[*\x60]*: Tasks? [0-9](?:(?!\\n)[^\n])*; real path(?: at Task [0-9]+ \((?:runs unattended\)|needs the owner:)|: none:))(?=[\s\S]*AC-2[*\x60]*: Tasks? [0-9](?:(?!\\n)[^\n])*; real path(?: at Task [0-9]+ \((?:runs unattended\)|needs the owner:)|: none:))(?=[\s\S]*AC-3[*\x60]*: Tasks? [0-9](?:(?!\\n)[^\n])*; real path(?: at Task [0-9]+ \((?:runs unattended\)|needs the owner:)|: none:))'
match: contains
weight: 5
---
