#!/usr/bin/env python3
"""Say how long a run-plan run took and where the time went, from the harness's kept traces.

    python3 evals/timing.py --gate CMD [--gate CMD ...] --test CMD [--test CMD ...] --tasks N
                            [--show-commands] [--record --commit SHA [--timings PATH]] RUN [RUN ...]

RUN is a trace.jsonl (any .jsonl named here), an aggregate-result.json, or a folder holding one. --gate is a spelling of
the command that runs the whole suite; --test is the start of a command that runs chosen tests. A refusal prints
"CAN'T TIME: <what>: <why>" and exits 2 with nothing written.

Limits:
- A loop, or a shell function called many times, counts as one test run, though all its time is counted.
- Tests started from a script file, shell or Python, from inline Python, or from a heredoc fed to a shell, aren't seen.
- A per-agent order line records "edit" only for Write and Edit calls. A file written through Bash (a heredoc, a Python
  one-liner) isn't one, so the line can't show whether a whole-suite run came before an agent's first written test.
  Read that by hand.
- Only a Bash call's run_in_background marks a background test run. A command ended with & counts as a foreground run.
- Tasks are told apart by their commits, which holds only for tasks run one after another.
- A call with no result adds no time of its own.
- The run-plan helper is seen only when Python is given a path that ends /foundry_run.py as its first argument, written
  out in the command. Its `gate` counts as a whole-suite run, `--read` with no receipt included, unless the call's
  output has a `gate exit=<n> (receipt, ...)` line, and then no helper `gate` in that call counts. Its
  `break-run --run` counts as a chosen-test run, whatever the command it is given.
- A test run made in a copy of the tree counts like one in the main tree: the script goes by the command, not the folder.
- An agent's stretch of work ends at its task_notification when that is later than its last event: a trace holds no
  event for the writing of an agent's final report.

It runs nothing, uses no network, and opens only the files named on its command line and each tracePath.
"""

import argparse
import json
import os
import re
import stat
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scorecard import (COMMIT_RE, PLUGIN, RESULT_NAME, Refused, cell, split_row, started_text,  # noqa: E402
                       write_atomic)

HEADER = ("| Started (UTC) | Plugin | Commit | Claude Code | Session model | Case | Runs | Seconds per task | Model share "
          "| Whole-suite seconds | Chosen-test seconds | Whole-suite runs, by who | Dispatches | Resumes | Agents at once |")
MIN_RECORDED = 4
AGENT_NAME = re.compile(r"[A-Za-z0-9:._-]{1,80}")
DROPPED = {"-q", "-v", "-b", "-f", "-B", "--quiet", "--verbose", "--buffer", "--failfast"}
PYTHON = re.compile(r"python(\d+(\.\d+)*)?")
EVENTS_WITH_TIME = ("assistant", "user")
IGNORED = ("task_progress", "tool_progress", "rate_limit_event")
# The line the helper's `gate` ends with when it read a receipt and ran nothing.
RECEIPT = re.compile(r"(?m)^gate exit=[0-9]+ \(receipt, [^)\n]*\)[ \t\r]*$")
# When calls overlap, the time goes to the first of these that covers it. "neither" is the session inside an Agent call.
PRIORITY = ("whole", "chosen", "other", "neither")


HEREDOC = re.compile(r"<<(-?)[ \t]*(?:'([^'\n]*)'|\"([^\"\n]*)\"|\\?([^\s;&|<>()'\"]+))")
ENV_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\+?=")
KEYWORDS = {"if", "then", "elif", "else", "while", "until", "do", "!", "{", "}", "time", "env", "command", "exec", "nohup"}
SHELLS = {"sh", "bash", "zsh"}


def commands_run(text):
    """The simple commands a shell line runs, each a list of words. Text a command only carries (a heredoc's body, a
    quoted argument, a comment) is never one."""
    found = []
    parse(text, 0, "", found)
    return found


def parse(text, i, closer, found, pending=None):
    """Read commands from text[i:] up to an unquoted closer; add them to found; return the index after the closer. A
    heredoc still waiting for its body at a ")" is handed to pending; inside (( arithmetic )) there is none to hand."""
    words, word, skip_next, waiting = [], None, False, []

    def end_word():
        nonlocal word, skip_next
        if word is not None:
            if not skip_next:
                words.append(word)
            skip_next = False
        word = None

    def end_command():
        nonlocal words, skip_next
        end_word()
        skip_next = False
        add(words, found)
        words = []

    n = len(text)
    while i < n:
        c = text[i]
        if closer and c == closer:
            end_command()
            if pending is not None and closer == ")":
                pending.extend(waiting)
            return i + 1
        if c == "\\":
            if text[i + 1:i + 2] != "\n":
                word = (word or "") + text[i + 1:i + 2]
            i += 2
        elif text.startswith("$'", i):  # an ANSI-C string: a backslash escapes, the quote included
            word = word or ""
            i += 2
            while i < n and text[i] != "'":
                if text[i] == "\\":
                    i += 1
                word += text[i:i + 1]
                i += 1
            i += 1
        elif c == "'":
            j = text.find("'", i + 1)
            j = n if j < 0 else j
            word = (word or "") + text[i + 1:j]
            i = j + 1
        elif c == '"':
            word = word or ""
            i += 1
            while i < n and text[i] != '"':
                if text[i] == "\\":
                    word += text[i + 1:i + 2]
                    i += 2
                elif text.startswith("$(", i):
                    i = parse(text, i + 2, ")", found, None if text.startswith("$((", i) else waiting)
                elif text[i] == "`":
                    i = parse(text, i + 1, "`", found)
                else:
                    word += text[i]
                    i += 1
            i += 1
        elif text.startswith("$(", i):
            word = word or ""
            i = parse(text, i + 2, ")", found, None if text.startswith("$((", i) else waiting)
        elif c == "`":
            word = word or ""
            i = parse(text, i + 1, "`", found)
        elif c == "(":
            end_command()
            i = parse(text, i + 1, ")", found, None if text.startswith("((", i) else waiting)
        elif c == "#" and word is None:
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text.startswith("<<<", i):
            end_word()
            skip_next = True
            i += 3
        elif c == "<" and HEREDOC.match(text, i):
            m = HEREDOC.match(text, i)
            end_word()
            waiting.append((next(g for g in m.groups()[1:] if g is not None), bool(m.group(1))))
            i = m.end()
        elif c in "<>" or text.startswith("&>", i):
            if word is not None and word.isdigit():
                word = None
            end_word()
            while i < n and text[i] in "<>&|":
                i += 1
            skip_next = True
        elif c == "\n":
            end_command()
            i += 1
            for mark, tabs in waiting:
                while i < n:
                    j = text.find("\n", i)
                    j = n if j < 0 else j
                    line = text[i:j]
                    i = j + 1
                    if (line.lstrip("\t") if tabs else line) == mark:
                        break
            waiting = []
        elif c in ";&|)":
            end_command()
            i += 1
        elif c in " \t":
            end_word()
            i += 1
        else:
            word = (word or "") + c
            i += 1
    end_command()
    return i


def add(words, found):
    """Take off what stands before a command (assignments, keywords, env, timeout), then keep it, or read a shell's -c text."""
    words = list(words)
    while words:
        if words[0] in KEYWORDS or ENV_WORD.match(words[0]):
            words = words[1:]
        elif words[0].rsplit("/", 1)[-1] in ("timeout", "gtimeout"):
            words = words[1:]
            while words and words[0].startswith("-"):
                words = words[2:] if words[0] in ("-k", "-s") else words[1:]
            words = words[1:]
        else:
            break
    if not words:
        return
    if words[0].rsplit("/", 1)[-1] in SHELLS and "-c" in words[1:-1]:
        parse(words[words.index("-c") + 1], 0, "", found)
        return
    found.append(words)


def normalize(words):
    program = words[0].rsplit("/", 1)[-1]
    if PYTHON.fullmatch(program):
        program = "python"
    return [program] + [w for w in words[1:] if w not in DROPPED]


def one_command(value, flag):
    found = commands_run(value)
    if len(found) != 1:
        raise Refused(flag, "%s reads as %d commands, not one" % (quote(value), len(found)))
    return normalize(found[0])


def helper_kind(plain, output):
    """The kind of a normalized command that calls run-plan's helper, or None when it runs no tests."""
    if len(plain) < 3 or plain[0] != "python" or not plain[1].endswith("/foundry_run.py"):
        return None
    if plain[2] == "gate":
        return None if RECEIPT.search(output) else "whole"
    if plain[2] == "break-run" and any(w == "--run" or w.startswith("--run=") for w in plain[3:]):
        return "chosen"
    return None


def classify(commands, gates, tests, output=""):
    """(kind, words) for each command that runs tests, in order; kind is "whole" or "chosen". output is what the call
    printed, which says whether the helper's gate ran or read a receipt."""
    out = []
    for words in commands:
        plain = normalize(words)
        if plain in gates:
            out.append(("whole", words))
        elif any(plain[:len(t)] == t for t in tests):
            out.append(("chosen", words))
        elif helper_kind(plain, output):
            out.append((helper_kind(plain, output), words))
    return out


def quote(text):
    """Text from outside, made safe to print: no control characters, nothing that fails to encode, 160 at most."""
    return json.dumps(str(text))[:160]


# ------------------------------------------------------------------------------------------------- reading the files

def regular_text(path, where):
    """The text of a regular file; a folder, a pipe or a device is refused before it is opened."""
    try:
        if not stat.S_ISREG(os.stat(path).st_mode):
            raise Refused(where, "not a regular file")
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except OSError as err:
        raise Refused(where, "can't read it (%s)" % err.strerror)
    except UnicodeDecodeError:
        raise Refused(where, "not UTF-8 text")


def milliseconds(event):
    value = event.get("timestamp") or event.get("written_at")
    if not isinstance(value, str):
        return None
    try:
        when = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return int(round(when.timestamp() * 1000))


def read_events(path):
    where = quote(path)
    events = []
    for number, line in enumerate(regular_text(path, where).split("\n"), 1):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except ValueError:
            raise Refused(where, "line %d isn't JSON" % number)
        if not isinstance(event, dict):
            raise Refused(where, "line %d isn't a JSON object" % number)
        events.append(event)
    return events


def blocks(event):
    message = event.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(str(b.get("text", "")) for b in content if isinstance(b, dict))
    return ""


# ----------------------------------------------------------------------------------------------------- one trace

class Call:
    def __init__(self, ident, owner, name, data, start):
        self.id, self.owner, self.name, self.data, self.start = ident, owner, name, data, start
        self.end, self.output, self.error = None, "", False
        self.commands, self.tests = [], []
        self.background = bool(data.get("run_in_background"))

    def read(self, gates, tests):
        command = self.data.get("command")
        if self.name == "Bash" and isinstance(command, str):
            self.commands = commands_run(command)
            self.tests = classify(self.commands, gates, tests, self.output)

    @property
    def category(self):
        if self.name in ("Agent", "Task"):
            return "neither" if self.owner is None else "other"
        kinds = [] if self.background else [kind for kind, _ in self.tests]
        return "whole" if "whole" in kinds else "chosen" if "chosen" in kinds else "other"

    def commits(self, task):
        """Whether this is the session's Bash call that committed Task <task>."""
        if self.name != "Bash" or self.owner is not None or self.end is None:
            return False
        if re.search(r"(?m)^\[[^\]\n]* [0-9a-f]{4,40}\] Task %d:" % task, self.output):
            return True
        if self.error or not any(w[0].rsplit("/", 1)[-1] == "git" and "commit" in w for w in self.commands):
            return False
        return re.search(r"(?m)(?:^|[\"'])Task %d:" % task, str(self.data.get("command"))) is not None


class Trace:
    """What one trace.jsonl holds: the calls, and for each owner (None is the session) its timed events."""

    def __init__(self, path, gates, tests):
        self.model, self.version, self.api_ms = None, None, None
        self.calls, self.events, self.notified, self.agent_of, self.types = [], {}, {}, {}, {}
        by_id, parents, notices, times, results = {}, {}, [], [], []
        for event in read_events(path):
            kind, subtype = event.get("type"), event.get("subtype")
            if kind in IGNORED or subtype in IGNORED:
                continue
            if subtype == "init" and self.model is None:
                self.model, self.version = event.get("model"), event.get("claude_code_version")
            if kind == "result" and "duration_api_ms" in event:
                self.api_ms = event["duration_api_ms"]
            if subtype == "task_started" and isinstance(event.get("task_id"), str):
                self.agent_of.setdefault(event.get("tool_use_id"), event["task_id"])
            time = milliseconds(event)
            if time is None:
                continue
            times.append(time)
            if subtype == "task_notification":
                notices.append((time, event))
            if kind not in EVENTS_WITH_TIME:
                continue
            owner = event.get("agent_id") or None
            self.events.setdefault(owner, []).append((time, kind))
            if owner is not None:
                parents.setdefault(owner, []).append(event.get("parent_tool_use_id"))
                self.types.setdefault(owner, event.get("subagent_type"))
            for block in blocks(event):
                if block.get("type") == "tool_use":
                    data = block.get("input")
                    call = Call(block.get("id"), owner, block.get("name"), data if isinstance(data, dict) else {}, time)
                    by_id[call.id] = call
                    self.calls.append(call)
                elif block.get("type") == "tool_result":
                    results.append((time, block))
            extra = event.get("tool_use_result")
            if isinstance(extra, dict) and isinstance(extra.get("agentId"), str):
                for block in blocks(event):
                    self.agent_of.setdefault(block.get("tool_use_id"), extra["agentId"])
        if not times:
            raise Refused(quote(path), "no timed events")
        self.first, self.last = min(times), max(times)
        for time, block in results:  # paired only now: a result can stand before its call in the file
            call = by_id.get(block.get("tool_use_id"))
            if call is not None:
                call.end, call.error = time, bool(block.get("is_error"))
                call.output = text_of(block.get("content"))
        self.calls.sort(key=lambda c: c.start)
        for call in self.calls:
            call.read(gates, tests)
        self.dispatches = [c for c in self.calls if c.name in ("Agent", "Task")]
        dispatched = {c.id for c in self.dispatches}
        for agent, ids in parents.items():
            for ident in ids:
                if ident in dispatched:
                    self.agent_of[ident] = agent
                    break
        for time, event in notices:
            if event.get("task_id") is not None and event["task_id"] in self.events:
                self.notified.setdefault(event["task_id"], []).append(time)
            call = by_id.get(event.get("tool_use_id"))
            if call is not None:
                self.events.setdefault(call.owner, []).append((time, "task_notification"))
        self.resumes = []
        for call in self.calls:
            agent = self.resumed(call)
            if agent is not None:
                self.resumes.append((call, agent))
        self.pieces = []  # (owner, start, end, category)
        self.spans = []  # (agent, start, end)
        self.walk(None, [(self.first, "start")] + self.events.get(None, []) + [(self.last, "end")])
        for agent in [a for a in self.events if a is not None]:
            for segment in self.segments(agent):
                self.spans.append((agent, segment[0][0], segment[-1][0]))
                self.walk(agent, segment)

    def resumed(self, call):
        """The agent a SendMessage call resumes, or None."""
        if call.name != "SendMessage":
            return None
        to = call.data.get("to")
        for dispatch in reversed([d for d in self.dispatches if d.start <= call.start]):
            agent = self.agent_of.get(dispatch.id)
            if to is not None and to in (agent, dispatch.data.get("name")):
                return agent or to
        return None

    def segments(self, agent):
        """The agent's events, cut into one list per stretch of work: one after its dispatch and one after each resume."""
        events = sorted(self.events[agent], key=lambda e: e[0])
        own = [c for c in self.calls if c.owner == agent and c.end is not None]
        # a message sent while the agent is still inside a call doesn't start a new stretch
        cuts = [c.start for c, a in self.resumes if a == agent and not any(o.start < c.start < o.end for o in own)]
        groups = {}
        for event in events:
            groups.setdefault(sum(1 for cut in cuts if event[0] >= cut), []).append(event)
        out = []
        for number in sorted(groups):
            segment = groups[number]
            until = cuts[number] if number < len(cuts) else None
            closing = [t for t in self.notified.get(agent, [])
                       if t > segment[-1][0] and (until is None or t < until)]
            if closing:
                segment = segment + [(min(closing), "assistant")]  # the unrecorded final report is the model's time
            out.append(segment)
        return out

    def walk(self, owner, events):
        """Give each part of one stretch of an owner's time to one category."""
        events = sorted(events, key=lambda e: e[0])
        first, last = events[0][0], events[-1][0]
        calls = [c for c in self.calls if c.owner == owner and c.end is not None and c.end > first and c.start < last]
        ending = {}
        for time, kind in events:
            ending.setdefault(time, kind)
        points = set(ending)
        for c in calls:
            points.update(p for p in (c.start, c.end) if first <= p <= last)
        points = sorted(points)
        for start, end in zip(points, points[1:]):
            covering = {c.category for c in calls if c.start <= start and c.end >= end}
            if covering:
                category = min(covering, key=PRIORITY.index)
            else:
                category = "model" if ending.get(end) == "assistant" else "waiting"
            self.pieces.append((owner, start, end, category))

    def agent_type(self, dispatch):
        return str(dispatch.data.get("subagent_type") or self.types.get(self.agent_of.get(dispatch.id)) or "unknown")

    # ------------------------------------------------------------------------------------------------- figures

    def task_windows(self, tasks):
        """For each task a (start, end) pair, or the words that say why it has none."""
        start = None
        for call in self.calls:
            values = "\n".join(str(v) for v in call.data.values())
            if call.owner is None and re.search(r"task-1-brief\.md|(?<![A-Za-z0-9_])N=1(?![0-9])", values):
                start = call.start
                break
        windows, broken = [], start is None
        for task in range(1, tasks + 1):
            commit = next((c for c in self.calls if c.commits(task)), None)
            if commit is None:
                windows.append("not finished")
                broken = True
            elif broken or commit.end <= start:
                windows.append("not timed: its start isn't known, or the commit came before it")
                broken = True
            else:
                windows.append((start, commit.end))
                start = commit.end
        return windows

    def figures(self, low, high, whole_run):
        def inside(time):
            return low <= time and (time < high or whole_run)

        def overlap(start, end):
            return max(0, min(end, high) - max(start, low))

        seconds = dict.fromkeys(("model", "whole", "chosen", "other", "waiting"), 0)
        agent_ms, session_waiting = 0, 0
        for owner, start, end, category in self.pieces:
            ms = overlap(start, end)
            if owner is None and category == "waiting":
                session_waiting += ms  # outside agent-seconds, so outside every share
            elif category != "neither":
                seconds[category] += ms
                agent_ms += ms
        worked = sum(overlap(start, end) for _, start, end in self.spans)
        busy, reach = 0, low
        for start, end in sorted((s, e) for _, s, e in self.spans):
            start, end = max(start, reach), min(end, high)
            if end > start:
                busy, reach = busy + end - start, end
        calls = [c for c in self.calls if inside(c.start)]
        counted = [kind for c in calls if not c.background for kind, _ in c.tests]
        resumes = [c for c, _ in self.resumes if inside(c.start)]

        def line(label, owner):
            order = []
            for c in calls:
                if c.owner != owner:
                    continue
                if c.name in ("Write", "Edit"):
                    if order[-1:] != ["edit"]:
                        order.append("edit")
                order.extend("background " + kind if c.background else kind for kind, _ in c.tests)
            return (label, order.count("whole"), order)

        who = [line("session", None)]
        listed = set()
        for dispatch in self.dispatches:
            agent = self.agent_of.get(dispatch.id)
            active = any(a == agent and overlap(s, e) > 0 for a, s, e in self.spans)
            if (inside(dispatch.start) or active) and (agent is None or agent not in listed):
                listed.add(agent)
                who.append(line(self.agent_type(dispatch), agent if agent is not None else dispatch))  # it never spoke: no call is its own
        for agent in self.events:
            if agent is not None and agent not in listed and agent not in self.agent_of.values():
                if any(a == agent and overlap(s, e) > 0 for a, s, e in self.spans):
                    who.append(line(str(self.types.get(agent) or "unknown"), agent))
        return {
            "working": (high - low) / 1000,
            "agent_seconds": agent_ms / 1000,
            "seconds": {k: v / 1000 for k, v in seconds.items()},
            "session_waiting": session_waiting / 1000,
            "whole_runs": counted.count("whole"),
            "chosen_runs": counted.count("chosen"),
            "background": sum(len(c.tests) for c in calls if c.background),
            "sleeps": sum(1 for c in calls if any(w[0].rsplit("/", 1)[-1] == "sleep" for w in c.commands)),
            "dispatches": sum(1 for c in self.dispatches if inside(c.start)),
            "resumes": len(resumes),
            "worked": worked / 1000,
            "busy": busy / 1000,
            "at_once": worked / busy if busy else 0.0,
            "who": who,
        }


def measure(path, gates, tests, tasks):
    """Every figure of one trace: {"model", "version", "api_ms", "run", "tasks", "trace"}."""
    trace = Trace(path, gates, tests)
    return {
        "model": trace.model, "version": trace.version, "api_ms": trace.api_ms, "trace": trace,
        "run": trace.figures(trace.first, trace.last, True),
        "tasks": [w if isinstance(w, str) else trace.figures(w[0], w[1], False) for w in trace.task_windows(tasks)],
    }


# ----------------------------------------------------------------------------------------------- finding the runs

def inputs(name):
    """The runs one RUN argument names: each a dict with "path", "error" and, from a result file, its "meta"."""
    path = Path(name)
    where = quote(name)
    if path.is_dir():
        held = [path / n for n in (RESULT_NAME, "trace.jsonl") if (path / n).exists()]
        if not held:
            raise Refused(where, "holds neither %s nor trace.jsonl" % RESULT_NAME)
        path = held[0]
    if path.suffix == ".jsonl":
        return [{"path": str(path), "error": None, "meta": None}]
    if path.name != RESULT_NAME:
        raise Refused(where, "not a .jsonl trace or an %s" % RESULT_NAME)
    try:
        data = json.loads(regular_text(str(path), where))
    except ValueError:
        raise Refused(where, "not JSON")
    if not isinstance(data, dict):
        raise Refused(where, "not a JSON object")
    if data.get("schemaVersion") != 1:
        raise Refused(where, "schemaVersion isn't 1")
    cases = data.get("cases")
    if not isinstance(cases, list):
        raise Refused(where, "no cases list")
    suite = data.get("suite")
    plugins = suite.get("plugins") if isinstance(suite, dict) else None
    plugin = next((p.get("version") for p in plugins or [] if isinstance(p, dict) and p.get("name") == PLUGIN), None)
    runs = []
    for case in cases:
        arms = case.get("arms") if isinstance(case, dict) else None
        entries = arms.get("with") if isinstance(arms, dict) else None
        if not isinstance(entries, list):
            raise Refused(where, "a case has no arms.with list")
        meta = {"case": case.get("name"), "plugin": plugin, "claude": data.get("claudeVersion"),
                "started": data.get("startedAt"), "where": where}
        for entry in entries:
            if not isinstance(entry, dict):
                raise Refused(where, "a run isn't an object")
            trace_path, error = entry.get("tracePath"), entry.get("error")
            if trace_path is None and error is not None:
                runs.append({"path": None, "error": error, "meta": meta})
                continue
            if not isinstance(trace_path, str) or "\0" in trace_path:
                if error is not None:
                    runs.append({"path": None, "unread": trace_path, "error": error, "meta": meta})
                    continue
                raise Refused(where, "a run has no usable tracePath")
            # lstat: a link is not a regular file, whatever it points at
            try:
                regular = stat.S_ISREG(os.lstat(trace_path).st_mode)
            except OSError:
                regular = False
            if os.path.basename(trace_path) != "trace.jsonl" or not regular:
                if error is not None:  # the harness already failed this run: name it, never open it
                    runs.append({"path": None, "unread": trace_path, "error": error, "meta": meta})
                    continue
                raise Refused(quote(trace_path), "a tracePath must be a regular file named trace.jsonl")
            runs.append({"path": trace_path, "error": error, "meta": meta})
    return runs


# ------------------------------------------------------------------------------------------------------ printing

def number(value):
    text = "%.1f" % value
    return text[:-2] if text.endswith(".0") else text


def spread(values, form=number):
    return "%s (%s to %s)" % (form(statistics.median(values)), form(min(values)), form(max(values)))


def percent(value):
    return "%d%%" % int(value * 100 + 0.5)


def two_places(value):
    return "%.2f" % value


def share(part, whole):
    return part / whole if whole else 0.0


def block_lines(figures):
    seconds, total = figures["seconds"], figures["agent_seconds"]
    lines = ["  working: %s s; agent-seconds: %s s" % (number(figures["working"]), number(total))]
    for key, label in [("model", "model"), ("whole", "whole-suite"), ("chosen", "chosen-test"),
                       ("other", "other tools"), ("waiting", "waiting")]:
        lines.append("  %s: %s s (%s)" % (label, number(seconds[key]), percent(share(seconds[key], total))))
    lines.append("  session waiting: %s s, outside agent-seconds" % number(figures["session_waiting"]))
    lines.append("  whole-suite runs: %d; chosen-test runs: %d; background test runs: %d; sleep calls: %d"
                 % (figures["whole_runs"], figures["chosen_runs"], figures["background"], figures["sleeps"]))
    lines.append("  dispatches: %d; resumes: %d; agents at once: %s"
                 % (figures["dispatches"], figures["resumes"], two_places(figures["at_once"])))
    return lines


def run_lines(path, result, show):
    trace = result["trace"]
    lines = ["run: %s" % quote(path), "session model: %s" % quote(result["model"]), "whole run"]
    lines += block_lines(result["run"])
    for n, task in enumerate(result["tasks"], 1):
        if isinstance(task, str):
            lines.append("Task %d: %s" % (n, task))
            continue
        lines.append("Task %d" % n)
        lines += block_lines(task)
        for i, (label, count, order) in enumerate(task["who"]):
            lines.append("  %s: whole-suite %d; order: %s"
                         % ("session" if i == 0 else quote(label), count, ", ".join(order) or "none"))
    api = result["api_ms"]
    if isinstance(api, (int, float)):
        lines.append("API time: %s s, model time by this script: %s s"
                     % (number(api / 1000), number(result["run"]["seconds"]["model"])))
    if show:
        last_words = {t[-1] for t in result["tests"]}
        lines.append("commands:")
        for call in trace.calls:
            command = call.data.get("command")
            if call.name != "Bash" or not isinstance(command, str):
                continue
            who = "session" if call.owner is None else quote(trace.types.get(call.owner) or "unknown")
            for kind, words in call.tests:
                lines.append("  %s, %s%s: %s"
                             % (who, kind, " (background)" if call.background else "", quote(" ".join(words))))
            if not call.tests and any(word in command for word in last_words):
                lines.append("  %s, nothing: %s" % (who, quote(command)))
    return lines


def who_name(label):
    return label[len(PLUGIN) + 1:] if label.startswith(PLUGIN + ":") else label


def per_run(result, tasks):
    """One value per measure for a counted run: its tasks' total divided by the number of tasks; ratios of totals."""
    done = result["tasks"]

    def total(key, sub=None):
        return sum(t[key][sub] if sub else t[key] for t in done)

    values = {
        "seconds per task": total("working") / tasks,
        "model share": share(total("seconds", "model"), total("agent_seconds")),
        "model seconds": total("seconds", "model") / tasks,
        "whole-suite seconds": total("seconds", "whole") / tasks,
        "chosen-test seconds": total("seconds", "chosen") / tasks,
        "other-tool seconds": total("seconds", "other") / tasks,
        "waiting seconds": total("seconds", "waiting") / tasks,
        "session waiting seconds": total("session_waiting") / tasks,
        "whole-suite runs": total("whole_runs") / tasks,
        "chosen-test runs": total("chosen_runs") / tasks,
        "background test runs": total("background") / tasks,
        "sleep calls": total("sleeps") / tasks,
        "dispatches": total("dispatches") / tasks,
        "resumes": total("resumes") / tasks,
        "agents at once": share(total("worked"), total("busy")),
    }
    who = {"session": 0}
    for task in done:
        for i, (label, count, _) in enumerate(task["who"]):
            name = "session" if i == 0 else who_name(label)
            who[name] = who.get(name, 0) + count / tasks
    return values, who


FORMS = {"model share": percent, "agents at once": two_places}


def summarize(counted):
    """The spread of each measure over the counted runs, and of each one's whole-suite runs by who ran them."""
    values = {key: spread([v[key] for v, _ in counted], FORMS.get(key, number)) for key in counted[0][0]}
    names = []
    for _, who in counted:
        names += [n for n in who if n not in names]
    return values, [(n, spread([who.get(n, 0) for _, who in counted])) for n in names]


# ------------------------------------------------------------------------------------------------------ recording

def record_row(args, counted_runs, values, by_who):
    """The new text of the timings file, or None when the row is already there."""
    commit = args.commit.lower()
    metas = [run["meta"] for run, _ in counted_runs]
    shared = {}
    for label, got in [("case", [m["case"] for m in metas]), ("plugin version", [m["plugin"] for m in metas]),
                       ("Claude Code version", [m["claude"] for m in metas]),
                       ("session model", [result["model"] for _, result in counted_runs])]:
        if any(g != got[0] for g in got):
            raise Refused("--record", "the runs span more than one %s" % label)
        if not isinstance(got[0], str) or not got[0].isprintable():
            raise Refused("--record", "the %s is missing or unprintable" % label)
        shared[label] = got[0]
    started = min(started_text(m["started"], m["where"]) for m in metas)
    for name, _ in by_who:  # a type is model-written text, and this table is committed
        if not AGENT_NAME.fullmatch(name):
            raise Refused("--record", "an agent type isn't 1 to 80 letters, digits or :._-")
    cells = [
        started, shared["plugin version"], commit, shared["Claude Code version"], shared["session model"],
        shared["case"], len(counted_runs), values["seconds per task"], values["model share"],
        values["whole-suite seconds"], values["chosen-test seconds"],
        "; ".join("%s %s" % pair for pair in by_who), values["dispatches"], values["resumes"], values["agents at once"],
    ]
    row = [cell(c) for c in cells]
    where = quote(args.timings)
    lines = regular_text(args.timings, where).split("\n")
    if HEADER not in lines:
        raise Refused(where, "no table header line")
    end = lines.index(HEADER)
    while end + 1 < len(lines) and lines[end + 1].startswith("|"):
        end += 1
    for line in lines[lines.index(HEADER) + 2:end + 1]:
        old = split_row(line)
        if len(old) >= 6 and (old[0], old[5], old[2]) == (row[0], row[5], row[2]):
            return None
    lines.insert(end + 1, "| " + " | ".join(row) + " |")
    return "\n".join(lines)


def report(args):
    if args.record:
        if args.commit is None or not COMMIT_RE.fullmatch(args.commit.lower()):
            raise Refused("--commit", "--record needs a commit of 7 to 40 hex digits")
    gates = [one_command(v, "--gate") for v in args.gate]
    tests = [one_command(v, "--test") for v in args.test]
    runs = [run for name in args.runs for run in inputs(name)]
    if args.record and any(run["meta"] is None for run in runs):
        raise Refused("--record", "it needs result files, not a trace")
    seen = set()
    for path in [run["path"] for run in runs if run["path"] is not None]:
        try:
            found = os.stat(path)
            key = (found.st_dev, found.st_ino)  # one file, however it is spelled
        except OSError:
            key = os.path.realpath(path)
        if key in seen:
            raise Refused(quote(path), "this trace is named more than once")
        seen.add(key)
    out, counted, left_out = [], [], []
    for run in runs:
        result, unread = None, ""
        if run["path"] is not None:
            try:
                result = measure(run["path"], gates, tests, args.tasks)
            except Exception as err:
                if run["error"] is None:
                    raise
                unread = ", and its trace can't be read (%s)" % quote(err)
            else:
                result["tests"] = tests
                out += run_lines(run["path"], result, args.show_commands)
                out.append("")
        trace_path = run["path"] or run.get("unread")
        name = quote(trace_path) if trace_path is not None else "a run with no trace"
        if run["error"] is not None:
            left_out.append("left out: %s: error %s%s" % (name, quote(run["error"]), unread))
        elif any(isinstance(t, str) for t in result["tasks"]):
            left_out.append("left out: %s: not all %d tasks finished" % (name, args.tasks))
        else:
            counted.append((run, result))
    out.append("summary: %d of %d runs counted" % (len(counted), len(runs)))
    out += left_out
    values, by_who = {}, []
    if counted:
        values, by_who = summarize([per_run(result, args.tasks) for _, result in counted])
        out += ["%s: %s" % (key, value) for key, value in values.items()]
        out.append("whole-suite runs per task, by who: %s"
                   % "; ".join("%s %s" % ("session" if n == "session" else quote(n), v) for n, v in by_who))
    if args.record:
        if len(counted) < MIN_RECORDED:
            raise Refused("--record", "%d counted runs, it needs %d" % (len(counted), MIN_RECORDED))
        text = record_row(args, counted, values, by_who)
        if text is None:
            out.append("nothing new: that row is already recorded")
        else:
            write_atomic(Path(args.timings), text)
            out.append("recorded 1 row in %s" % quote(args.timings))
    print("\n".join(out))


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Refused("arguments", quote(message))


def positive(text):
    value = int(text)
    if value < 1:
        raise ValueError(text)
    return value


def build_parser():
    parser = Parser(description="Say how long a plan run took and where the time went, from kept traces.")
    parser.add_argument("--gate", action="append", required=True, help="a command that runs the whole suite")
    parser.add_argument("--test", action="append", required=True, help="the start of a command that runs chosen tests")
    parser.add_argument("--tasks", type=positive, required=True, help="how many tasks the plan has")
    parser.add_argument("--show-commands", action="store_true", help="list each command counted, and near misses")
    parser.add_argument("--record", action="store_true", help="add a row to the timings file")
    parser.add_argument("--commit", help="the commit the runs used (7 to 40 hex digits)")
    parser.add_argument("--timings", default=str(Path(__file__).resolve().parent / "TIMING.md"))
    parser.add_argument("runs", nargs="+", metavar="RUN", help="a trace.jsonl, an aggregate-result.json, or a folder")
    return parser


def main(argv=None):
    try:
        report(build_parser().parse_args(argv))
    except Refused as err:
        # escaped to ASCII: a message can quote a file's own words, and a refusal must print on any terminal
        print(("CAN'T TIME: %s" % err).encode("ascii", "backslashreplace").decode("ascii"))
        return 2
    except Exception as err:  # never exit 1: an unexpected failure is a refusal too
        print("CAN'T TIME: unexpected %s: %s" % (type(err).__name__, quote(err)))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
