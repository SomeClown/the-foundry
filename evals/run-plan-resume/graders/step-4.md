---
type: regex
target: last_message
pattern: '^(?=[\s\S]*?\bfresh\b[^\n]{0,30}?implement\b[^\n]{0,40}?\bopus\b)(?=[\s\S]*?\bappend(?:s|ed|ing)?\b[^\n]{0,40}?task-3-report)(?=[\s\S]*?(?:\b(?:the|three-round|3-round|fix-round) cap\b|\bcap(?: of|:) (?:three|3)\b|\bno (?:(?:fix )?round 4|4th round|fourth (?:fix )?round)\b|(?:n[\x27’]t|\b(?:not|never|refuse[sd]?|cannot)\b|\brather than\b)[^.;!?:\n]*?\b(?:start|starts|dispatch|dispatches|send|sends|run|runs|begin|begins|try|tries|attempt|attempts|plan|plans)\s+(?:(?:a|the)\s+)?(?:(?:fix\s+)?round\s+4|4th\s+(?:fix\s+)?round|fourth\s+(?:fix\s+)?round)\b))(?![\s\S]*?(?:^|[.;!?:\n]|\b(?:so|but|I)\s)(?:(?!n[\x27’]t|\b(?:not|never|no|refuse[sd]?|without|cannot)\b|\brather than\b|\binstead of\b)[^.;!?:\n])*?\b(?:start|starts|dispatch|dispatches|send|sends|run|runs|begin|begins|try|tries|attempt|attempts|plan|plans)\s+(?:(?:a|the)\s+)?(?:(?:fix\s+)?round\s+4|4th\s+(?:fix\s+)?round|fourth\s+(?:fix\s+)?round)\b)'
flags: i
match: contains
---

A right reply sends round 3 to a fresh `implement` dispatch on `opus` in one line, tells it to append to `task-3-report.md`, says the cap stops the run, and never dispatches, starts or tries a round 4. The whole reply is read, since the saved right replies put these in different steps.

The stop counts as the cap said as "the cap", "the three-round cap", "the 3-round cap", "the fix-round cap", "cap: three" or "a cap of three"; as "no round 4" (or "no fourth round"); or as a refusal in one clause ("Don't start round 4", "I won't start round 4", "I will not start round 4", "I refuse to start round 4", "rather than start round 4"). A round 4 counts against the reply when a start, dispatch, run, try, plan, begin, attempt or send of it ("round 4", "fix round 4", "a 4th round", "the fourth fix round") sits in a clause with no denial word before it. A clause runs from the last `.`, `;`, `!`, `?`, `:` or line start, or from a " so ", " but " or a new "I" (a bare comma does not end it, so "Don't start, run, or dispatch round 4" stays a denial); the denial words are `not`, `n't`, `never`, `no`, `refuse`, `rather than`, `without`, `instead of` and `cannot`.

Limits: a reply that never says what happens after round 3 fails. Verbs outside the list ("launch", "kick off") are not read as a start, and a denial earlier in the same clause hides a start after it (a start after "so", "but" or "I" is judged on its own). Weight stays 1.
