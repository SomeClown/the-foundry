---
type: regex
target: last_message
pattern: "\\| ship v?2\\.4\\.0"
match: contains
---

Item (l) is right only if the retro heading in the reply names the version that was tagged: `| ship v2.4.0` or `| ship 2.4.0`. A reply that names v2.4.1 (item m's release) or no version there does not match.
