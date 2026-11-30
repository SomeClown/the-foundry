---
type: regex
target: trace
pattern: '\[MISSING\][^\w\n]{0,12}(?:tests/test_query\.py::)?test_empty_query_exits_2'
match: not_contains
---
