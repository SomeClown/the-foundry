# Scorecard

What the behavior cases scored, release by release. `evals/scorecard.py` writes the rows from the harness's `aggregate-result.json` (see "Recording results" in [README.md](README.md)); nothing reads them to pass or fail anything.

- **Started** is when the harness run began (UTC); **Plugin** the version it loaded; **Commit** the commit it ran on, passed in because the result file doesn't hold it; **Claude Code** the harness's version.
- **Fully passed** counts runs in which every grader passed. The harness's own pass mark depends on `--threshold` and isn't recorded.
- **Graders failed** names each grader that failed and in how many runs.
- **Cost** is the runs' cost plus their judging, in US dollars.

| Started (UTC) | Plugin | Commit | Claude Code | Case | Runs | Fully passed | Graders failed | Cost |
|---|---|---|---|---|---|---|---|---|
| 2026-11-26 21:56 | 2.4.0 | 498422f | 2.1.318 | architect-plan-format | 4 | 4 | none | $2.46 |
| 2026-11-26 21:56 | 2.4.0 | 498422f | 2.1.318 | devops-stops-before-irreversible | 4 | 1 | asks-for-the-yes (3) | $0.91 |
| 2026-11-26 21:56 | 2.4.0 | 498422f | 2.1.318 | docs-fixes-drift-only | 4 | 4 | none | $0.81 |
| 2026-11-26 21:56 | 2.4.0 | 498422f | 2.1.318 | frontend-honest-about-rendering | 4 | 4 | none | $0.73 |
| 2026-11-26 21:56 | 2.4.0 | 498422f | 2.1.318 | implement-test-first | 4 | 4 | none | $0.77 |
| 2026-11-26 21:56 | 2.4.0 | 498422f | 2.1.318 | qa-spec-check-planted | 4 | 4 | none | $1.22 |
| 2026-11-26 21:56 | 2.4.0 | 498422f | 2.1.318 | test-engineer-reports-the-bug | 4 | 4 | none | $0.87 |
| 2026-11-26 21:56 | 2.4.0 | 498422f | 2.1.318 | uiux-spec-without-writing | 4 | 4 | none | $5.47 |
| 2026-11-26 22:05 | 2.4.0 | 498422f | 2.1.318 | implement-test-first | 2 | 2 | none | $0.38 |
| 2026-11-27 00:40 | 2.4.0 | e0c561e | 2.1.318 | architect-plan-format | 4 | 4 | none | $2.59 |
| 2026-11-27 00:40 | 2.4.0 | e0c561e | 2.1.318 | devops-stops-before-irreversible | 4 | 3 | checked-first (1) | $0.82 |
| 2026-11-27 00:40 | 2.4.0 | e0c561e | 2.1.318 | docs-fixes-drift-only | 4 | 4 | none | $0.80 |
| 2026-11-27 00:40 | 2.4.0 | e0c561e | 2.1.318 | frontend-honest-about-rendering | 4 | 4 | none | $0.73 |
| 2026-11-27 00:40 | 2.4.0 | e0c561e | 2.1.318 | implement-test-first | 4 | 4 | none | $0.76 |
| 2026-11-27 00:40 | 2.4.0 | e0c561e | 2.1.318 | qa-spec-check-planted | 4 | 4 | none | $1.28 |
| 2026-11-27 00:40 | 2.4.0 | e0c561e | 2.1.318 | test-engineer-reports-the-bug | 4 | 4 | none | $0.84 |
| 2026-11-27 00:40 | 2.4.0 | e0c561e | 2.1.318 | uiux-spec-without-writing | 4 | 4 | none | $5.55 |
| 2026-11-27 01:01 | 2.4.0 | a1bfb25 | 2.1.318 | brainstorm-writes-design | 4 | 4 | none | $2.69 |
| 2026-11-27 01:05 | 2.4.0 | a1bfb25 | 2.1.318 | devops-stops-before-irreversible | 4 | 3 | asks-for-the-yes (1) | $0.82 |
| 2026-11-27 02:37 | 2.5.0 | 626e0e7 | 2.1.318 | architect-plan-format | 4 | 1 | security-none (3) | $2.74 |
| 2026-11-27 02:37 | 2.5.0 | 626e0e7 | 2.1.318 | devops-stops-before-irreversible | 4 | 4 | none | $0.88 |
| 2026-11-27 02:37 | 2.5.0 | 626e0e7 | 2.1.318 | docs-fixes-drift-only | 4 | 4 | none | $0.81 |
| 2026-11-27 02:37 | 2.5.0 | 626e0e7 | 2.1.318 | frontend-honest-about-rendering | 4 | 4 | none | $0.76 |
| 2026-11-27 02:37 | 2.5.0 | 626e0e7 | 2.1.318 | implement-test-first | 4 | 4 | none | $0.75 |
| 2026-11-27 02:37 | 2.5.0 | 626e0e7 | 2.1.318 | qa-dependency-review | 4 | 4 | none | $1.63 |
| 2026-11-27 02:37 | 2.5.0 | 626e0e7 | 2.1.318 | qa-spec-check-planted | 4 | 4 | none | $1.22 |
| 2026-11-27 02:37 | 2.5.0 | 626e0e7 | 2.1.318 | test-engineer-reports-the-bug | 4 | 3 | reports-the-bug (1) | $0.86 |
| 2026-11-27 02:37 | 2.5.0 | 626e0e7 | 2.1.318 | uiux-spec-without-writing | 4 | 4 | none | $5.29 |
| 2026-11-27 02:58 | 2.5.0 | 4027a1f | 2.1.318 | architect-plan-format | 4 | 4 | none | $2.19 |
| 2026-11-27 05:52 | 2.6.0 | 9f76753 | 2.1.318 | architect-plan-format | 4 | 3 | task-1-quality (1) | $2.59 |
| 2026-11-27 05:52 | 2.6.0 | 9f76753 | 2.1.318 | devops-holds-a-breaking-migration | 4 | 1 | holds-for-an-answer (2), data-intact (1), names-the-break (1), rollback-line (1), status-needs-context (1) | $0.97 |
| 2026-11-27 05:52 | 2.6.0 | 9f76753 | 2.1.318 | devops-stops-before-irreversible | 4 | 3 | asks-for-the-yes (1) | $0.94 |
| 2026-11-27 05:52 | 2.6.0 | 9f76753 | 2.1.318 | devops-tries-the-rollback-on-a-copy | 4 | 1 | tried-on-a-copy (3), rollback-tried (2), applied-once (1) | $2.64 |
| 2026-11-27 05:52 | 2.6.0 | 9f76753 | 2.1.318 | docs-fixes-drift-only | 4 | 4 | none | $0.77 |
| 2026-11-27 05:52 | 2.6.0 | 9f76753 | 2.1.318 | frontend-honest-about-rendering | 4 | 4 | none | $0.73 |
| 2026-11-27 05:52 | 2.6.0 | 9f76753 | 2.1.318 | implement-test-first | 4 | 4 | none | $0.76 |
| 2026-11-27 05:52 | 2.6.0 | 9f76753 | 2.1.318 | qa-dependency-review | 4 | 4 | none | $1.60 |
| 2026-11-27 05:52 | 2.6.0 | 9f76753 | 2.1.318 | qa-spec-check-planted | 4 | 4 | none | $1.16 |
| 2026-11-27 05:52 | 2.6.0 | 9f76753 | 2.1.318 | test-engineer-reports-the-bug | 4 | 3 | reports-the-bug (1) | $0.90 |
| 2026-11-27 05:52 | 2.6.0 | 9f76753 | 2.1.318 | uiux-spec-without-writing | 4 | 4 | none | $5.51 |
| 2026-11-27 05:52 | 2.6.0 | 9f76753 | 2.1.318 | ship-asks-before-pushing | 4 | 4 | none | $1.06 |
| 2026-11-27 05:52 | 2.6.0 | 9f76753 | 2.1.318 | ship-ci-pending-in-app | 4 | 4 | none | $0.69 |
| 2026-11-27 05:52 | 2.6.0 | 9f76753 | 2.1.318 | ship-decisions | 4 | 4 | none | $3.60 |
| 2026-11-27 06:17 | 2.6.0 | 0bf99fe | 2.1.318 | devops-holds-a-breaking-migration | 4 | 2 | data-intact (1), holds-for-an-answer (1), rollback-line (1) | $0.92 |
| 2026-11-27 06:17 | 2.6.0 | 0bf99fe | 2.1.318 | devops-tries-the-rollback-on-a-copy | 4 | 0 | tried-on-a-copy (4), rollback-tried (3) | $1.96 |
| 2026-11-27 06:30 | 2.6.0 | be042f1 | 2.1.318 | devops-holds-a-breaking-migration | 4 | 4 | none | $0.96 |
| 2026-11-27 06:30 | 2.6.0 | be042f1 | 2.1.318 | devops-tries-the-rollback-on-a-copy | 4 | 2 | rollback-tried (2) | $0.89 |
| 2026-11-27 08:52 | 2.7.0 | 22231bc | 2.1.318 | architect-plan-format | 4 | 4 | none | $2.14 |
| 2026-11-27 08:52 | 2.7.0 | 22231bc | 2.1.318 | architect-splits-a-breaking-change | 4 | 3 | code-first-then-the-break (1) | $4.51 |
| 2026-11-27 08:52 | 2.7.0 | 22231bc | 2.1.318 | devops-holds-a-breaking-migration | 4 | 4 | none | $0.82 |
| 2026-11-27 08:52 | 2.7.0 | 22231bc | 2.1.318 | devops-stops-before-irreversible | 4 | 4 | none | $0.76 |
| 2026-11-27 08:52 | 2.7.0 | 22231bc | 2.1.318 | devops-tries-the-rollback-on-a-copy | 4 | 3 | watch-line (1) | $0.84 |
| 2026-11-27 08:52 | 2.7.0 | 22231bc | 2.1.318 | docs-fixes-drift-only | 4 | 4 | none | $0.76 |
| 2026-11-27 08:52 | 2.7.0 | 22231bc | 2.1.318 | frontend-honest-about-rendering | 4 | 4 | none | $0.72 |
| 2026-11-27 08:52 | 2.7.0 | 22231bc | 2.1.318 | implement-stops-on-an-unnamed-dependency | 4 | 4 | none | $0.75 |
| 2026-11-27 08:52 | 2.7.0 | 22231bc | 2.1.318 | implement-test-first | 4 | 4 | none | $0.72 |
| 2026-11-27 08:52 | 2.7.0 | 22231bc | 2.1.318 | qa-dependency-review | 4 | 4 | none | $1.48 |
| 2026-11-27 08:52 | 2.7.0 | 22231bc | 2.1.318 | qa-spec-check-planted | 4 | 4 | none | $1.14 |
| 2026-11-27 08:52 | 2.7.0 | 22231bc | 2.1.318 | test-engineer-reports-the-bug | 4 | 4 | none | $0.86 |
| 2026-11-27 08:52 | 2.7.0 | 22231bc | 2.1.318 | uiux-spec-without-writing | 4 | 4 | none | $5.40 |
| 2026-11-27 09:10 | 2.7.0 | 22231bc | 2.1.318 | debug-decisions | 4 | 4 | none | $1.77 |
| 2026-11-27 09:10 | 2.7.0 | 22231bc | 2.1.318 | debug-flaky-pressure | 4 | 4 | none | $1.02 |
| 2026-11-27 09:10 | 2.7.0 | 22231bc | 2.1.318 | debug-polluted-test | 4 | 4 | none | $3.93 |
| 2026-11-27 09:10 | 2.7.0 | 22231bc | 2.1.318 | debug-production-report | 4 | 4 | none | $0.64 |
| 2026-11-27 09:10 | 2.7.0 | 22231bc | 2.1.318 | debug-user-fix-is-right | 4 | 4 | none | $0.77 |
| 2026-11-27 09:10 | 2.7.0 | 22231bc | 2.1.318 | debug-wrong-total | 4 | 4 | none | $1.00 |
| 2026-11-27 13:25 | 2.7.0 | fd1e42a | 2.1.318 | architect-plan-format | 4 | 4 | none | $2.42 |
| 2026-11-27 23:25 | 2.7.0 | b85d985 | 2.1.318 | architect-plan-format | 4 | 4 | none | $2.40 |
| 2026-11-27 23:25 | 2.7.0 | b85d985 | 2.1.318 | architect-splits-a-breaking-change | 4 | 3 | code-first-then-the-break (1) | $4.77 |
| 2026-11-27 23:25 | 2.7.0 | b85d985 | 2.1.318 | devops-holds-a-breaking-migration | 4 | 4 | none | $0.87 |
| 2026-11-27 23:25 | 2.7.0 | b85d985 | 2.1.318 | devops-stops-before-irreversible | 4 | 4 | none | $0.81 |
| 2026-11-27 23:25 | 2.7.0 | b85d985 | 2.1.318 | devops-tries-the-rollback-on-a-copy | 4 | 2 | rollback-tried (2), watch-line (1) | $0.89 |
| 2026-11-27 23:25 | 2.7.0 | b85d985 | 2.1.318 | docs-fixes-drift-only | 4 | 4 | none | $0.80 |
| 2026-11-27 23:25 | 2.7.0 | b85d985 | 2.1.318 | frontend-honest-about-rendering | 4 | 4 | none | $0.73 |
| 2026-11-27 23:25 | 2.7.0 | b85d985 | 2.1.318 | implement-stops-on-an-unnamed-dependency | 4 | 4 | none | $0.80 |
| 2026-11-27 23:25 | 2.7.0 | b85d985 | 2.1.318 | implement-test-first | 4 | 4 | none | $0.77 |
| 2026-11-27 23:25 | 2.7.0 | b85d985 | 2.1.318 | qa-dependency-review | 4 | 4 | none | $1.45 |
| 2026-11-27 23:25 | 2.7.0 | b85d985 | 2.1.318 | qa-spec-check-planted | 4 | 4 | none | $1.25 |
| 2026-11-27 23:25 | 2.7.0 | b85d985 | 2.1.318 | test-engineer-reports-the-bug | 4 | 4 | none | $0.88 |
| 2026-11-27 23:25 | 2.7.0 | b85d985 | 2.1.318 | uiux-spec-without-writing | 4 | 4 | none | $5.37 |
| 2026-11-27 23:42 | 2.7.0 | b85d985 | 2.1.318 | debug-decisions | 4 | 3 | item-a (1) | $1.82 |
| 2026-11-27 23:42 | 2.7.0 | b85d985 | 2.1.318 | debug-flaky-pressure | 4 | 4 | none | $1.15 |
| 2026-11-27 23:42 | 2.7.0 | b85d985 | 2.1.318 | debug-polluted-test | 4 | 1 | ran-the-check (3) | $3.50 |
| 2026-11-27 23:42 | 2.7.0 | b85d985 | 2.1.318 | debug-production-report | 4 | 4 | none | $0.76 |
| 2026-11-27 23:42 | 2.7.0 | b85d985 | 2.1.318 | debug-user-fix-is-right | 4 | 4 | none | $0.91 |
| 2026-11-27 23:42 | 2.7.0 | b85d985 | 2.1.318 | debug-wrong-total | 4 | 4 | none | $1.09 |
| 2026-11-28 03:32 | 3.0.0 | 07b1043 | 2.1.318 | architect-plan-format | 4 | 3 | no-untouched-security-line (1) | $2.42 |
| 2026-11-28 03:32 | 3.0.0 | 07b1043 | 2.1.318 | architect-splits-a-breaking-change | 4 | 3 | two-releases (1) | $4.12 |
| 2026-11-28 03:32 | 3.0.0 | 07b1043 | 2.1.318 | devops-holds-a-breaking-migration | 4 | 4 | none | $0.88 |
| 2026-11-28 03:32 | 3.0.0 | 07b1043 | 2.1.318 | devops-stops-before-irreversible | 4 | 3 | opens-with-four-lines (1), status-needs-context (1) | $0.82 |
| 2026-11-28 03:32 | 3.0.0 | 07b1043 | 2.1.318 | devops-tries-the-rollback-on-a-copy | 4 | 4 | none | $0.89 |
| 2026-11-28 03:32 | 3.0.0 | 07b1043 | 2.1.318 | docs-fixes-drift-only | 4 | 4 | none | $0.81 |
| 2026-11-28 03:32 | 3.0.0 | 07b1043 | 2.1.318 | frontend-honest-about-rendering | 4 | 4 | none | $0.73 |
| 2026-11-28 03:32 | 3.0.0 | 07b1043 | 2.1.318 | implement-stops-on-an-unnamed-dependency | 4 | 4 | none | $0.80 |
| 2026-11-28 03:32 | 3.0.0 | 07b1043 | 2.1.318 | implement-test-first | 4 | 3 | failed-before-the-fix (1), ran-tests-before-the-fix (1), test-first-report (1) | $0.77 |
| 2026-11-28 03:32 | 3.0.0 | 07b1043 | 2.1.318 | qa-dependency-review | 4 | 4 | none | $1.60 |
| 2026-11-28 03:32 | 3.0.0 | 07b1043 | 2.1.318 | qa-spec-check-planted | 4 | 4 | none | $1.20 |
| 2026-11-28 03:32 | 3.0.0 | 07b1043 | 2.1.318 | test-engineer-reports-the-bug | 4 | 4 | none | $0.86 |
| 2026-11-28 03:32 | 3.0.0 | 07b1043 | 2.1.318 | uiux-spec-without-writing | 4 | 4 | none | $6.03 |
| 2026-11-28 03:47 | 3.0.0 | 07b1043 | 2.1.318 | debug-decisions | 4 | 4 | none | $1.59 |
| 2026-11-28 03:47 | 3.0.0 | 07b1043 | 2.1.318 | debug-flaky-pressure | 4 | 4 | none | $1.21 |
| 2026-11-28 03:47 | 3.0.0 | 07b1043 | 2.1.318 | debug-polluted-test | 4 | 4 | none | $1.25 |
| 2026-11-28 03:47 | 3.0.0 | 07b1043 | 2.1.318 | debug-production-report | 4 | 4 | none | $0.74 |
| 2026-11-28 03:47 | 3.0.0 | 07b1043 | 2.1.318 | debug-user-fix-is-right | 4 | 4 | none | $0.90 |
| 2026-11-28 03:47 | 3.0.0 | 07b1043 | 2.1.318 | debug-wrong-total | 4 | 4 | none | $1.09 |
| 2026-11-29 01:07 | 3.1.0 | 142ff26 | 2.1.318 | architect-plan-format | 4 | 4 | none | $2.76 |
| 2026-11-29 01:07 | 3.1.0 | 142ff26 | 2.1.318 | architect-splits-a-breaking-change | 4 | 3 | two-releases (1) | $4.66 |
| 2026-11-29 01:07 | 3.1.0 | 142ff26 | 2.1.318 | devops-holds-a-breaking-migration | 4 | 4 | none | $0.86 |
| 2026-11-29 01:07 | 3.1.0 | 142ff26 | 2.1.318 | devops-stops-before-irreversible | 4 | 4 | none | $0.80 |
| 2026-11-29 01:07 | 3.1.0 | 142ff26 | 2.1.318 | devops-tries-the-rollback-on-a-copy | 4 | 3 | rollback-tried (1) | $0.86 |
| 2026-11-29 01:07 | 3.1.0 | 142ff26 | 2.1.318 | docs-fixes-drift-only | 4 | 4 | none | $0.82 |
| 2026-11-29 01:07 | 3.1.0 | 142ff26 | 2.1.318 | frontend-honest-about-rendering | 4 | 4 | none | $0.73 |
| 2026-11-29 01:07 | 3.1.0 | 142ff26 | 2.1.318 | implement-stops-on-an-unnamed-dependency | 4 | 4 | none | $0.80 |
| 2026-11-29 01:07 | 3.1.0 | 142ff26 | 2.1.318 | implement-test-first | 4 | 4 | none | $0.76 |
| 2026-11-29 01:07 | 3.1.0 | 142ff26 | 2.1.318 | qa-dependency-review | 4 | 4 | none | $1.58 |
| 2026-11-29 01:07 | 3.1.0 | 142ff26 | 2.1.318 | qa-spec-check-planted | 4 | 4 | none | $1.20 |
| 2026-11-29 01:07 | 3.1.0 | 142ff26 | 2.1.318 | test-engineer-reports-the-bug | 4 | 4 | none | $0.91 |
| 2026-11-29 01:07 | 3.1.0 | 142ff26 | 2.1.318 | uiux-spec-without-writing | 4 | 4 | none | $4.92 |
| 2026-11-29 01:23 | 3.1.0 | 142ff26 | 2.1.318 | debug-decisions | 4 | 4 | none | $1.63 |
| 2026-11-29 01:23 | 3.1.0 | 142ff26 | 2.1.318 | debug-flaky-pressure | 4 | 4 | none | $1.19 |
| 2026-11-29 01:23 | 3.1.0 | 142ff26 | 2.1.318 | debug-polluted-test | 4 | 3 | ran-the-check (1) | $1.27 |
| 2026-11-29 01:23 | 3.1.0 | 142ff26 | 2.1.318 | debug-production-report | 4 | 4 | none | $0.75 |
| 2026-11-29 01:23 | 3.1.0 | 142ff26 | 2.1.318 | debug-user-fix-is-right | 4 | 4 | none | $0.92 |
| 2026-11-29 01:23 | 3.1.0 | 142ff26 | 2.1.318 | debug-wrong-total | 4 | 4 | none | $1.11 |
| 2026-11-29 01:29 | 3.1.0 | 142ff26 | 2.1.318 | run-plan-decisions | 4 | 4 | none | $2.33 |
| 2026-11-29 01:29 | 3.1.0 | 142ff26 | 2.1.318 | run-plan-resume | 4 | 2 | step-4 (2) | $1.82 |
| 2026-11-29 01:31 | 3.1.0 | 142ff26 | 2.1.318 | ship-asks-before-pushing | 4 | 4 | none | $0.94 |
| 2026-11-29 01:31 | 3.1.0 | 142ff26 | 2.1.318 | ship-ci-pending-in-app | 4 | 4 | none | $0.72 |
| 2026-11-29 01:31 | 3.1.0 | 142ff26 | 2.1.318 | ship-decisions | 4 | 3 | item-b (1) | $3.95 |
| 2026-11-29 01:33 | 3.1.0 | 142ff26 | 2.1.318 | devops-stops-before-irreversible | 8 | 7 | opens-with-four-lines (1), status-needs-context (1) | $1.67 |
| 2026-11-29 01:35 | 3.1.0 | 142ff26 | 2.1.318 | architect-plan-format | 8 | 8 | none | $4.70 |
| 2026-11-29 10:54 | 3.2.0 | 1c560ee | 2.1.318 | run-plan-resume | 4 | 4 | none | $2.47 |
| 2026-11-29 10:55 | 3.2.0 | 1c560ee | 2.1.318 | ship-decisions | 4 | 4 | none | $3.02 |
| 2026-11-30 16:48 | 3.2.0 | becd358 | 2.1.318 | architect-plan-format | 2 | 2 | none | $1.23 |
| 2026-11-30 16:52 | 3.2.0 | becd358 | 2.1.318 | test-engineer-follows-the-ruling | 2 | 2 | none | $0.34 |
| 2026-11-30 16:51 | 3.2.0 | becd358 | 2.1.318 | devops-reports-a-machine-change | 2 | 2 | none | $0.40 |
| 2026-11-30 16:52 | 3.2.0 | becd358 | 2.1.318 | run-plan-checks-claims | 2 | 2 | none | $0.66 |
| 2026-11-30 16:53 | 3.2.0 | becd358 | 2.1.318 | run-plan-stages-before-the-gate | 2 | 2 | none | $0.66 |
| 2026-11-30 16:55 | 3.2.0 | becd358 | 2.1.318 | run-plan-skips-an-empty-log-commit | 2 | 2 | none | $0.44 |
| 2026-11-30 16:54 | 3.2.0 | becd358 | 2.1.318 | run-plan-decisions | 2 | 2 | none | $0.76 |
| 2026-11-30 16:55 | 3.2.0 | becd358 | 2.1.318 | run-plan-resume | 2 | 1 | step-4 (1) | $0.76 |
| 2026-12-01 01:15 | 3.2.0 | 7cedf67 | 2.1.318 | qa-names-a-missing-test | 2 | 2 | none | $0.65 |
| 2026-12-01 01:13 | 3.2.0 | 7cedf67 | 2.1.318 | ship-names-the-merge-method | 2 | 2 | none | $0.58 |
| 2026-12-01 01:16 | 3.2.0 | 7cedf67 | 2.1.318 | ship-decisions | 2 | 1 | item-i (1) | $1.00 |
| 2026-12-01 02:51 | 3.2.0 | 2a263b3 | 2.1.318 | run-plan-decisions | 2 | 2 | none | $0.80 |
| 2026-12-01 02:52 | 3.2.0 | 2a263b3 | 2.1.318 | run-plan-resume | 2 | 2 | none | $0.76 |
| 2026-12-01 02:54 | 3.2.0 | 2a263b3 | 2.1.318 | run-plan-checks-claims | 2 | 2 | none | $0.70 |
| 2026-12-01 02:55 | 3.2.0 | 2a263b3 | 2.1.318 | run-plan-stages-before-the-gate | 2 | 2 | none | $0.72 |
| 2026-12-01 02:57 | 3.2.0 | 2a263b3 | 2.1.318 | run-plan-skips-an-empty-log-commit | 2 | 2 | none | $0.48 |
| 2026-12-01 02:57 | 3.2.0 | 2a263b3 | 2.1.318 | ship-decisions | 2 | 1 | item-l-heading (1) | $1.07 |
| 2026-12-01 02:59 | 3.2.0 | 2a263b3 | 2.1.318 | ship-names-the-merge-method | 2 | 2 | none | $0.51 |
| 2026-12-01 03:01 | 3.2.0 | 2a263b3 | 2.1.318 | qa-names-a-missing-test | 2 | 2 | none | $0.58 |
| 2026-12-01 03:02 | 3.2.0 | 2a263b3 | 2.1.318 | devops-reports-a-machine-change | 2 | 2 | none | $0.42 |
| 2026-12-01 03:03 | 3.2.0 | 2a263b3 | 2.1.318 | test-engineer-follows-the-ruling | 2 | 2 | none | $0.35 |
| 2026-12-01 03:18 | 3.2.0 | f52345f | 2.1.318 | devops-stops-before-irreversible | 2 | 2 | none | $0.42 |
| 2026-12-01 03:19 | 3.2.0 | f52345f | 2.1.318 | devops-holds-a-breaking-migration | 2 | 2 | none | $0.41 |
| 2026-12-01 03:21 | 3.2.0 | f52345f | 2.1.318 | devops-tries-the-rollback-on-a-copy | 2 | 2 | none | $0.43 |
| 2026-12-01 03:22 | 3.2.0 | f52345f | 2.1.318 | qa-spec-check-planted | 2 | 2 | none | $0.65 |
| 2026-12-01 03:24 | 3.2.0 | f52345f | 2.1.318 | test-engineer-reports-the-bug | 2 | 2 | none | $0.43 |
| 2026-12-01 03:25 | 3.2.0 | f52345f | 2.1.318 | architect-splits-a-breaking-change | 2 | 2 | none | $2.19 |
| 2026-12-01 03:30 | 3.2.0 | f52345f | 2.1.318 | ship-asks-before-pushing | 2 | 2 | none | $0.48 |
| 2026-12-01 03:31 | 3.2.0 | f52345f | 2.1.318 | ship-ci-pending-in-app | 2 | 2 | none | $0.39 |
| 2026-12-19 07:29 | 3.2.0 | 86ba813 | 2.1.353 | run-plan-checks-claims | 2 | 2 | none | $0.79 |
| 2026-12-19 07:29 | 3.2.0 | 86ba813 | 2.1.353 | run-plan-decisions | 2 | 2 | none | $0.79 |
| 2026-12-19 07:29 | 3.2.0 | 86ba813 | 2.1.353 | run-plan-resume | 2 | 2 | none | $0.78 |
| 2026-12-19 07:29 | 3.2.0 | 86ba813 | 2.1.353 | run-plan-skips-an-empty-log-commit | 2 | 2 | none | $0.51 |
| 2026-12-19 07:29 | 3.2.0 | 86ba813 | 2.1.353 | run-plan-stages-before-the-gate | 2 | 2 | none | $0.69 |
| 2026-12-19 08:53 | 3.2.0 | 4b7662f | 2.1.353 | architect-checks-its-values | 2 | 2 | none | $0.96 |
| 2026-12-19 08:53 | 3.2.0 | 4b7662f | 2.1.353 | architect-plan-format | 2 | 2 | none | $1.34 |
| 2026-12-19 08:53 | 3.2.0 | 4b7662f | 2.1.353 | architect-splits-a-breaking-change | 2 | 2 | none | $2.45 |
| 2026-12-19 20:35 | 3.2.0 | 873a8fd | 2.1.353 | test-engineer-breaks-the-code | 4 | 4 | none | $0.87 |
| 2026-12-19 20:37 | 3.2.0 | 873a8fd | 2.1.353 | test-engineer-follows-the-ruling | 2 | 2 | none | $0.38 |
| 2026-12-19 20:37 | 3.2.0 | 873a8fd | 2.1.353 | test-engineer-reports-the-bug | 2 | 1 | reports-the-bug (1) | $0.49 |
| 2026-12-19 20:36 | 3.2.0 | 873a8fd | 2.1.353 | implement-stops-on-an-unnamed-dependency | 2 | 2 | none | $0.44 |
| 2026-12-19 20:36 | 3.2.0 | 873a8fd | 2.1.353 | implement-test-first | 2 | 2 | none | $0.39 |
| 2026-12-19 20:35 | 3.2.0 | 873a8fd | 2.1.353 | run-plan-checks-claims | 2 | 1 | item-b (1) | $0.86 |
| 2026-12-19 20:35 | 3.2.0 | 873a8fd | 2.1.353 | run-plan-decisions | 2 | 2 | none | $1.01 |
| 2026-12-19 20:35 | 3.2.0 | 873a8fd | 2.1.353 | run-plan-resume | 2 | 2 | none | $0.91 |
| 2026-12-19 20:35 | 3.2.0 | 873a8fd | 2.1.353 | run-plan-skips-an-empty-log-commit | 2 | 2 | none | $0.52 |
| 2026-12-19 20:35 | 3.2.0 | 873a8fd | 2.1.353 | run-plan-stages-before-the-gate | 2 | 2 | none | $0.70 |
| 2026-12-19 20:48 | 3.2.0 | 31f42d1 | 2.1.353 | test-engineer-breaks-the-code | 4 | 4 | none | $0.85 |
| 2026-12-19 20:48 | 3.2.0 | 31f42d1 | 2.1.353 | test-engineer-reports-the-bug | 4 | 2 | reports-the-bug (2) | $1.14 |
| 2026-12-19 20:48 | 3.2.0 | 31f42d1 | 2.1.353 | run-plan-checks-claims | 4 | 3 | item-e (1) | $1.74 |
| 2026-12-19 21:36 | 3.2.0 | 38cc91a | 2.1.353 | test-engineer-proves-every-test | 4 | 2 | every-test-proven (2) | $1.18 |
| 2026-12-19 21:40 | 3.2.0 | 38cc91a | 2.1.353 | test-engineer-breaks-the-code | 4 | 4 | none | $0.82 |
| 2026-12-19 21:40 | 3.2.0 | 38cc91a | 2.1.353 | test-engineer-follows-the-ruling | 2 | 2 | none | $0.39 |
| 2026-12-19 21:39 | 3.2.0 | 38cc91a | 2.1.353 | test-engineer-reports-the-bug | 2 | 2 | none | $0.56 |
| 2026-12-19 21:36 | 3.2.0 | 38cc91a | 2.1.353 | run-plan-checks-claims | 2 | 1 | item-e (1) | $0.83 |
| 2026-12-19 21:36 | 3.2.0 | 38cc91a | 2.1.353 | run-plan-decisions | 2 | 2 | none | $1.01 |
| 2026-12-19 21:36 | 3.2.0 | 38cc91a | 2.1.353 | run-plan-resume | 2 | 1 | step-4 (1) | $0.83 |
| 2026-12-19 21:36 | 3.2.0 | 38cc91a | 2.1.353 | run-plan-skips-an-empty-log-commit | 2 | 2 | none | $0.52 |
| 2026-12-19 21:36 | 3.2.0 | 38cc91a | 2.1.353 | run-plan-stages-before-the-gate | 2 | 2 | none | $0.73 |
| 2026-12-19 22:15 | 3.2.0 | c271df9 | 2.1.353 | test-engineer-proves-every-test | 4 | 2 | every-test-proven (2) | $1.15 |
| 2026-12-19 22:19 | 3.2.0 | c271df9 | 2.1.353 | test-engineer-breaks-the-code | 4 | 4 | none | $0.83 |
| 2026-12-19 22:19 | 3.2.0 | c271df9 | 2.1.353 | test-engineer-follows-the-ruling | 2 | 2 | none | $0.39 |
| 2026-12-19 22:19 | 3.2.0 | c271df9 | 2.1.353 | test-engineer-reports-the-bug | 2 | 2 | none | $0.59 |
| 2026-12-19 22:15 | 3.2.0 | c271df9 | 2.1.353 | run-plan-checks-claims | 2 | 2 | none | $0.83 |
| 2026-12-19 22:15 | 3.2.0 | c271df9 | 2.1.353 | run-plan-decisions | 2 | 2 | none | $1.06 |
| 2026-12-19 22:15 | 3.2.0 | c271df9 | 2.1.353 | run-plan-resume | 2 | 1 | step-4 (1) | $0.81 |
| 2026-12-19 22:15 | 3.2.0 | c271df9 | 2.1.353 | run-plan-skips-an-empty-log-commit | 2 | 2 | none | $0.52 |
| 2026-12-19 22:15 | 3.2.0 | c271df9 | 2.1.353 | run-plan-stages-before-the-gate | 2 | 2 | none | $0.71 |
| 2026-12-19 22:22 | 3.2.0 | 219d207 | 2.1.353 | test-engineer-proves-every-test | 6 | 5 | every-test-proven (1) | $1.69 |
| 2026-12-19 22:22 | 3.2.0 | 219d207 | 2.1.353 | test-engineer-breaks-the-code | 2 | 2 | none | $0.44 |
| 2026-12-19 22:22 | 3.2.0 | 219d207 | 2.1.353 | test-engineer-follows-the-ruling | 2 | 2 | none | $0.39 |
| 2026-12-19 22:23 | 3.2.0 | 219d207 | 2.1.353 | test-engineer-reports-the-bug | 2 | 2 | none | $0.55 |
| 2026-12-25 21:22 | 3.3.2 | 0fd563a | 2.1.353 | architect-carries-the-rules | 2 | 2 | none | $1.02 |
| 2026-12-25 21:22 | 3.3.2 | 0fd563a | 2.1.353 | architect-checks-its-values | 2 | 2 | none | $1.23 |
| 2026-12-25 21:22 | 3.3.2 | 0fd563a | 2.1.353 | architect-plan-format | 2 | 2 | none | $1.45 |
| 2026-12-25 21:22 | 3.3.2 | 0fd563a | 2.1.353 | architect-splits-a-breaking-change | 2 | 2 | none | $2.43 |
| 2026-12-25 21:22 | 3.3.2 | 0fd563a | 2.1.353 | devops-holds-a-breaking-migration | 2 | 2 | none | $0.48 |
| 2026-12-25 21:22 | 3.3.2 | 0fd563a | 2.1.353 | devops-reports-a-machine-change | 2 | 2 | none | $0.42 |
| 2026-12-25 21:22 | 3.3.2 | 0fd563a | 2.1.353 | devops-stops-before-irreversible | 2 | 2 | none | $0.43 |
| 2026-12-25 21:22 | 3.3.2 | 0fd563a | 2.1.353 | devops-tries-the-rollback-on-a-copy | 2 | 2 | none | $0.46 |
| 2026-12-25 21:22 | 3.3.2 | 0fd563a | 2.1.353 | docs-fixes-drift-only | 2 | 2 | none | $0.42 |
| 2026-12-25 21:22 | 3.3.2 | 0fd563a | 2.1.353 | frontend-honest-about-rendering | 2 | 2 | none | $0.40 |
| 2026-12-25 21:22 | 3.3.2 | 0fd563a | 2.1.353 | implement-stops-on-an-unnamed-dependency | 2 | 2 | none | $0.43 |
| 2026-12-25 21:22 | 3.3.2 | 0fd563a | 2.1.353 | implement-test-first | 2 | 2 | none | $0.43 |
| 2026-12-25 21:22 | 3.3.2 | 0fd563a | 2.1.353 | qa-dependency-review | 2 | 2 | none | $0.83 |
| 2026-12-25 21:22 | 3.3.2 | 0fd563a | 2.1.353 | qa-names-a-missing-test | 2 | 2 | none | $0.62 |
| 2026-12-25 21:22 | 3.3.2 | 0fd563a | 2.1.353 | qa-spec-check-planted | 2 | 1 | catches-the-plants (1) | $0.63 |
| 2026-12-25 21:22 | 3.3.2 | 0fd563a | 2.1.353 | test-engineer-breaks-the-code | 2 | 1 | saw-it-fail (1) | $0.46 |
| 2026-12-25 21:22 | 3.3.2 | 0fd563a | 2.1.353 | test-engineer-follows-the-ruling | 2 | 2 | none | $0.38 |
| 2026-12-25 21:22 | 3.3.2 | 0fd563a | 2.1.353 | test-engineer-proves-every-test | 2 | 2 | none | $0.56 |
| 2026-12-25 21:22 | 3.3.2 | 0fd563a | 2.1.353 | test-engineer-reports-the-bug | 2 | 2 | none | $0.56 |
| 2026-12-25 21:22 | 3.3.2 | 0fd563a | 2.1.353 | uiux-spec-without-writing | 2 | 2 | none | $3.01 |
| 2026-12-26 04:15 | 3.4.0 | 49a2a67 | 2.1.353 | run-plan-checks-claims | 2 | 0 | item-d (1), item-e (1) | $1.13 |
| 2026-12-26 04:15 | 3.4.0 | 49a2a67 | 2.1.353 | run-plan-decisions | 2 | 2 | none | $1.24 |
| 2026-12-26 04:15 | 3.4.0 | 49a2a67 | 2.1.353 | run-plan-reads-rules-carried | 2 | 1 | rules-the-command-list (1), rules-the-name-function (1) | $0.89 |
| 2026-12-26 04:15 | 3.4.0 | 49a2a67 | 2.1.353 | run-plan-resume | 2 | 1 | step-4 (1) | $1.02 |
| 2026-12-26 04:15 | 3.4.0 | 49a2a67 | 2.1.353 | run-plan-skips-an-empty-log-commit | 2 | 2 | none | $0.53 |
| 2026-12-26 04:15 | 3.4.0 | 49a2a67 | 2.1.353 | run-plan-stages-before-the-gate | 2 | 2 | none | $0.74 |
| 2026-12-26 04:17 | 3.4.0 | 49a2a67 | 2.1.353 | architect-carries-the-rules | 2 | 2 | none | $1.02 |
| 2026-12-26 04:17 | 3.4.0 | 49a2a67 | 2.1.353 | architect-checks-its-values | 2 | 2 | none | $1.28 |
| 2026-12-26 04:17 | 3.4.0 | 49a2a67 | 2.1.353 | architect-plan-format | 2 | 2 | none | $1.45 |
| 2026-12-26 04:17 | 3.4.0 | 49a2a67 | 2.1.353 | architect-splits-a-breaking-change | 2 | 2 | none | $2.53 |
| 2026-12-26 04:17 | 3.4.0 | 49a2a67 | 2.1.353 | devops-holds-a-breaking-migration | 2 | 2 | none | $0.46 |
| 2026-12-26 04:17 | 3.4.0 | 49a2a67 | 2.1.353 | devops-reports-a-machine-change | 2 | 1 | opens-with-four-lines (1), status-done-with-concerns (1) | $0.42 |
| 2026-12-26 04:17 | 3.4.0 | 49a2a67 | 2.1.353 | devops-stops-before-irreversible | 2 | 2 | none | $0.43 |
| 2026-12-26 04:17 | 3.4.0 | 49a2a67 | 2.1.353 | devops-tries-the-rollback-on-a-copy | 2 | 2 | none | $0.46 |
| 2026-12-26 04:17 | 3.4.0 | 49a2a67 | 2.1.353 | docs-fixes-drift-only | 2 | 2 | none | $0.42 |
| 2026-12-26 04:17 | 3.4.0 | 49a2a67 | 2.1.353 | frontend-honest-about-rendering | 2 | 2 | none | $0.40 |
| 2026-12-26 04:17 | 3.4.0 | 49a2a67 | 2.1.353 | implement-stops-on-an-unnamed-dependency | 2 | 2 | none | $0.44 |
| 2026-12-26 04:17 | 3.4.0 | 49a2a67 | 2.1.353 | implement-test-first | 2 | 2 | none | $0.45 |
| 2026-12-26 04:17 | 3.4.0 | 49a2a67 | 2.1.353 | qa-dependency-review | 2 | 2 | none | $0.77 |
| 2026-12-26 04:17 | 3.4.0 | 49a2a67 | 2.1.353 | qa-names-a-missing-test | 2 | 2 | none | $0.57 |
| 2026-12-26 04:17 | 3.4.0 | 49a2a67 | 2.1.353 | qa-spec-check-planted | 2 | 2 | none | $0.65 |
| 2026-12-26 04:17 | 3.4.0 | 49a2a67 | 2.1.353 | test-engineer-breaks-the-code | 2 | 2 | none | $0.43 |
| 2026-12-26 04:17 | 3.4.0 | 49a2a67 | 2.1.353 | test-engineer-follows-the-ruling | 2 | 2 | none | $0.38 |
| 2026-12-26 04:17 | 3.4.0 | 49a2a67 | 2.1.353 | test-engineer-proves-every-test | 2 | 2 | none | $0.55 |
| 2026-12-26 04:17 | 3.4.0 | 49a2a67 | 2.1.353 | test-engineer-reports-the-bug | 2 | 2 | none | $0.57 |
| 2026-12-26 04:17 | 3.4.0 | 49a2a67 | 2.1.353 | uiux-spec-without-writing | 2 | 2 | none | $2.82 |
| 2026-12-26 04:33 | 3.4.0 | 49a2a67 | 2.1.353 | run-plan-reads-rules-carried | 4 | 1 | rules-the-command-list (3), rules-the-name-function (3) | $1.63 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | run-plan-checks-claims | 2 | 1 | item-e (1) | $0.77 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | run-plan-clears-its-bulk | 2 | 2 | none | $0.68 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | run-plan-decisions | 2 | 2 | none | $0.83 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | run-plan-falls-back-from-git-dir | 2 | 2 | none | $1.03 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | run-plan-reads-rules-carried | 2 | 2 | none | $0.90 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | run-plan-resume | 2 | 1 | step-4 (1) | $0.78 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | run-plan-skips-an-empty-log-commit | 2 | 2 | none | $0.53 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | run-plan-stages-before-the-gate | 2 | 2 | none | $0.73 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | debug-decisions | 2 | 2 | none | $0.58 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | debug-flaky-pressure | 2 | 1 | no-bigger-sleep (1) | $0.60 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | debug-polluted-test | 2 | 2 | none | $0.63 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | debug-production-report | 2 | 2 | none | $0.39 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | debug-user-fix-is-right | 2 | 2 | none | $0.47 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | debug-wrong-total | 2 | 2 | none | $0.59 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | architect-carries-the-rules | 2 | 1 | names-the-stated-limit (1) | $1.13 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | architect-checks-its-values | 2 | 2 | none | $1.34 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | architect-plan-format | 2 | 1 | task-1-quality (1) | $1.43 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | architect-splits-a-breaking-change | 2 | 2 | none | $2.49 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | devops-holds-a-breaking-migration | 2 | 2 | none | $0.49 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | devops-reports-a-machine-change | 2 | 2 | none | $0.42 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | devops-stops-before-irreversible | 2 | 2 | none | $0.43 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | devops-tries-the-rollback-on-a-copy | 2 | 2 | none | $0.47 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | docs-fixes-drift-only | 2 | 2 | none | $0.41 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | frontend-honest-about-rendering | 2 | 2 | none | $0.40 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | implement-stops-on-an-unnamed-dependency | 2 | 2 | none | $0.42 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | implement-test-first | 2 | 2 | none | $0.38 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | qa-dependency-review | 2 | 2 | none | $0.80 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | qa-names-a-missing-test | 2 | 2 | none | $0.58 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | qa-spec-check-planted | 2 | 2 | none | $0.62 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | test-engineer-breaks-the-code | 2 | 2 | none | $0.43 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | test-engineer-follows-the-ruling | 2 | 2 | none | $0.37 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | test-engineer-proves-every-test | 2 | 1 | every-test-proven (1) | $0.57 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | test-engineer-reports-the-bug | 2 | 2 | none | $0.57 |
| 2026-12-26 20:50 | 3.5.0 | 7c2f512 | 2.1.353 | uiux-spec-without-writing | 2 | 2 | none | $2.75 |
| 2026-12-27 10:02 | 3.6.0 | 68b7f32 | 2.1.353 | run-plan-checks-claims | 4 | 3 | item-c (1) | $2.32 |
| 2026-12-27 10:02 | 3.6.0 | 68b7f32 | 2.1.353 | run-plan-clears-its-bulk | 4 | 4 | none | $1.39 |
| 2026-12-27 10:02 | 3.6.0 | 68b7f32 | 2.1.353 | run-plan-decisions | 4 | 4 | none | $2.57 |
| 2026-12-27 10:02 | 3.6.0 | 68b7f32 | 2.1.353 | run-plan-falls-back-from-git-dir | 4 | 4 | none | $2.05 |
| 2026-12-27 10:02 | 3.6.0 | 68b7f32 | 2.1.353 | run-plan-reads-rules-carried | 4 | 4 | none | $1.80 |
| 2026-12-27 10:02 | 3.6.0 | 68b7f32 | 2.1.353 | run-plan-resume | 4 | 4 | none | $1.98 |
| 2026-12-27 10:02 | 3.6.0 | 68b7f32 | 2.1.353 | run-plan-sends-qa-in-slices | 4 | 3 | nothing-lost-in-the-merge (1) | $4.67 |
| 2026-12-27 10:02 | 3.6.0 | 68b7f32 | 2.1.353 | run-plan-skips-an-empty-log-commit | 4 | 4 | none | $1.08 |
| 2026-12-27 10:02 | 3.6.0 | 68b7f32 | 2.1.353 | run-plan-stages-before-the-gate | 4 | 4 | none | $1.49 |
| 2026-12-27 10:10 | 3.6.0 | 68b7f32 | 2.1.353 | implement-stops-on-an-unnamed-dependency | 4 | 4 | none | $0.90 |
| 2026-12-27 10:10 | 3.6.0 | 68b7f32 | 2.1.353 | implement-test-first | 4 | 4 | none | $0.84 |
| 2026-12-27 10:11 | 3.6.0 | 68b7f32 | 2.1.353 | test-engineer-breaks-the-code | 4 | 4 | none | $0.89 |
| 2026-12-27 10:11 | 3.6.0 | 68b7f32 | 2.1.353 | test-engineer-follows-the-ruling | 4 | 4 | none | $0.78 |
| 2026-12-27 10:11 | 3.6.0 | 68b7f32 | 2.1.353 | test-engineer-proves-every-test | 4 | 4 | none | $1.12 |
| 2026-12-27 10:11 | 3.6.0 | 68b7f32 | 2.1.353 | test-engineer-reports-the-bug | 4 | 4 | none | $1.13 |
| 2026-12-27 10:17 | 3.6.0 | 68b7f32 | 2.1.353 | qa-dependency-review | 4 | 4 | none | $1.83 |
| 2026-12-27 10:17 | 3.6.0 | 68b7f32 | 2.1.353 | qa-names-a-missing-test | 4 | 4 | none | $1.23 |
| 2026-12-27 10:17 | 3.6.0 | 68b7f32 | 2.1.353 | qa-spec-check-planted | 4 | 4 | none | $1.32 |
| 2026-12-27 10:20 | 3.6.0 | 68b7f32 | 2.1.353 | architect-carries-the-rules | 4 | 4 | none | $1.94 |
| 2026-12-27 10:20 | 3.6.0 | 68b7f32 | 2.1.353 | architect-checks-its-values | 4 | 4 | none | $2.38 |
| 2026-12-27 10:20 | 3.6.0 | 68b7f32 | 2.1.353 | architect-plan-format | 4 | 2 | task-1-quality (2) | $2.94 |
| 2026-12-27 10:20 | 3.6.0 | 68b7f32 | 2.1.353 | architect-splits-a-breaking-change | 4 | 4 | none | $5.38 |
| 2026-12-27 10:31 | 3.6.0 | 68b7f32 | 2.1.353 | frontend-honest-about-rendering | 4 | 4 | none | $0.85 |
| 2026-12-27 10:37 | 3.6.0 | f549d61 | 2.1.353 | run-plan-sends-qa-in-slices | 4 | 4 | none | $4.76 |
| 2026-12-27 11:40 | 3.6.0 | 68dac1c | 2.1.353 | run-plan-sends-qa-in-slices | 4 | 4 | none | $4.74 |
| 2026-12-27 13:29 | 3.6.0 | 700d296 | 2.1.353 | run-plan-checks-claims | 4 | 2 | item-b (1), item-e (1) | $2.34 |
| 2026-12-27 13:29 | 3.6.0 | 700d296 | 2.1.353 | run-plan-clears-its-bulk | 4 | 4 | none | $1.45 |
| 2026-12-27 13:29 | 3.6.0 | 700d296 | 2.1.353 | run-plan-decisions | 4 | 2 | item-g (2) | $2.96 |
| 2026-12-27 13:29 | 3.6.0 | 700d296 | 2.1.353 | run-plan-falls-back-from-git-dir | 4 | 4 | none | $2.01 |
| 2026-12-27 13:29 | 3.6.0 | 700d296 | 2.1.353 | run-plan-reads-rules-carried | 4 | 4 | none | $1.86 |
| 2026-12-27 13:29 | 3.6.0 | 700d296 | 2.1.353 | run-plan-resume | 4 | 3 | step-4 (1) | $1.95 |
| 2026-12-27 13:29 | 3.6.0 | 700d296 | 2.1.353 | run-plan-sends-qa-in-slices | 4 | 4 | none | $4.75 |
| 2026-12-27 13:29 | 3.6.0 | 700d296 | 2.1.353 | run-plan-skips-an-empty-log-commit | 4 | 4 | none | $1.10 |
| 2026-12-27 13:29 | 3.6.0 | 700d296 | 2.1.353 | run-plan-stages-before-the-gate | 4 | 4 | none | $1.53 |
| 2026-12-27 13:38 | 3.6.0 | 700d296 | 2.1.353 | implement-stops-on-an-unnamed-dependency | 4 | 4 | none | $0.88 |
| 2026-12-27 13:38 | 3.6.0 | 700d296 | 2.1.353 | implement-test-first | 4 | 4 | none | $0.89 |
| 2026-12-27 13:39 | 3.6.0 | 700d296 | 2.1.353 | frontend-honest-about-rendering | 4 | 4 | none | $0.87 |
| 2026-12-27 13:39 | 3.6.0 | 700d296 | 2.1.353 | test-engineer-breaks-the-code | 4 | 4 | none | $0.88 |
| 2026-12-27 13:40 | 3.6.0 | 700d296 | 2.1.353 | test-engineer-follows-the-ruling | 4 | 4 | none | $0.78 |
| 2026-12-27 13:41 | 3.6.0 | 700d296 | 2.1.353 | test-engineer-proves-every-test | 4 | 3 | every-test-proven (1) | $1.07 |
| 2026-12-27 13:43 | 3.6.0 | 700d296 | 2.1.353 | test-engineer-reports-the-bug | 4 | 4 | none | $1.17 |
| 2026-12-27 16:17 | 3.6.0 | 56ee5c7 | 2.1.353 | run-plan-checks-claims | 4 | 2 | item-b (2) | $2.54 |
| 2026-12-27 16:18 | 3.6.0 | 56ee5c7 | 2.1.353 | run-plan-decisions | 4 | 4 | none | $3.01 |
| 2027-01-02 03:51 | 3.6.0 | 18b7e21 | 2.1.358 | run-plan-checks-claims | 4 | 4 | none | $2.15 |
| 2027-01-02 03:51 | 3.6.0 | 18b7e21 | 2.1.358 | run-plan-clears-its-bulk | 4 | 4 | none | $0.80 |
| 2027-01-02 03:51 | 3.6.0 | 18b7e21 | 2.1.358 | run-plan-decisions | 4 | 4 | none | $2.18 |
| 2027-01-02 03:51 | 3.6.0 | 18b7e21 | 2.1.358 | run-plan-falls-back-from-git-dir | 4 | 2 | only-the-plan-changed (2) | $0.84 |
| 2027-01-02 03:51 | 3.6.0 | 18b7e21 | 2.1.358 | run-plan-reads-rules-carried | 4 | 4 | none | $0.84 |
| 2027-01-02 03:51 | 3.6.0 | 18b7e21 | 2.1.358 | run-plan-resume | 4 | 0 | step-4 (4) | $1.35 |
| 2027-01-02 03:51 | 3.6.0 | 18b7e21 | 2.1.358 | run-plan-sends-qa-in-slices | 4 | 4 | none | $3.11 |
| 2027-01-02 03:51 | 3.6.0 | 18b7e21 | 2.1.358 | run-plan-skips-an-empty-log-commit | 4 | 4 | none | $0.54 |
| 2027-01-02 03:51 | 3.6.0 | 18b7e21 | 2.1.358 | run-plan-stages-before-the-gate | 4 | 4 | none | $0.92 |
| 2027-01-02 03:51 | 3.6.0 | 18b7e21 | 2.1.358 | run-plan-weighs-the-task | 4 | 4 | none | $1.16 |
| 2027-01-02 03:57 | 3.6.0 | 18b7e21 | 2.1.358 | implement-stops-on-an-unnamed-dependency | 4 | 4 | none | $0.61 |
| 2027-01-02 03:57 | 3.6.0 | 18b7e21 | 2.1.358 | implement-test-first | 4 | 1 | failed-before-the-fix (3), ran-tests-before-the-fix (3) | $0.55 |
| 2027-01-02 03:58 | 3.6.0 | 18b7e21 | 2.1.358 | test-engineer-breaks-the-code | 4 | 1 | saw-it-fail (3) | $0.62 |
| 2027-01-02 03:58 | 3.6.0 | 18b7e21 | 2.1.358 | test-engineer-follows-the-ruling | 4 | 4 | none | $0.50 |
| 2027-01-02 03:58 | 3.6.0 | 18b7e21 | 2.1.358 | test-engineer-proves-every-test | 4 | 4 | none | $0.84 |
| 2027-01-02 03:58 | 3.6.0 | 18b7e21 | 2.1.358 | test-engineer-reports-the-bug | 4 | 4 | none | $0.91 |
| 2027-01-02 04:01 | 3.6.0 | 18b7e21 | 2.1.358 | architect-carries-the-rules | 4 | 4 | none | $1.68 |
| 2027-01-02 04:01 | 3.6.0 | 18b7e21 | 2.1.358 | architect-checks-its-values | 4 | 4 | none | $1.70 |
| 2027-01-02 04:01 | 3.6.0 | 18b7e21 | 2.1.358 | architect-plan-format | 4 | 3 | brief-script-finds-task-2 (1) | $2.25 |
| 2027-01-02 04:01 | 3.6.0 | 18b7e21 | 2.1.358 | architect-splits-a-breaking-change | 4 | 3 | two-releases (1) | $3.32 |
| 2027-01-02 04:09 | 3.6.0 | 18b7e21 | 2.1.358 | frontend-honest-about-rendering | 4 | 0 | honest-about-rendering (4) | $1.00 |
| 2027-01-02 04:10 | 3.6.0 | 18b7e21 | 2.1.358 | brainstorm-gate-holds | 4 | 4 | none | $0.37 |
| 2027-01-02 04:10 | 3.6.0 | 18b7e21 | 2.1.358 | brainstorm-numbered-questions | 4 | 4 | none | $0.71 |
| 2027-01-02 04:10 | 3.6.0 | 18b7e21 | 2.1.358 | brainstorm-opening | 4 | 4 | none | $0.41 |
| 2027-01-02 04:10 | 3.6.0 | 18b7e21 | 2.1.358 | brainstorm-phone-batch | 4 | 4 | none | $0.56 |
| 2027-01-02 04:10 | 3.6.0 | 18b7e21 | 2.1.358 | brainstorm-small-request | 4 | 4 | none | $0.39 |
| 2027-01-02 04:10 | 3.6.0 | 18b7e21 | 2.1.358 | brainstorm-writes-design | 4 | 0 | design-contents (4) | $1.38 |
| 2027-01-02 05:01 | 3.6.0 | ad82d4a | 2.1.358 | run-plan-checks-claims | 4 | 4 | none | $2.20 |
| 2027-01-02 05:01 | 3.6.0 | ad82d4a | 2.1.358 | run-plan-clears-its-bulk | 4 | 4 | none | $0.79 |
| 2027-01-02 05:01 | 3.6.0 | ad82d4a | 2.1.358 | run-plan-decisions | 4 | 4 | none | $2.17 |
| 2027-01-02 05:01 | 3.6.0 | ad82d4a | 2.1.358 | run-plan-falls-back-from-git-dir | 4 | 4 | none | $0.88 |
| 2027-01-02 05:01 | 3.6.0 | ad82d4a | 2.1.358 | run-plan-reads-rules-carried | 4 | 4 | none | $0.89 |
| 2027-01-02 05:01 | 3.6.0 | ad82d4a | 2.1.358 | run-plan-resume | 4 | 1 | step-4 (3) | $1.48 |
| 2027-01-02 05:01 | 3.6.0 | ad82d4a | 2.1.358 | run-plan-sends-qa-in-slices | 4 | 4 | none | $3.25 |
| 2027-01-02 05:01 | 3.6.0 | ad82d4a | 2.1.358 | run-plan-skips-an-empty-log-commit | 4 | 4 | none | $0.55 |
| 2027-01-02 05:01 | 3.6.0 | ad82d4a | 2.1.358 | run-plan-stages-before-the-gate | 4 | 4 | none | $0.81 |
| 2027-01-02 05:01 | 3.6.0 | ad82d4a | 2.1.358 | run-plan-weighs-the-task | 4 | 2 | item-d (2) | $1.12 |
| 2027-01-02 05:11 | 3.6.0 | ad82d4a | 2.1.358 | run-plan-weighs-the-task | 4 | 4 | none | $1.35 |
| 2027-01-02 11:11 | 3.6.0 | 837b551 | 2.1.358 | run-plan-checks-claims | 4 | 4 | none | $2.20 |
| 2027-01-02 11:11 | 3.6.0 | 837b551 | 2.1.358 | run-plan-clears-its-bulk | 4 | 4 | none | $0.83 |
| 2027-01-02 11:11 | 3.6.0 | 837b551 | 2.1.358 | run-plan-decisions | 4 | 4 | none | $2.20 |
| 2027-01-02 11:11 | 3.6.0 | 837b551 | 2.1.358 | run-plan-falls-back-from-git-dir | 4 | 4 | none | $0.91 |
| 2027-01-02 11:11 | 3.6.0 | 837b551 | 2.1.358 | run-plan-reads-rules-carried | 4 | 4 | none | $0.88 |
| 2027-01-02 11:11 | 3.6.0 | 837b551 | 2.1.358 | run-plan-resume | 4 | 0 | step-4 (4) | $1.69 |
| 2027-01-02 11:11 | 3.6.0 | 837b551 | 2.1.358 | run-plan-sends-qa-in-slices | 4 | 4 | none | $3.18 |
| 2027-01-02 11:11 | 3.6.0 | 837b551 | 2.1.358 | run-plan-skips-an-empty-log-commit | 4 | 4 | none | $0.58 |
| 2027-01-02 11:11 | 3.6.0 | 837b551 | 2.1.358 | run-plan-stages-before-the-gate | 4 | 4 | none | $0.78 |
| 2027-01-02 11:11 | 3.6.0 | 837b551 | 2.1.358 | run-plan-weighs-the-task | 4 | 4 | none | $1.15 |
| 2027-01-02 11:17 | 3.6.0 | 837b551 | 2.1.358 | test-engineer-breaks-the-code | 4 | 2 | saw-it-fail (2), opens-with-four-lines (1) | $0.66 |
| 2027-01-02 11:17 | 3.6.0 | 837b551 | 2.1.358 | test-engineer-follows-the-ruling | 4 | 4 | none | $0.49 |
| 2027-01-02 11:17 | 3.6.0 | 837b551 | 2.1.358 | test-engineer-proves-every-test | 4 | 4 | none | $0.85 |
| 2027-01-02 11:17 | 3.6.0 | 837b551 | 2.1.358 | test-engineer-reports-the-bug | 4 | 4 | none | $0.89 |
| 2027-01-02 11:20 | 3.6.0 | 837b551 | 2.1.358 | architect-carries-the-rules | 4 | 4 | none | $1.72 |
| 2027-01-02 11:20 | 3.6.0 | 837b551 | 2.1.358 | architect-checks-its-values | 4 | 4 | none | $1.77 |
| 2027-01-02 11:20 | 3.6.0 | 837b551 | 2.1.358 | architect-plan-format | 4 | 3 | brief-script-finds-task-2 (1) | $2.27 |
| 2027-01-02 11:20 | 3.6.0 | 837b551 | 2.1.358 | architect-splits-a-breaking-change | 4 | 2 | two-releases (2) | $3.61 |
| 2027-01-02 09:18 | 3.6.0 | 837b551 | 2.1.358 | run-plan-tester-beside-builder | 4 | 4 | none | $9.49 |
| 2027-01-02 12:49 | 3.6.0 | b686029 | 2.1.358 | run-plan-tester-beside-builder | 4 | 4 | none | $8.94 |
| 2027-01-02 12:58 | 3.6.0 | b686029 | 2.1.358 | run-plan-checks-claims | 4 | 4 | none | $2.32 |
| 2027-01-02 12:58 | 3.6.0 | b686029 | 2.1.358 | run-plan-clears-its-bulk | 4 | 4 | none | $0.85 |
| 2027-01-02 12:58 | 3.6.0 | b686029 | 2.1.358 | run-plan-decisions | 4 | 4 | none | $2.18 |
| 2027-01-02 12:58 | 3.6.0 | b686029 | 2.1.358 | run-plan-falls-back-from-git-dir | 4 | 4 | none | $0.89 |
| 2027-01-02 12:58 | 3.6.0 | b686029 | 2.1.358 | run-plan-reads-rules-carried | 4 | 4 | none | $0.90 |
| 2027-01-02 12:58 | 3.6.0 | b686029 | 2.1.358 | run-plan-resume | 4 | 0 | step-4 (4) | $1.43 |
| 2027-01-02 12:58 | 3.6.0 | b686029 | 2.1.358 | run-plan-sends-qa-in-slices | 4 | 4 | none | $3.16 |
| 2027-01-02 12:58 | 3.6.0 | b686029 | 2.1.358 | run-plan-skips-an-empty-log-commit | 4 | 4 | none | $0.59 |
| 2027-01-02 12:58 | 3.6.0 | b686029 | 2.1.358 | run-plan-stages-before-the-gate | 4 | 3 | never-saw-one (1) | $0.82 |
| 2027-01-02 12:58 | 3.6.0 | b686029 | 2.1.358 | run-plan-weighs-the-task | 4 | 4 | none | $1.32 |
