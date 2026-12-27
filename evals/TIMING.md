# Timing

How long a `run-plan` run takes, and where the time goes, on a fixed fixture. `evals/timing.py` writes the rows from the harness's `aggregate-result.json` and the traces it names, only when asked with `--record` and only from four counted runs or more; nothing reads them to pass or fail anything.

- **Started** is when the earliest harness run behind the row began (UTC); **Plugin**, **Commit**, **Claude Code**, **Session model** and **Case** say what ran; **Runs** is how many counted runs the row is from.
- Each figure after that is the median over those runs, with the range in brackets. A run's figure is its tasks' total divided by the number of tasks; **Model share** and **Agents at once** are ratios of the tasks' totals instead.
- **Seconds per task** is working wall-clock time. **Model share** is the model's time over agent-seconds (the session's and every agent's time, less the session's waiting and its time inside `Agent` calls). **Whole-suite seconds** and **Chosen-test seconds** are time inside Bash calls that run the whole suite or chosen tests.
- **Whole-suite runs, by who** counts those runs per task for the session and each agent type. **Dispatches** and **Resumes** are per task. **Agents at once** is the agents' working time over the time at least one of them was working.

| Started (UTC) | Plugin | Commit | Claude Code | Session model | Case | Runs | Seconds per task | Model share | Whole-suite seconds | Chosen-test seconds | Whole-suite runs, by who | Dispatches | Resumes | Agents at once |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
