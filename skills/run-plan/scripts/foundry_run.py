#!/usr/bin/env python3
"""The fixed steps of run-plan's loop, one subcommand each.

    python3 foundry_run.py SUBCOMMAND [args] --work DIR [--task N]

Exit codes: 0, done. 1, refused or did nothing, with the reason on stderr. 2, bad usage or
input that can't be read. `gate` exits with the command's own code once it has run, and
124 on a timeout.

Standard library only, Python 3.9 and later. Git is called with an argument list, never
through a shell. Nothing here commits, pushes or deletes outside the work folder.
"""
import argparse
import ast
import hashlib
import json
import os
import re
import signal
import stat
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone

VERSION = "foundry_run 1"
STAMPS_HEADER = "at\ttask\tstep\tevent\tseconds\tdetail\n"
TAIL_LINES = 40
TAIL_BYTES = 1 << 20
BATCH = 100


class Stop(Exception):
    """The subcommand ends here, with this exit code and this reason on stderr."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


class Unfingerprintable(Exception):
    """The tree holds something that has no one value."""


# Output

def put(data):
    sys.stdout.flush()
    sys.stdout.buffer.write(data)
    sys.stdout.buffer.flush()


def say(line):
    put((line if isinstance(line, bytes) else os.fsencode(line)) + b"\n")


def warn(message):
    sys.stderr.write(message + "\n")
    sys.stderr.flush()


def shown(name):
    """A name as it goes on a printed line: through repr when it holds a control character."""
    text = os.fsdecode(name)
    if any(ord(c) < 32 or 127 <= ord(c) < 160 for c in text):
        return repr(text)
    return text


def split0(data):
    return [item for item in data.split(b"\0") if item]


# The work folder's files

def write_atomic(path, data):
    fd, temporary = tempfile.mkstemp(prefix=".tmp-", dir=os.path.dirname(path) or ".")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(temporary, path)
    finally:
        if os.path.lexists(temporary):
            os.remove(temporary)


def write_json(path, value):
    write_atomic(path, (json.dumps(value, indent=1) + "\n").encode("ascii"))


def load_state(work):
    """The state, or None when no subcommand has written one."""
    path = os.path.join(work, "state.json")
    try:
        with open(path, "rb") as handle:
            state = json.loads(handle.read())
        if state["v"] != 1 or not isinstance(state["tasks"], dict):
            raise ValueError("not a version 1 state")
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise Stop(2, "can't read the state: %s: %s" % (path, error))
    return state


def save_state(work, state):
    write_json(os.path.join(work, "state.json"), state)


def new_state(git):
    return {"v": 1, "git": git, "plan": None, "current": None, "next_ruling": 1, "tasks": {}}


def task_entry(state, n):
    """The task's record, with every field it always has, whichever subcommand makes it."""
    task = state["tasks"].setdefault(n, {})
    for field, value in (("base", None), ("fix_rounds", 0), ("held", False)):
        task.setdefault(field, value)
    return task


# The flight recorder

def stamp(work, task, step, event, seconds=0.0, detail=""):
    """Append one line to stamps.tsv. A failure warns and changes nothing else."""
    at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    detail = re.sub(r"[\t\r\n]", " ", detail)
    line = "\t".join((at, task, step, event, "%.3f" % seconds, detail)) + "\n"
    path = os.path.join(work, "stamps.tsv")
    try:
        if not os.path.exists(path):
            start_stamps(work, path)
        fd = os.open(path, os.O_WRONLY | os.O_APPEND)
        try:
            os.write(fd, line.encode("utf-8", "backslashreplace"))
        finally:
            os.close(fd)
    except OSError as error:
        warn("warning: can't write a stamp: %s" % error)


def start_stamps(work, path):
    """Make stamps.tsv with its header already in it, so no other writer can get above that."""
    fd, temporary = tempfile.mkstemp(prefix=".tmp-", dir=work)
    try:
        try:
            os.write(fd, STAMPS_HEADER.encode("ascii"))
        finally:
            os.close(fd)
        try:
            os.link(temporary, path)
        except FileExistsError:
            return
        except OSError:
            # A file system with no hard links: the header and its file are made one after the other.
            with open(path, "xb") as handle:
                handle.write(STAMPS_HEADER.encode("ascii"))
    finally:
        os.remove(temporary)


def open_steps(work, task):
    """The steps of this task that were opened and not closed."""
    steps = set()
    try:
        with open(os.path.join(work, "stamps.tsv"), "rb") as handle:
            lines = handle.read().decode("utf-8", "replace").split("\n")
    except OSError:
        return steps
    for line in lines[1:]:
        fields = line.split("\t")
        if len(fields) < 4 or fields[1] != task:
            continue
        if fields[3] == "open":
            steps.add(fields[2])
        elif fields[3] == "close":
            steps.discard(fields[2])
    return steps


# The run and its git

class Run:
    """One call: its arguments, the work folder, git and the repo's top folder."""

    def __init__(self, args, git, top):
        self.args = args
        self.work = args.work
        self.git_name = git
        self.top = top
        self.task = getattr(args, "n", None) or args.task or "-"
        self.detail = None
        relative = os.path.relpath(os.path.realpath(self.work), os.path.realpath(top))
        inside = relative != os.pardir and not relative.startswith(os.pardir + os.sep)
        self.work_name = os.fsencode(relative) if inside else None

    def git(self, *args, data=None, code=1):
        """git's stdout, run from the top folder. A failure ends the subcommand."""
        done = run_git(self.git_name, args, self.top, data)
        if done.returncode != 0:
            reason = done.stderr.decode("utf-8", "replace").strip()
            name = os.fsdecode(args[0])
            raise Stop(code, "git %s failed (exit %d): %s" % (name, done.returncode, reason))
        return done.stdout

    def in_work(self, name):
        """Whether this name, relative to the top folder, is the work folder or inside it."""
        if self.work_name is None:
            return False
        return name == self.work_name or name.startswith(self.work_name + b"/")

    def path(self, name):
        """A file in the work folder, spelled with --work as it was given."""
        return self.work + "/" + name

    def state(self):
        return load_state(self.work)

    def plan_name(self):
        state = self.state()
        return state.get("plan") if state else None

    def recorded_base(self, n):
        state = self.state()
        base = state["tasks"].get(n, {}).get("base") if state else None
        if not base:
            raise Stop(1, "no base recorded for Task %s: run base %s first" % (n, n))
        return base


def run_git(git, args, cwd, data=None):
    try:
        return subprocess.run([git, *args], cwd=cwd, input=data, capture_output=True)
    except OSError as error:
        raise Stop(2, "can't run git: %s" % error)


def find_top(git):
    done = run_git(git, ("rev-parse", "--show-toplevel"), None)
    top = done.stdout[:-1] if done.stdout.endswith(b"\n") else done.stdout
    if done.returncode != 0 or not top:
        raise Stop(2, "not in a git work tree: %s" % done.stderr.decode("utf-8", "replace").strip())
    return os.fsdecode(top)


def refuse_work(work, top):
    real = os.path.realpath(work)
    if not work or real == os.path.sep or real == os.path.realpath(top):
        raise Stop(2, "--work may not be / or the repo's top folder: %s" % shown(work))


# The fingerprint

def fingerprint(run):
    """(the tree's value, the same with the recorded plan file left out). Writes nothing.

    A record is name, NUL, mode, space, blob hash, space, T (git lists the file) or U
    (untracked), newline.
    """
    records, links = {}, set()
    for item in split0(run.git("ls-files", "-s", "-z")):
        meta, name = item.split(b"\t", 1)
        mode, blob, stage = meta.split()
        if run.in_work(name):
            continue
        if stage != b"0":
            raise Unfingerprintable("unmerged entry: %s" % shown(name))
        records[name] = (mode, blob, b"T")
        if mode == b"160000":
            links.add(name)
    if links:
        changed = split0(run.git("diff-files", "--ignore-submodules=none", "--name-only", "-z"))
        for name in changed:
            if name in links:
                raise Unfingerprintable("changed submodule: %s" % shown(name))
    names = set(split0(run.git("ls-files", "-m", "-d", "-z")))
    untracked = set(split0(run.git("ls-files", "-o", "--exclude-standard", "-z")))
    names.update(untracked)
    regular = []
    top = os.fsencode(run.top)
    for name in sorted(names - links):
        if run.in_work(name):
            continue
        if name.endswith(b"/"):
            raise Unfingerprintable("untracked nested repo: %s" % shown(name))
        path = os.path.join(top, name)
        listed = b"U" if name in untracked else b"T"
        try:
            mode = os.lstat(path).st_mode
        except (FileNotFoundError, NotADirectoryError):
            records.pop(name, None)
            continue
        if stat.S_ISLNK(mode):
            blob = run.git("hash-object", "--stdin", data=os.readlink(path)).strip()
            records[name] = (b"120000", blob, listed)
        elif stat.S_ISREG(mode):
            regular.append((name, b"100755" if mode & stat.S_IXUSR else b"100644", listed))
        elif stat.S_ISDIR(mode):
            records.pop(name, None)
        else:
            raise Unfingerprintable("not a file or a link: %s" % shown(name))
    for start in range(0, len(regular), BATCH):
        batch = regular[start:start + BATCH]
        blobs = run.git("hash-object", "--", *[name for name, _, _ in batch]).split()
        for (name, mode, listed), blob in zip(batch, blobs):
            records[name] = (mode, blob, listed)
    plan = run.plan_name()
    return digest(records, None), digest(records, os.fsencode(plan) if plan else None)


def digest(records, left_out):
    total = hashlib.sha256()
    for name in sorted(records):
        if name != left_out:
            total.update(name + b"\0" + b" ".join(records[name]) + b"\n")
    return total.hexdigest()


# base

def cmd_base(run):
    n = run.args.n
    path = os.path.abspath(run.args.plan)
    if not os.path.isfile(path):
        raise Stop(2, "can't read the plan: %s" % run.args.plan)
    plan = os.path.relpath(os.path.realpath(path), os.path.realpath(run.top))
    if plan == os.pardir or plan.startswith(os.pardir + os.sep):
        plan = path
    items = iter(split0(run.git("status", "--porcelain", "-z", "--untracked-files=all")))
    dirty = []
    for item in items:
        names = [item[3:]]
        if b"R" in item[:2] or b"C" in item[:2]:
            names.append(next(items, b""))
        dirty.extend(name for name in names if name != os.fsencode(plan))
    if dirty:
        listed = "".join("\n  " + shown(name) for name in dirty)
        raise Stop(1, "the tree isn't clean; besides the plan file it has:" + listed)
    sha = run.git("rev-parse", "--short", "HEAD").decode("ascii").strip()
    state = run.state() or new_state(run.git_name)
    state.update(git=run.git_name, plan=plan, current=n)
    task = task_entry(state, n)
    task.pop("gate", None)
    task["base"] = sha
    save_state(run.work, state)
    say("base %s (Task %s)" % (sha, n))
    return 0


# brief

def cut(data, n):
    """Task n out of a plan, byte for byte as the awk block in run-plan's step 2 cuts it."""
    lines = data.split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    out, fence, taking, depth = [], None, False, 0
    wanted = re.compile(rb"#+[ \t]+Task[ \t]+" + n.encode() + rb"(?:[^0-9]|\Z)")
    for line in lines:
        indent = len(line) - len(line.lstrip(b" "))
        rest = line[indent:]
        ticks = re.match(rb"`+|~+", rest) if indent <= 3 else None
        if ticks:
            char, size, after = rest[:1], ticks.end(), rest[ticks.end():]
            if fence is None:
                if size >= 3 and not (char == b"`" and b"`" in after):
                    fence = (char, size)
            elif char == fence[0] and size >= fence[1] and re.fullmatch(rb"[ \t]*", after):
                fence = None
        if fence is None and re.match(rb"#+[ \t]", line):
            level = re.match(rb"#+", line).end()
            if wanted.match(line):
                taking, depth = True, level
            elif taking and (re.match(rb"#+[ \t]+Task[ \t]+[0-9]", line) or level <= depth):
                taking = False
        if taking:
            out.append(line)
    return b"".join(line + b"\n" for line in out)


def cmd_brief(run):
    n, plan = run.args.n, run.args.plan
    path = plan
    if plan is None:
        plan = run.plan_name()
        if not plan:
            raise Stop(2, "no plan: give --plan, or run base first")
        path = os.path.join(run.top, plan)
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError:
        raise Stop(2, "can't read the plan: %s" % plan)
    brief = run.path("task-%s-brief.md" % n)
    text = cut(data, n)
    if not text:
        if os.path.lexists(brief):
            os.remove(brief)
        raise Stop(1, "no heading for Task %s in %s" % (n, plan))
    with open(brief, "wb") as handle:
        handle.write(text)
    lines = text.count(b"\n")
    say(os.fsencode(brief) + (" (%d lines)" % lines).encode("ascii"))
    if "build" not in open_steps(run.work, n):
        stamp(run.work, n, "build", "open")
    return 0


# fingerprint

def cmd_fingerprint(run):
    try:
        value, _ = fingerprint(run)
    except Unfingerprintable as why:
        raise Stop(1, "can't fingerprint this tree: %s" % why)
    say(value)
    return 0


# package

def cmd_package(run):
    n = run.args.n
    base = run.recorded_base(n)
    head = run.git("rev-parse", "HEAD").strip()
    wanted = run.git("rev-parse", "--verify", base + "^{commit}").strip()
    if head != wanted and not run.args.moved:
        raise Stop(1, "HEAD is %s, not Task %s's recorded base %s: something was committed. "
                      "--moved packages against the base" % (head.decode()[:len(base)], n, base))
    if run.args.paths is None:
        run.git("add", "-A")
    else:
        run.git("add", "--", *run.args.paths)
    names = split0(run.git("diff", "--cached", "--name-only", "--no-renames", "-z", base))
    package = run.path("task-%s-diff.txt" % n)
    if not names:
        if os.path.lexists(package):
            os.remove(package)
        raise Stop(1, "the diff against %s is empty: no package" % base)
    summary = run.git("diff", "--cached", "--stat", base)
    with open(package, "wb") as handle:
        handle.write(summary + run.git("diff", "--cached", "-U10", base))
    for name in names:
        say(shown(name))
    say("package: %s (%d files)" % (shown(package), len(names)))
    for step in sorted(open_steps(run.work, n) & {"build", "fix"}):
        stamp(run.work, n, step, "close")
    return 0


# before and after

def touched(run, base):
    """Step 5's list: (name, hash or gone) for what differs from base, and what is untracked."""
    names = split0(run.git("diff", "--name-only", "--no-renames", "-z", base))
    names += split0(run.git("ls-files", "-z", "--others", "--exclude-standard"))
    found = []
    for name in names:
        if run.in_work(name):
            continue
        done = run_git(run.git_name, ("hash-object", "--", name), run.top)
        found.append((name, done.stdout.strip() if done.returncode == 0 else b"gone"))
    return found


def listed_name(name):
    """A name as the before list holds it: one line, whatever the name holds.

    A name with no control character stands as it is, as the shell block prints it. One
    with a control character is its repr after a slash, which starts no name git lists.
    """
    text = shown(name)
    if text == os.fsdecode(name):
        return name
    return b"/" + os.fsencode(text)


def read_list(data):
    found = {}
    for line in data.split(b"\n"):
        if line:
            name, _, value = line.rpartition(b" ")
            if name.startswith(b"/"):
                name = os.fsencode(ast.literal_eval(os.fsdecode(name[1:])))
            found[name] = value
    return found


def cmd_before(run):
    n = run.args.n
    found = touched(run, run.recorded_base(n))
    write_atomic(run.path("task-%s-before.txt" % n),
                 b"".join(listed_name(name) + b" " + value + b"\n" for name, value in found))
    state = run.state()
    state["tasks"][n]["held"] = True
    save_state(run.work, state)
    say("before: %d files" % len(found))
    if "test" not in open_steps(run.work, n):
        stamp(run.work, n, "test", "open")
    return 0


def cmd_after(run):
    n = run.args.n
    base = run.recorded_base(n)
    try:
        with open(run.path("task-%s-before.txt" % n), "rb") as handle:
            before = read_list(handle.read())
    except FileNotFoundError:
        raise Stop(1, "no before list for Task %s: run before %s first" % (n, n))
    now = dict(touched(run, base))
    count = 0
    for name in sorted(set(before) | set(now)):
        if name not in before:
            word = "new"
        elif name not in now:
            word = "back"
        elif before[name] != now[name]:
            word = "changed"
        else:
            continue
        say(word + " " + shown(name))
        count += 1
    say("after: %d differ" % count)
    if "test" in open_steps(run.work, n):
        stamp(run.work, n, "test", "close")
    return 0


# gate

def gate_command(work):
    path = os.path.join(work, "rules.md")
    try:
        with open(path, "rb") as handle:
            lines = handle.read().split(b"\n")
    except OSError as error:
        raise Stop(2, "can't read the rules: %s" % error)
    found = [line[len(b"Gate: "):].strip() for line in lines if line.startswith(b"Gate: ")]
    if len(found) != 1:
        raise Stop(2, "%s needs one line that starts 'Gate: ', and has %d" % (path, len(found)))
    command = found[0]
    if len(command) > 1 and command.startswith(b"`") and command.endswith(b"`"):
        command = command[1:-1]
    if not command:
        raise Stop(2, "the 'Gate: ' line in %s holds no command" % path)
    return os.fsdecode(command)


def read_receipt(path, tree, command):
    try:
        with open(path, "rb") as handle:
            receipt = json.loads(handle.read())
        good = (receipt["v"] == 1 and receipt["tree"] == tree and receipt["command"] == command
                and isinstance(receipt["exit"], int) and isinstance(receipt["tail"], str)
                and isinstance(receipt["at"], str))
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError) as error:
        warn("warning: can't read a receipt, so it doesn't count: %s" % error)
        return None
    return receipt if good else None


def record_gate(run, task, gate):
    """Put the gate's result under the task in the state, or take the old one out."""
    if task in (None, "run"):
        return
    try:
        state = run.state()
        if state is None:
            if gate is None:
                return
            state = new_state(run.git_name)
        entry = task_entry(state, task)
        if gate is None:
            entry.pop("gate", None)
        else:
            entry["gate"] = gate
        save_state(run.work, state)
    except OSError as error:
        warn("warning: can't record the gate in the state: %s" % error)


def kill_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        process.kill()
    process.wait()


def ended_by_signal(number, frame):
    sys.exit(128 + number)


def tail_of(path):
    with open(path, "rb") as handle:
        size = handle.seek(0, os.SEEK_END)
        handle.seek(max(0, size - TAIL_BYTES))
        lines = handle.read().split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    return b"".join(line + b"\n" for line in lines[-TAIL_LINES:])


def run_command(run, command):
    """(exit code or None on a timeout, seconds, the last lines of the output)."""
    fd, output = tempfile.mkstemp(prefix="gate-", suffix=".out", dir=run.work)
    previous = signal.signal(signal.SIGTERM, ended_by_signal)
    try:
        started = time.monotonic()
        try:
            process = subprocess.Popen(["bash", "-c", command], cwd=run.top, stdin=subprocess.DEVNULL,
                                       stdout=fd, stderr=subprocess.STDOUT, start_new_session=True)
        except OSError as error:
            raise Stop(1, "can't run the gate: %s" % error)
        try:
            code = process.wait(run.args.timeout)
            if code < 0:
                code = 128 - code
        except subprocess.TimeoutExpired:
            code = None
            kill_group(process)
        finally:
            if process.returncode is None:
                kill_group(process)
        seconds = time.monotonic() - started
        return code, seconds, tail_of(output)
    finally:
        signal.signal(signal.SIGTERM, previous)
        os.close(fd)
        os.remove(output)


def mark_new_files(run):
    """Add every untracked, unignored file intent-to-add: git lists it, and no content is staged.

    The gate then sees the files that the commit will hold. A nested repo is left as it is.
    """
    try:
        names = [name for name in split0(run.git("ls-files", "-o", "--exclude-standard", "-z"))
                 if not run.in_work(name) and not name.endswith(b"/")]
        for start in range(0, len(names), BATCH):
            run.git("--literal-pathspecs", "add", "-N", "--", *names[start:start + BATCH])
    except Stop as error:
        warn("warning: can't mark the new files: %s" % error.message)
        return
    if names:
        say("gate: marked %d new files" % len(names))


def try_fingerprint(run):
    """(the value, the value without the plan, None), or (None, None, why there is none)."""
    try:
        tree, without = fingerprint(run)
    except (Unfingerprintable, Stop, OSError) as error:
        return None, None, "can't fingerprint this tree: %s" % error
    return tree, without, None


def cmd_gate(run):
    command = gate_command(run.work)
    task = run.args.task or (run.state() or {}).get("current")
    run.task = task or "-"
    receipt_path = None
    mark_new_files(run)
    tree, without, why = try_fingerprint(run)
    if tree:
        key = hashlib.sha256(tree.encode("ascii") + b"\0" + os.fsencode(command)).hexdigest()
        receipt_path = os.path.join(run.work, "receipts", key + ".json")
        receipt = None if run.args.fresh else read_receipt(receipt_path, tree, command)
        if receipt:
            code = receipt["exit"]
            put(receipt["tail"].encode("utf-8", "replace"))
            record_gate(run, task, {"exit": code, "tree": tree, "tree_without_plan": without})
            run.detail = "receipt exit=%d" % code
            say("gate exit=%d (receipt, %s)" % (code, receipt["at"]))
            return code
    if run.args.read:
        raise Stop(1, "no receipt for this tree" + (": " + why if why else ""))

    code, seconds, tail = run_command(run, command)
    put(tail)
    if code is None:
        record_gate(run, task, None)
        run.detail = "ran exit=124"
        say("gate exit=124 (timed out after %gs)" % run.args.timeout)
        return 124
    if tree:
        after, _, why = try_fingerprint(run)
        if after and after != tree:
            why = "the tree changed while the gate ran"
    if why:
        say("no receipt: " + why)
        record_gate(run, task, None)
    else:
        receipt = {"v": 1, "tree": tree, "command": command, "exit": code, "seconds": round(seconds, 3),
                   "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "task": task,
                   "tail": tail.decode("utf-8", "replace")}
        try:
            os.makedirs(os.path.dirname(receipt_path), exist_ok=True)
            write_json(receipt_path, receipt)
        except OSError as error:
            warn("warning: can't file a receipt: %s" % error)
        record_gate(run, task, {"exit": code, "tree": tree, "tree_without_plan": without})
    run.detail = "ran exit=%d" % code
    say("gate exit=%d (ran, %.1fs)" % (code, seconds))
    return code


# The command line

COMMANDS = {
    "base": cmd_base,
    "brief": cmd_brief,
    "fingerprint": cmd_fingerprint,
    "package": cmd_package,
    "before": cmd_before,
    "after": cmd_after,
    "gate": cmd_gate,
}
CREATES_WORK = ("base", "brief")


def number(text):
    if not re.fullmatch(r"[0-9]+", text):
        raise argparse.ArgumentTypeError("not a task number: %r" % text)
    return text


def number_or_run(text):
    return text if text == "run" else number(text)


def seconds_above_zero(text):
    try:
        value = float(text)
    except ValueError:
        value = 0.0
    if not 0 < value < float("inf"):
        raise argparse.ArgumentTypeError("not a number of seconds above 0: %r" % text)
    return value


def parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--work", required=True, help="the run's work folder")
    common.add_argument("--task", type=number_or_run, help="the task a line belongs to, or run")
    top = argparse.ArgumentParser(prog="foundry_run.py", description="The fixed steps of run-plan's loop.")
    top.add_argument("--version", action="version", version=VERSION)
    subs = top.add_subparsers(dest="command", required=True, metavar="SUBCOMMAND")

    def add(name, takes_n=True):
        sub = subs.add_parser(name, parents=[common])
        if takes_n:
            sub.add_argument("n", metavar="N", type=number)
        return sub

    base = add("base")
    base.add_argument("--plan", required=True)
    base.add_argument("--git", help="the git to use for the rest of the run")
    add("brief").add_argument("--plan")
    add("fingerprint", takes_n=False)
    add("package").add_argument("--moved", action="store_true", help="HEAD has moved; use the recorded base")
    add("before")
    add("after")
    gate = add("gate", takes_n=False)
    receipt = gate.add_mutually_exclusive_group()
    receipt.add_argument("--read", action="store_true", help="read a receipt, never run")
    receipt.add_argument("--fresh", action="store_true", help="run, whatever receipt there is")
    gate.add_argument("--timeout", type=seconds_above_zero, metavar="S")
    return top


def parse(argv):
    """The arguments. Paths after `--` are package's own, and are taken off first."""
    paths = None
    if argv[:1] == ["package"] and "--" in argv:
        split = argv.index("--")
        argv, paths = argv[:split], argv[split + 1:]
    top = parser()
    args = top.parse_args(argv)
    if paths == []:
        top.error("no path after --")
    args.paths = paths
    n = getattr(args, "n", None)
    if n is not None and args.task not in (None, n):
        top.error("--task %s disagrees with N %s" % (args.task, n))
    return args


def git_for(args, state):
    given = getattr(args, "git", None)
    if given:
        return os.path.abspath(given) if os.sep in given else given
    return (state or {}).get("git") or "git"


def stamp_bad_usage(argv, seconds):
    """A call that argparse refused still gets its line, when there is a work folder to hold it."""
    work = None
    for i, word in enumerate(argv):
        if word == "--work" and i + 1 < len(argv):
            work = argv[i + 1]
        elif word.startswith("--work="):
            work = word[len("--work="):]
    if not argv or argv[0] not in COMMANDS or not work or not os.path.isdir(work):
        return
    try:
        refuse_work(work, find_top((load_state(work) or {}).get("git") or "git"))
    except Stop:
        return
    stamp(work, "-", argv[0], "call", seconds, "exit=2")


def main(argv):
    started = time.monotonic()
    try:
        args = parse(argv)
    except SystemExit as error:
        if error.code:
            stamp_bad_usage(argv, time.monotonic() - started)
        raise
    run = None
    code = 1
    try:
        # The state names the git to use; a state that can't be read is reported once git is found.
        try:
            state, unreadable = load_state(args.work), None
        except Stop as error:
            state, unreadable = None, error
        git = git_for(args, state)
        top = find_top(git)
        refuse_work(args.work, top)
        if args.command in CREATES_WORK and not os.path.exists(args.work):
            os.makedirs(args.work, exist_ok=True)
        if not os.path.isdir(args.work):
            raise Stop(2, "no work folder: %s" % shown(args.work))
        run = Run(args, git, top)
        if unreadable:
            raise unreadable
        code = COMMANDS[args.command](run)
    except Stop as error:
        code = error.code
        warn(error.message)
    except OSError as error:
        code = 1
        warn("failed: %s" % error)
    except SystemExit as error:
        code = error.code
        raise
    except KeyboardInterrupt:
        code = 128 + signal.SIGINT
        raise
    finally:
        if run is not None:
            stamp(run.work, run.task, args.command, "call", time.monotonic() - started,
                  run.detail or "exit=%d" % code)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
