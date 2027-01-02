# Timing

How long a `run-plan` run takes, and where the time goes, on a fixed fixture. `evals/timing.py` writes the rows from the harness's `aggregate-result.json` and the traces it names, only when asked with `--record` and only from four counted runs or more; nothing reads them to pass or fail anything.

- **Started** is when the earliest harness run behind the row began (UTC); **Plugin**, **Commit**, **Claude Code**, **Session model** and **Case** say what ran; **Runs** is how many counted runs the row is from.
- Each figure after that is the median over those runs, with the range in brackets. A run's figure is its tasks' total divided by the number of tasks; **Model share** and **Agents at once** are ratios of the tasks' totals instead.
- **Seconds per task** is working wall-clock time. **Model share** is the model's time over agent-seconds (the session's and every agent's time, less the session's waiting and its time inside `Agent` calls). **Whole-suite seconds** and **Chosen-test seconds** are time inside Bash calls that run the whole suite or chosen tests.
- **Whole-suite runs, by who** counts those runs per task for the session and each agent type. **Dispatches** and **Resumes** are per task. **Agents at once** is the agents' working time over the time at least one of them was working.

| Started (UTC) | Plugin | Commit | Claude Code | Session model | Case | Runs | Seconds per task | Model share | Whole-suite seconds | Chosen-test seconds | Whole-suite runs, by who | Dispatches | Resumes | Agents at once |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12-27 03:29 | 3.6.0 | f36fb9e | 2.1.353 | claude-opus-5-5 | run-plan-slow-gate | 4 | 330 (322.7 to 350.8) | 41% (39% to 43%) | 125.6 (115.5 to 137.8) | 47.1 (42.8 to 54.5) | session 1 (1 to 1); implement 1.8 (1.7 to 2); qa 0 (0 to 0); test-engineer 0.7 (0.7 to 1) | 3 (3 to 3.3) | 0 (0 to 0) | 1.00 (1.00 to 1.00) |
| 2026-12-27 08:45 | 3.6.0 | 68b7f32 | 2.1.353 | claude-opus-5-5 | run-plan-slow-gate | 4 | 351.3 (287.6 to 386.9) | 39% (37% to 41%) | 148.8 (115 to 160.6) | 31.5 (22.9 to 77.9) | session 1 (1 to 1.3); implement 1 (1 to 1.3); qa 0 (0 to 0); test-engineer 1.3 (1 to 2) | 3 (3 to 3) | 0 (0 to 0) | 1.00 (1.00 to 1.00) |
| 2026-12-27 11:48 | 3.6.0 | 68dac1c | 2.1.353 | claude-opus-5-5 | run-plan-slow-gate | 4 | 321.1 (295.4 to 350.6) | 41% (38% to 48%) | 115.3 (109.9 to 161.6) | 40.9 (36.6 to 72.1) | session 1 (1 to 1); implement 1 (1 to 1); qa 0 (0 to 0); test-engineer 1 (1 to 1.7) | 3 (3 to 3.3) | 0 (0 to 0) | 1.00 (1.00 to 1.00) |
| 2027-01-02 02:07 | 3.6.0 | ffbd8db | 2.1.358 | claude-opus-5-5 | run-plan-slow-gate | 4 | 260 (241.9 to 268.1) | 50% (48% to 53%) | 122.5 (122 to 133.1) | 0.7 (0.4 to 0.8) | session 1 (1 to 1); implement 1 (1 to 1); qa 1 (1 to 1); test-engineer 1 (1 to 1.3) | 3 (3 to 3.3) | 0 (0 to 0) | 1.00 (1.00 to 1.00) |
| 2027-01-02 02:20 | 3.6.0 | 18b7e21 | 2.1.358 | claude-opus-5-5 | run-plan-slow-gate | 4 | 199.4 (193.9 to 203.9) | 67% (66% to 67%) | 45.8 (30.3 to 50.7) | 18.2 (1.6 to 23.4) | session 0 (0 to 0); implement 1 (1 to 1); qa 0 (0 to 0); test-engineer 0.5 (0 to 0.7) | 3 (3 to 3) | 0 (0 to 0) | 1.00 (1.00 to 1.00) |
