#!/usr/bin/env python3
"""The fixed steps of run-plan's loop, one subcommand each.

    python3 foundry_run.py SUBCOMMAND [args] --work DIR [--task N]

Exit codes: 0, done. 1, refused or did nothing, with the reason on stderr. 2, bad usage or
input that can't be read. `gate` and `break-run --run` exit with the command's own code once
it has run, and 124 on a timeout.

Standard library only, Python 3.9 and later. Git is called with an argument list, never
through a shell. Nothing here commits, pushes or deletes outside the work folder.
"""
import argparse
import ast
import contextlib
import hashlib
import json
import os
import re
import shlex
import shutil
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
DECISIONS = "Decisions made during the build"
PROGRESS = "Progress"
TIMES = "Where the time went"
STEPS = ("build", "test-copy", "spec-check", "test", "fix", "qa", "docs", "owner")
COLUMNS = ("build", "test-copy", "spec-check", "test", "fix")
LOCK_WAIT = 10.0
LOCK_STALE = 60.0
BREAK_TIMEOUT = 600.0
STOP_FLAGS = ("-x", "--exitfirst", "--maxfail", "-failfast", "--failfast", "--fail-fast", "--bail")
MACHINE_PATH = re.compile(r"(?<![\w.~/})$-])/(?:Users|home|root|private|Volumes)/[^/\s`'\"]+")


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
        if os.path.exists(path):
            os.chmod(temporary, stat.S_IMODE(os.stat(path).st_mode))
        os.replace(temporary, path)
    finally:
        if os.path.lexists(temporary):
            os.remove(temporary)


def write_json(path, value):
    write_atomic(path, (json.dumps(value, indent=1) + "\n").encode("ascii"))


def try_create(path):
    """The descriptor of the new file, or None when there is one already."""
    try:
        return os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return None


def is_stale(path):
    try:
        return time.time() - os.stat(path).st_mtime > LOCK_STALE
    except FileNotFoundError:
        return False


def break_lock(path):
    """Remove a lock left behind. One caller at a time looks again and removes it, so that
    none takes away the lock another has just made."""
    guard = path + ".break"
    fd = try_create(guard)
    if fd is None:
        if is_stale(guard):
            with contextlib.suppress(FileNotFoundError):
                os.remove(guard)
        return
    try:
        if is_stale(path):
            with contextlib.suppress(FileNotFoundError):
                os.remove(path)
    finally:
        os.close(fd)
        os.remove(guard)


@contextlib.contextmanager
def locked(work):
    """Hold the work folder's one lock: every write of the state, the logs and the plan is
    made inside it, from the read it builds on."""
    path = os.path.join(work, "lock")
    deadline = time.monotonic() + LOCK_WAIT
    fd = try_create(path)
    while fd is None:
        if is_stale(path):
            break_lock(path)
        if time.monotonic() > deadline:
            raise Stop(1, "nothing written: another call holds the lock %s" % shown(path))
        time.sleep(0.05)
        fd = try_create(path)
    try:
        yield
    finally:
        # A lock held for too long may have been broken and made again: that one stays.
        with contextlib.suppress(FileNotFoundError):
            if os.stat(path).st_ino == os.fstat(fd).st_ino:
                os.remove(path)
        os.close(fd)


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
        return False
    return True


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


def run_git(git, args, cwd, data=None, index=None):
    """`index` names the index file for this one call. `env` sets it, so that the process
    environment is never copied here."""
    command = [git, *args] if index is None else ["env", "GIT_INDEX_FILE=" + index, git, *args]
    try:
        return subprocess.run(command, cwd=cwd, input=data, capture_output=True)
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

def plan_as_recorded(run, given):
    """The plan's name for the state: from the top folder when it is inside it."""
    path = os.path.abspath(given)
    if not os.path.isfile(path):
        raise Stop(2, "can't read the plan: %s" % given)
    plan = os.path.relpath(os.path.realpath(path), os.path.realpath(run.top))
    if plan == os.pardir or plan.startswith(os.pardir + os.sep):
        return path
    return plan


def check_clean(run, plan):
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


def check_resume(run, n, recorded, head):
    """A recorded base stays: moving it to HEAD would drop what was committed since."""
    if not recorded:
        return
    full = run_git(run.git_name, ("rev-parse", "--verify", recorded + "^{commit}"), run.top)
    if full.returncode != 0 or full.stdout.strip() != run.git("rev-parse", "HEAD").strip():
        raise Stop(1, "not resumed: Task %s's recorded base is %s and HEAD is %s: something was committed. "
                      "The recorded base stays; package %s --moved packages against it" % (n, recorded, head, n))


def cmd_base(run):
    n = run.args.n
    plan = plan_as_recorded(run, run.args.plan)
    # Looked at before the lock is made: an unignored work folder would list it.
    if not run.args.resume:
        check_clean(run, plan)
    sha = run.git("rev-parse", "--short", "HEAD").decode("ascii").strip()
    with locked(run.work):
        state = run.state() or new_state(run.git_name)
        if run.args.resume:
            check_resume(run, n, state["tasks"].get(n, {}).get("base"), sha)
        state.update(git=run.git_name, plan=plan, current=n)
        task = task_entry(state, n)
        task.pop("gate", None)
        task["base"] = sha
        save_state(run.work, state)
    say("base %s (Task %s)" % (sha, n))
    return 0


# brief

def fenced_lines(lines):
    """(line, whether it is inside a fence) for each line, as the awk block tells a fence."""
    fence = None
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
        yield line, fence is not None


def cut(data, n):
    """Task n out of a plan, byte for byte as the awk block in run-plan's step 2 cuts it."""
    lines = data.split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    out, taking, depth = [], False, 0
    wanted = re.compile(rb"#+[ \t]+Task[ \t]+" + n.encode() + rb"(?:[^0-9]|\Z)")
    for line, fenced in fenced_lines(lines):
        if not fenced and re.match(rb"#+[ \t]", line):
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
    with locked(run.work):
        return write_brief(run, n, brief, data, plan)


def write_brief(run, n, brief, data, plan):
    text = cut(data, n)
    if not text:
        if os.path.lexists(brief):
            os.remove(brief)
        raise Stop(1, "no heading for Task %s in %s" % (n, plan))
    with open(brief, "wb") as handle:
        handle.write(text)
    lines = text.count(b"\n")
    say(os.fsencode(brief) + (" (%d lines)" % lines).encode("ascii"))
    # From here to `log N --complete` the build log's lines wait in held.md.
    state = run.state() or new_state(run.git_name)
    task_entry(state, n)["held"] = True
    save_state(run.work, state)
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
        run.git("--literal-pathspecs", "add", "--", *run.args.paths)
    names = split0(run.git("diff", "--cached", "--name-only", "--no-renames", "-z", base))
    package = run.path("task-%s-diff.txt" % n)
    if not names:
        if os.path.lexists(package):
            os.remove(package)
        raise Stop(1, "the diff against %s is empty: no package" % base)
    # The user's diff settings don't reach the package: it holds git's own hunks.
    plain = ("--cached", "--no-ext-diff", "--no-color", "--no-textconv")
    summary = run.git("diff", *plain, "--stat", base)
    with open(package, "wb") as handle:
        handle.write(summary + run.git("diff", *plain, "-U10", base))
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
        with locked(run.work):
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
    except (OSError, Stop) as error:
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


def run_command(run, command, timeout):
    """(exit code or None on a timeout, seconds, the last lines of the output)."""
    fd, output = tempfile.mkstemp(prefix="gate-", suffix=".out", dir=run.work)
    previous = signal.signal(signal.SIGTERM, ended_by_signal)
    try:
        started = time.monotonic()
        try:
            process = subprocess.Popen(["bash", "-o", "pipefail", "-c", command], cwd=run.top, stdin=subprocess.DEVNULL,
                                       stdout=fd, stderr=subprocess.STDOUT, start_new_session=True)
        except OSError as error:
            raise Stop(1, "can't run the command: %s" % error)
        try:
            code = process.wait(timeout)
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
    if run.args.fresh:
        # A fresh run that doesn't finish must leave no older result behind.
        record_gate(run, task, None)
    if not run.args.read:
        mark_new_files(run)
    tree, without, why = try_fingerprint(run)
    if tree:
        key = hashlib.sha256(tree.encode("ascii") + b"\0" + os.fsencode(command)).hexdigest()
        receipt_path = os.path.join(run.work, "receipts", key + ".json")
        if run.args.fresh:
            with contextlib.suppress(FileNotFoundError):
                os.remove(receipt_path)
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

    code, seconds, tail = run_command(run, command, run.args.timeout)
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


# The build log

def read_bytes(path, missing=b""):
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except FileNotFoundError:
        return missing


def one_line(text, what):
    """Text for one line: `-` reads standard input; line breaks become spaces."""
    data = sys.stdin.buffer.read() if text == "-" else os.fsencode(text)
    data = re.sub(rb"\r\n|\r|\n", b" ", data).strip()
    if not data:
        raise Stop(2, "no text for %s" % what)
    return data


def headings(lines):
    """(index, level, title) for each heading outside a fence."""
    bare = [line.rstrip(b"\r") for line in lines]
    for index, (line, fenced) in enumerate(fenced_lines(bare)):
        found = None if fenced else re.match(rb"(#+)[ \t]+(.*?)[ \t]*\Z", line)
        if found:
            yield index, len(found.group(1)), found.group(2).decode("utf-8", "replace")


class BuildLog:
    """The plan file as its lines, split on newlines so that every other byte stays."""

    def __init__(self, run):
        self.name = run.plan_name()
        if not self.name:
            raise Stop(1, "no plan recorded: run base N first")
        self.path = os.path.realpath(os.path.join(run.top, self.name))
        try:
            with open(self.path, "rb") as handle:
                self.data = handle.read()
        except OSError:
            raise Stop(2, "can't read the plan: %s" % self.name)
        self.lines = self.data.split(b"\n")
        self.bounds()

    def missing(self, heading):
        return Stop(1, "no '%s' heading in the build log of %s" % (heading, shown(self.name)))

    def bounds(self):
        """The build log's heading and the line after its last one."""
        found = list(headings(self.lines))
        starts = [i for i, level, title in found if level == 2 and title == "Build log"]
        if not starts:
            raise Stop(1, "no '## Build log' heading in %s" % shown(self.name))
        after = [i for i, level, _ in found if i > starts[-1] and level <= 2]
        return starts[-1], after[0] if after else len(self.lines)

    def find(self, title):
        """(heading, end) of a section of the build log, or None."""
        start, end = self.bounds()
        found = [(i, level, text) for i, level, text in headings(self.lines) if start < i < end]
        for i, level, text in found:
            if level == 3 and text == title:
                after = [j for j, other, _ in found if j > i and other <= 3]
                return i, after[0] if after else end
        return None

    def section(self, title):
        found = self.find(title)
        if not found:
            raise self.missing("### " + title)
        return found

    def last_text(self, head, end):
        """The index after the last line with anything on it, in (head, end)."""
        while end - 1 > head and not self.lines[end - 1].strip():
            end -= 1
        return end

    def put(self, start, stop, new):
        """Put these lines where lines[start:stop] are, with the file's line ending."""
        eol = b"\r" if self.lines[self.bounds()[0]].endswith(b"\r") else b""
        if stop == len(self.lines) and self.lines[-1] != b"":
            if start == len(self.lines) and not self.lines[-1].endswith(eol):
                self.lines[-1] += eol
            new = [line + eol for line in new] + [b""]
        else:
            new = [line + eol for line in new]
        self.lines[start:stop] = new

    def add(self, line):
        head, end = self.section(DECISIONS)
        at = self.last_text(head, end)
        self.put(at, at, [line])

    def progress(self, task, line):
        """This line in place of the task's line under Progress, or at the section's end."""
        head, end = self.section(PROGRESS)
        prefix = b"- Task %s:" % task.encode("ascii")
        for i in range(head + 1, end):
            if self.lines[i].startswith(prefix):
                stop = i + 1
                while stop < end and self.lines[stop][:1] in (b" ", b"\t") and self.lines[stop].strip():
                    stop += 1
                self.put(i, stop, [line])
                return
        at = self.last_text(head, end)
        self.put(at, at, [line])

    def text(self):
        start, end = self.bounds()
        return [line.decode("utf-8", "replace").rstrip("\r") for line in self.lines[start:end]]

    def save(self):
        """Write the plan if it differs. Whether it did."""
        data = b"\n".join(self.lines)
        if data == self.data:
            return False
        write_atomic(self.path, data)
        self.data = data
        return True


# held.md: a block a task, each with the lines for the two sections

def load_held(work):
    held, block, part = {}, None, None
    for line in read_bytes(os.path.join(work, "held.md")).split(b"\n"):
        if line.startswith(b"## Task "):
            block = held.setdefault(line[len(b"## Task "):].decode("ascii", "replace").strip(),
                                    {PROGRESS: [], DECISIONS: []})
        elif line.startswith(b"### "):
            part = line[4:].decode("utf-8", "replace").strip()
        elif line and block is not None and part in block:
            block[part].append(line)
    return held


def held_data(held):
    out = []
    for task, block in held.items():
        if block[PROGRESS] or block[DECISIONS]:
            out.append(b"## Task " + task.encode("ascii"))
            for part in (PROGRESS, DECISIONS):
                out.append(b"### " + part.encode("ascii"))
                out.extend(block[part])
    return b"".join(line + b"\n" for line in out)


def save_held(work, data):
    path = os.path.join(work, "held.md")
    if data:
        write_atomic(path, data)
    elif os.path.lexists(path):
        os.remove(path)


def holder(state, n):
    """The held task whose block takes a line for N, or None when no task is held.

    While any task is held the plan file stays as it is, whoever the line is about.
    """
    held = [task for task, entry in state["tasks"].items() if entry.get("held")]
    for task in (n, state.get("current")):
        if task in held:
            return task
    return held[0] if held else None


def held_block(held, task):
    return held.setdefault(task, {PROGRESS: [], DECISIONS: []})


def write_held_lines(log, block):
    for line in block[PROGRESS]:
        found = re.match(rb"- Task ([0-9]+):", line)
        if not found:
            raise Stop(2, "held.md: not a progress line: %s" % line.decode("utf-8", "replace"))
        log.progress(found.group(1).decode("ascii"), line)
    for line in block[DECISIONS]:
        log.add(line)


# ruling

def superseded(lines, old, new):
    """Mark ruling `old` on the lines that hold it. Whether any did."""
    wanted = re.compile(rb"(- Ruling \(.*\[R%d(?:; [^\]]*)?)\]([ \t\r]*)\Z" % old)
    found = False
    for i, line in enumerate(lines):
        match = wanted.match(line)
        if match:
            lines[i] = match.group(1) + b"; superseded by R%d]" % new + match.group(2)
            found = True
    return found


def appended(data, line):
    if data and not data.endswith(b"\n"):
        data += b"\n"
    return data + line + b"\n"


def next_number(state, log, files):
    """One more than the highest ruling number anywhere, so that a work folder made again
    never gives a number twice."""
    seen = [state["next_ruling"] - 1]
    for line in files["rulings.md"].split(b"\n") + log.lines[slice(*log.bounds())]:
        # The tag that closes a ruling's line; one quoted in its text is text.
        tag = re.match(rb"- Ruling \(.*\[R([0-9]+)(?:; [^\]]*)?\][ \t\r]*\Z", line)
        if tag:
            seen.append(int(tag.group(1)))
    return max(seen) + 1


def cmd_ruling(run):
    # Standard input is read before the lock is taken.
    text = one_line(run.args.text, "the ruling")
    with locked(run.work):
        return write_ruling(run, text)


def write_ruling(run, text):
    n = run.args.n
    log = BuildLog(run)
    log.section(DECISIONS)
    state = run.state()
    files = {name: read_bytes(run.path(name)) for name in ("rulings.md", "rules.md", "held.md")}
    number = next_number(state, log, files)
    tags = [b"R%d" % number]
    tags += [word.encode("ascii") for word, on in (("plan", run.args.plan_fix), ("misread", run.args.misread)) if on]
    about = b"run" if n == "run" else b"Task " + n.encode("ascii")
    line = b"- Ruling (%s): %s [%s]" % (about, text, b"; ".join(tags))

    new = dict(files)
    if run.args.replaces is not None:
        old, found = int(run.args.replaces), False
        for name, data in files.items():
            lines = data.split(b"\n")
            if superseded(lines, old, number):
                new[name], found = b"\n".join(lines), True
        start, end = log.bounds()
        part = log.lines[start:end]
        if superseded(part, old, number):
            log.lines[start:end], found = part, True
        if not found:
            raise Stop(1, "no ruling R%d to replace" % old)
    new["rulings.md"] = appended(new["rulings.md"], line)
    if run.args.rule:
        new["rules.md"] = appended(new["rules.md"], line)

    task = holder(state, n)
    if task:
        write_atomic(run.path("held.md"), new["held.md"])
        held = load_held(run.work)
        held_block(held, task)[DECISIONS].append(line)
        new["held.md"] = held_data(held)
    else:
        log.add(line)
    state["next_ruling"] = number + 1
    save_state(run.work, state)
    written = ["rulings.md"]
    write_atomic(run.path("rulings.md"), new["rulings.md"])
    if log.save():
        written.append("build log")
    if new["held.md"] != files["held.md"]:
        save_held(run.work, new["held.md"])
        written.append("held.md")
    if new["rules.md"] != files["rules.md"]:
        write_atomic(run.path("rules.md"), new["rules.md"])
        written.append("rules.md")
    say("ruling R%d: %s" % (number, ", ".join(written)))
    return 0


# log

def said(log, changed):
    say("log: %s %s" % (shown(log.name), "changed" if changed else "unchanged"))
    return 0 if changed else 1


def take_progress(held, task):
    """The task's progress lines, taken out of every block that holds one."""
    prefix = b"- Task %s:" % task.encode("ascii")
    taken = []
    for block in held.values():
        taken += [line for line in block[PROGRESS] if line.startswith(prefix)]
        block[PROGRESS] = [line for line in block[PROGRESS] if not line.startswith(prefix)]
    return taken


def cmd_log(run):
    n, args = run.args.n, run.args
    if n == "run" and args.note is None:
        raise Stop(2, "only --note takes run: a task needs its number")
    text = None
    for option, value in (("--note", args.note), ("--progress", args.progress), ("--complete", args.complete)):
        if value is not None:
            text = one_line(value, option)
    with locked(run.work):
        return write_log(run, text)


def write_log(run, text):
    n, args = run.args.n, run.args
    log = BuildLog(run)
    state = run.state()
    held = load_held(run.work)

    if args.note is not None or args.progress is not None:
        part = DECISIONS if args.note is not None else PROGRESS
        log.section(part)
        if args.note is not None:
            # A template line copied with its dash gets one dash, not two.
            line = b"- " + (text[2:] if text.startswith(b"- ") else text)
        else:
            line = b"- Task %s: %s" % (n.encode("ascii"), text)
            rounds = re.search(rb"fix round ([0-9]+)/3 done", text)
            if rounds:
                task_entry(state, n)["fix_rounds"] = int(rounds.group(1))
                save_state(run.work, state)
        task = holder(state, n)
        if task:
            if args.progress is not None:
                take_progress(held, n)
            held_block(held, task)[part].append(line)
            save_held(run.work, held_data(held))
            say("log: held")
            return 0
        if args.note is not None:
            log.add(line)
        else:
            log.progress(n, line)
        return said(log, log.save())

    entry = task_entry(state, n)
    # The task's own lines may sit in another held task's block.
    progress = take_progress(held, n)
    block = held.pop(n, None) or {PROGRESS: [], DECISIONS: []}
    block[PROGRESS] += progress
    if args.flush:
        entry["held"] = False
        if not (block[PROGRESS] or block[DECISIONS]):
            save_state(run.work, state)
            raise Stop(1, "no held line for Task %s; it is no longer held" % n)
        write_held_lines(log, block)
        changed = log.save()
        save_held(run.work, held_data(held))
        save_state(run.work, state)
        return said(log, changed)

    if not entry["base"]:
        raise Stop(1, "no base recorded for Task %s: run base %s first" % (n, n))
    gate = entry.get("gate")
    tree, without, why = try_fingerprint(run)
    if not gate or not tree or (gate.get("tree") != tree and gate.get("tree_without_plan") != without):
        raise Stop(1, "no gate result for this tree: run gate" + (" (%s)" % why if why else ""))
    rounds = "fix rounds: %d; " % entry["fix_rounds"] if entry["fix_rounds"] else ""
    head = "- Task %s: complete (from %s; gate exit %d; %s" % (n, entry["base"], gate["exit"], rounds)
    write_held_lines(log, block)
    log.progress(n, head.encode("ascii") + text + b")")
    changed = log.save()
    save_held(run.work, held_data(held))
    entry["held"] = False
    save_state(run.work, state)
    run.detail = "complete exit=%d" % (0 if changed else 1)
    return said(log, changed)


# count

def cmd_count(run):
    command = run.args.shell_command
    try:
        done = subprocess.run(["bash", "-o", "pipefail", "-c", command], cwd=run.top,
                              stdin=subprocess.DEVNULL, capture_output=True)
    except OSError as error:
        raise Stop(1, "can't run the command: %s" % error)
    found = done.stdout.strip()
    if not re.fullmatch(rb"[+-]?[0-9]+", found):
        first = (found or done.stderr.strip()).split(b"\n")[0].decode("utf-8", "replace")
        raise Stop(1, "not one number (exit %d): %s" % (done.returncode, first))
    if done.returncode != 0:
        warn("note: the command exited %d" % done.returncode)
    line = "%s (from `%s`)" % (found.decode("ascii"), shown(command))
    with locked(run.work), open(run.path("counts.md"), "ab") as handle:
        handle.write(os.fsencode(line) + b"\n")
    say(line)
    return 0


# stamp

def cmd_stamp(run):
    opening = run.args.open is not None
    step = run.args.open if opening else run.args.close
    task = run.args.task or "-"
    if (step in open_steps(run.work, task)) == opening:
        raise Stop(1, "%s is %s for task %s" % (step, "already open" if opening else "not open", task))
    if not stamp(run.work, task, step, "open" if opening else "close"):
        return 1
    say("stamp: %s %s (task %s)" % ("opened" if opening else "closed", step, task))
    return 0


# times

def read_stamps(work):
    """(seconds, task, step, event, took, detail) for each line that reads as a stamp."""
    rows = []
    for line in read_bytes(os.path.join(work, "stamps.tsv")).decode("utf-8", "replace").split("\n")[1:]:
        fields = line.split("\t")
        try:
            at = datetime.strptime(fields[0], "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)
            rows.append((at.timestamp(), fields[1], fields[2], fields[3], float(fields[4]), fields[5]))
        except (ValueError, IndexError):
            continue
    return rows


def covered(spans, start, end):
    """The seconds of [start, end] that the spans cover, each moment counted once."""
    total, reached = 0.0, start
    for opened, closed in sorted(spans):
        opened, closed = max(opened, reached), min(closed, end)
        if closed > opened:
            total += closed - opened
            reached = closed
    return total


def median(values):
    ordered = sorted(values)
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2


def task_times(rows, n):
    """One task's figures; None stands for a figure that a step still open leaves unknown."""
    mine = [row for row in rows if row[1] == n]
    calls = [row for row in mine if row[3] == "call"]
    start = next(at for at, _, step, _, _, detail in calls if step == "base" and detail == "exit=0")
    ends = [row[0] for row in calls if row[2] == "log" and row[5] == "complete exit=0"]
    opened, spans = {}, {}
    for at, _, step, event, _, _ in mine:
        if event == "open":
            opened[step] = at
        elif event == "close" and step in opened:
            spans.setdefault(step, []).append((opened.pop(step), at))
    gate = sum(row[4] for row in calls if row[2] == "gate" and row[5].startswith("ran "))
    figures = {"Gate": gate, "Working": None, "Session alone": None}
    for step in COLUMNS:
        figures[step] = None if step in opened else sum(b - a for a, b in spans.get(step, []))
    present = {step for step in COLUMNS if step in spans and step not in opened}
    if ends:
        end = ends[-1]
        if "owner" not in opened:
            figures["Working"] = end - start - covered(spans.get("owner", []), start, end)
        if not opened:
            every = [span for found in spans.values() for span in found]
            figures["Session alone"] = end - start - covered(every, start, end)
    return figures, present


def ruling_tags(log_lines, about):
    """The tags of each ruling filed under `about`: `run`, or `Task N`."""
    wanted = re.compile(r"- Ruling \(%s[),].*\[([^\]]*)\]\s*\Z" % about)
    found = (wanted.match(line) for line in log_lines)
    return [[tag.strip() for tag in match.group(1).split(";")] for match in found if match]


def plan_tags(log_lines, about):
    return [tags for tags in ruling_tags(log_lines, about) if "plan" in tags]


def time_table(rows, log_lines):
    """The table and the lines under it."""
    numbers = sorted({row[1] for row in rows if row[1].isdigit() and row[2] == "base"
                      and row[3] == "call" and row[5] == "exit=0"}, key=int)
    if not numbers:
        raise Stop(1, "no task has a base stamp: nothing to time")
    tasks = {n: task_times(rows, n) for n in numbers}
    columns = ("Working", "Gate") + COLUMNS + ("Session alone",)
    counts = ("Fix rounds", "Plan rulings", "Misread tests")
    for n, (figures, _) in tasks.items():
        complete = [line for line in log_lines if line.startswith("- Task %s: complete (" % n)]
        figures["Fix rounds"] = None
        if complete:
            # Right after the gate's code, where `log --complete` puts it; the rest is free text.
            rounds = re.match(r"[^;]*\(from [^;]*; gate exit [^;]*; fix rounds: ([0-9]+);", complete[-1])
            figures["Fix rounds"] = int(rounds.group(1)) if rounds else 0
        figures["Plan rulings"] = len(plan_tags(log_lines, "Task " + n))
        figures["Misread tests"] = sum("misread" in tags for tags in ruling_tags(log_lines, "Task " + n))

    def cell(figures, column):
        value = figures[column]
        if value is None:
            return "-" if column == "Fix rounds" else "open"
        return "%g" % value if column in counts else "%d" % round(value)

    def row(label, cells):
        return "| " + " | ".join([label] + cells) + " |"

    heads = columns + counts
    table = [row("Task", list(heads)), row("---", ["---"] * len(heads))]
    table += [row(n, [cell(tasks[n][0], column) for column in heads]) for n in numbers]
    middle = {}
    for column in heads:
        known = [figures[column] for figures, _ in tasks.values() if figures[column] is not None]
        middle[column] = median(known) if known else None
    table.append(row("median", [cell(middle, column) for column in heads]))

    done = [figures["Working"] for figures, _ in tasks.values() if figures["Working"] is not None]
    if done:
        under = ["Median working seconds per task: %d (%d to %d), %d tasks."
                 % (round(median(done)), round(min(done)), round(max(done)), len(done))]
    else:
        under = ["Median working seconds per task: no completed task."]
    merged = [found.group(1) for found in (re.match(r"- qa pass:.*\b([0-9]+) after merging", line)
                                           for line in log_lines) if found]
    under.append("Findings in the final qa pass, after merging: %s." % (merged[-1] if merged else "not run"))
    # The table's rows are tasks, so a ruling filed under run is counted here.
    of_run = len(plan_tags(log_lines, "run"))
    if of_run:
        total = of_run + sum(figures["Plan rulings"] for figures, _ in tasks.values())
        under.append("Plan rulings in all: %d, %d of them under run." % (total, of_run))
    for n in numbers:
        figures, present = tasks[n]
        for step in COLUMNS:
            others = [tasks[m][0][step] for m in numbers if m != n and step in tasks[m][1]]
            if step in present and len(others) >= 2 and figures[step] > 2 * median(others):
                under.append("slow: Task %s, %s, %ds (median of the others %ds)"
                             % (n, step, round(figures[step]), round(median(others))))
    return table + [""] + under


def cmd_times(run):
    if not run.args.write:
        return make_times(run)
    with locked(run.work):
        return make_times(run)


def make_times(run):
    rows = read_stamps(run.work)
    log = BuildLog(run)
    held = [line.decode("utf-8", "replace") for block in load_held(run.work).values()
            for part in (PROGRESS, DECISIONS) for line in block[part]]
    text = time_table(rows, log.text() + held)
    for line in text:
        say(line)
    if not run.args.write:
        return 0
    new = [line.encode("utf-8") for line in ["### " + TIMES, ""] + text]
    old, retro = log.find(TIMES), log.find("Retro")
    if old:
        log.put(old[0], log.last_text(*old), new)
    elif retro:
        at = retro[0]
        log.put(at, at, ([b""] if log.lines[at - 1].strip() else []) + new + [b""])
    else:
        at = log.last_text(*log.bounds())
        log.put(at, at, [b""] + new)
    say("times: %s %s" % (shown(log.name), "changed" if log.save() else "unchanged"))
    return 0


# lint

def text_lines(data):
    """(text, whether it is inside a fence or is a fence line) for each line."""
    lines = [line.rstrip(b"\r") for line in data.split(b"\n")]
    found, before = [], False
    for line, fenced in fenced_lines(lines):
        found.append((line.decode("utf-8", "replace"), fenced or before))
        before = fenced
    return found


def heading_of(line, fenced):
    found = None if fenced else re.match(r"(#+)[ \t]+(.*?)[ \t]*\Z", line)
    return (len(found.group(1)), found.group(2)) if found else None


def section_lines(lines, title):
    """The lines under each heading whose title matches, to the next heading as high."""
    out, depth = [], 0
    for line, fenced in lines:
        head = heading_of(line, fenced)
        if head and depth and head[0] <= depth:
            depth = 0
        if head and not depth and re.match(title, head[1]):
            depth = head[0]
        elif depth:
            out.append((line, fenced))
    return out


def field(name):
    """A field line: the name, bold or plain, and a colon. Group 1 is the rest."""
    return re.compile(r"\s*(?:-\s+)?(?:\*\*%s:\*\*|\*\*%s\*\*\s*:|%s\s*:)(.*)\Z" % (name, name, name))


def indent_of(line):
    return len(line) - len(line.lstrip())


def item(lines, i):
    """Line i and the lines indented under it, as one string."""
    parts = [lines[i][0].strip()]
    for line, fenced in lines[i + 1:]:
        if fenced or not line.strip() or indent_of(line) <= indent_of(lines[i][0]):
            break
        parts.append(line.strip())
    return " ".join(parts)


def plan_tasks(lines):
    """[(number, [(line, fenced), ...])] in the plan's order."""
    tasks, depth = [], 0
    for line, fenced in lines:
        head = heading_of(line, fenced)
        if head:
            found = re.match(r"Task[ \t]+([0-9]+)(?![0-9])", head[1])
            if found:
                depth = head[0]
                tasks.append((found.group(1), []))
                continue
            if head[0] <= depth:
                depth = 0
        if depth:
            tasks[-1][1].append((line, fenced))
    return tasks


def ids_in(text, section):
    """The AC ids in the text, without those marked as another design section's."""
    return [found.group(2) for found in re.finditer(r"(?:§\s*([0-9]+)\s+)?\b(AC-[0-9]+)\b", text)
            if found.group(1) in (None, section)]


def covers_ids(lines, i, value, section):
    """The ids on a Covers line, on its wrapped lines, and at the start of each item under it."""
    none = value.lower().startswith("none")
    found = [] if none else ids_in(value, section)
    head = lines[i][0]
    bulleted = head.lstrip().startswith("-")
    items = False
    for line, fenced in lines[i + 1:]:
        bare = line.strip()
        if not bare or fenced:
            continue
        bullet = re.match(r"-\s+((?:§\s*[0-9]+\s+)?AC-[0-9]+)", bare)
        if indent_of(line) <= indent_of(head) and (bulleted or not bullet):
            break
        if bullet:
            found += ids_in(bullet.group(1), section)
        items = items or bare.startswith("-")
        if value and not none and not items:
            found += ids_in(bare, section)
    return found


def done_when(path, shown_as, section):
    """The ids of the design section's Done when that aren't marked dropped, and all of them."""
    try:
        with open(path, "rb") as handle:
            lines = text_lines(handle.read())
    except OSError:
        raise Stop(2, "can't read the design: %s" % shown_as)
    wanted = r"(?:§[ \t]*|Section[ \t]+)?%s(?![0-9]|\.[0-9])" % section
    heads = [(head[0], i) for i, head in enumerate(heading_of(*line) for line in lines)
             if head and re.match(wanted, head[1])]
    if not heads:
        raise Stop(2, "no section %s in the design: %s" % (section, shown_as))
    level, start = min(heads)
    end = start + 1
    while end < len(lines) and not (heading_of(*lines[end]) or (level + 1,))[0] <= level:
        end += 1
    part = section_lines(lines[start + 1:end], r"Done when")
    live, every = [], []
    for i, (line, fenced) in enumerate(part):
        found = None if fenced else re.match(r"\s*-\s+(?:\*\*)?(AC-[0-9]+)(.*)", line)
        if found:
            rest = item(part, i).split(found.group(1), 1)[1]
            every.append(found.group(1))
            # Only a mark at the item's start: its own words may speak of things dropped.
            if not re.match(r"(?i)\W*[(\[]\s*dropped\b|\W*dropped(?=\s*(?:[:;,.)\]]|[0-9]{4}-|\Z))", rest):
                live.append(found.group(1))
    return live, every


def find_design(run, lines):
    """(path, name as printed, section), from the options or the plan's Source of truth line."""
    args = run.args
    if (args.design is None) != (args.section is None):
        raise Stop(2, "--design and --section go together")
    if args.design is not None:
        return args.design, args.design, args.section
    for i, (line, fenced) in enumerate(lines):
        if not fenced and field("Source of truth").match(line):
            found = re.search(r"`([^`]+\.md)`\s*,?\s*(?:§\s*|section\s+)([0-9]+)", item(lines, i))
            if found:
                return os.path.join(run.top, found.group(1)), found.group(1), found.group(2)
            break
    return None


def task_faults(number, body, earlier, section, has_ids):
    """(the faults in a task's fields, the ids it covers)."""
    faults, values = [], {}
    for name in ("Files", "Verify", "Needs", "Weight", "Covers"):
        for i, (line, fenced) in enumerate(body):
            found = None if fenced else field(name).match(line)
            if found:
                values[name] = (i, found.group(1).strip())
                break
        else:
            if name != "Covers" or has_ids:
                faults.append("no %s line" % name)
    if "Needs" in values:
        needs = values["Needs"][1]
        if not re.fullmatch(r"none|Task [0-9]+(?:, Task [0-9]+)*", needs):
            faults.append("Needs is neither none nor a list of tasks: %s" % needs)
        else:
            faults += ["Needs Task %s, which isn't an earlier task" % other
                       for other in re.findall(r"[0-9]+", needs) if other not in earlier]
    if "Weight" in values and values["Weight"][1] not in ("words", "contract", "foundation"):
        faults.append("Weight is %s, not words, contract or foundation" % values["Weight"][1])
    ids = covers_ids(body, *values["Covers"], section) if "Covers" in values else []
    return ["Task %s: %s" % (number, fault) for fault in faults], ids


def label_faults(number, body, checked, used):
    faults = []
    for i, (line, fenced) in enumerate(body):
        found = None if fenced else re.match(r"\s*(?:-\s+)?(?:\*\*)?(Break(?=\s+B)|Guard(?=\s+G))\s+([BG][0-9]+):", line)
        if not found:
            continue
        kind, label = found.groups()
        name = "Task %s: %s %s" % (number, kind, label)
        if label in used:
            faults.append(name + " is used twice")
            continue
        used.add(label)
        if checked is not None:
            value = re.compile(r"\s*(?:-\s+)?%s:\s+(?:worked out:|not tried:|ran )" % label)
            if not any(value.match(other) for other, inside in checked if not inside):
                faults.append(name + " has no line in Checked Values")
        if kind == "Break" and "; should fail: " not in item(body, i):
            faults.append(name + " has no '; should fail: ' part")
    return faults


def path_fault(lines):
    """A path on one machine, inside a fence or backticks, in a plan with no Checkout: line."""
    if any(not fenced and field("Checkout").match(line) for line, fenced in lines):
        return []
    for at, (line, fenced) in enumerate(lines, 1):
        spans = [line] if fenced else [found.group(2) for found in re.finditer(r"(`+)(.+?)\1", line)]
        for span in spans:
            found = MACHINE_PATH.search(re.sub(r"<[\w .-]+>", "X", span))
            if found:
                return ["line %d: %s is on one machine, and the plan has no Checkout: line" % (at, found.group())]
    return []


def record_plan(run):
    """Keep the plan and git, so that the build log can be written before the first base."""
    plan = plan_as_recorded(run, run.args.plan)
    with locked(run.work):
        state = run.state() or new_state(run.git_name)
        state.update(git=run.git_name, plan=plan)
        save_state(run.work, state)


def cmd_lint(run):
    try:
        with open(run.args.plan, "rb") as handle:
            lines = text_lines(handle.read())
    except OSError:
        raise Stop(2, "can't read the plan: %s" % run.args.plan)
    record_plan(run)
    design = find_design(run, lines)
    live, every, unread = [], [], None
    if design:
        try:
            live, every = done_when(*design)
        except Stop as error:
            unread = "design: %s: ids not checked" % error.message
    section = design[2] if design else None
    has_checked = any(re.match(r"(?:[0-9]+\.\s+)?Checked Values\Z", (heading_of(*line) or (0, ""))[1])
                      for line in lines)
    checked = section_lines(lines, r"(?:[0-9]+\.\s+)?Checked Values\Z") if has_checked else None

    tasks = plan_tasks(lines)
    faults = [] if tasks else ["no tasks: no 'Task N' heading"]
    earlier, used, covered_ids = set(), set(), set()
    for number, body in tasks:
        found, ids = task_faults(number, body, earlier, section, bool(every))
        faults += found + label_faults(number, body, checked, used)
        covered_ids.update(ids)
        earlier.add(number)
    if not has_checked:
        faults.append("no Checked Values heading")
    faults += path_fault(lines)
    for line, fenced in section_lines(lines, r"(?:[0-9]+\.\s+)?Testing Strategy\Z"):
        found = None if fenced else re.match(
            r"\s*(?:-\s+)?(?:§\s*([0-9]+)\s+)?(AC-[0-9]+):\s+(?:dropped\b|later:\s+\S)", line)
        if found and found.group(1) in (None, section):
            covered_ids.add(found.group(2))
    faults += ["%s: on no Covers line" % ac for ac in live if ac not in covered_ids]
    if unread:
        faults.append(unread)

    if not design:
        say("no design named: ids not checked")
    for fault in faults:
        say(fault)
    say("lint: %d faults" % len(faults) if faults else "lint: no faults")
    return 1 if faults else 0


# break-run

def load_breaks(work):
    """Each recorded file and the SHA-256 it had."""
    path = os.path.join(work, "break.json")
    try:
        data = read_bytes(path, None)
        files = {} if data is None else json.loads(data)["files"]
        if not isinstance(files, dict):
            raise ValueError("no files")
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise Stop(2, "can't read the record: %s: %s" % (path, error))
    return files


def file_hash(path):
    """The file's SHA-256, or None when it can't be read."""
    try:
        with open(path, "rb") as handle:
            return hashlib.sha256(handle.read()).hexdigest()
    except OSError:
        return None


def break_start(run, files):
    new = {}
    for name in run.args.start:
        path = os.path.abspath(name)
        if path in files or path in new:
            raise Stop(1, "already recorded: %s" % shown(name))
        new[path] = file_hash(path)
        if new[path] is None:
            raise Stop(2, "can't read the file: %s" % shown(name))
    files.update(new)
    write_json(os.path.join(run.work, "break.json"), {"v": 1, "files": files})
    say("break-run: recorded %d files" % len(new))
    return 0


def break_command(run, files):
    command = run.args.run
    if not files:
        raise Stop(2, "nothing recorded: run break-run --start first")
    for word in re.split(r"[\s;&|()<>`'\"]+", command):
        if word.split("=", 1)[0] in STOP_FLAGS:
            raise Stop(2, "%s stops at the first failure: a break run shows every test it turns red" % word)
    if all(file_hash(path) == value for path, value in files.items()):
        raise Stop(1, "every recorded file is as it was: nothing is broken")
    if "{build}" in command:
        build = os.path.join(os.path.abspath(run.work), "break-build")
        # Inside quotes of the command's own, the quoting added here would become part of the name.
        if shlex.quote(build) != build and re.search(r"""["']\{build\}|\{build\}["']""", command):
            raise Stop(2, "{build} goes in unquoted: the path needs quoting, and the helper adds it")
        os.makedirs(build, exist_ok=True)
        command = command.replace("{build}", shlex.quote(build))
    timeout = run.args.timeout or BREAK_TIMEOUT
    code, _, tail = run_command(run, command, timeout)
    put(tail)
    if code is None:
        say("break exit=124 (timed out after %gs)" % timeout)
        return 124
    say("break exit=%d" % code)
    return code


def break_end(run, files):
    if not files:
        raise Stop(1, "nothing recorded: there is nothing to check")
    differ = [shown(path) for path, value in sorted(files.items()) if file_hash(path) != value]
    if differ:
        raise Stop(1, "not as recorded:" + "".join("\n  " + name for name in differ))
    os.remove(os.path.join(run.work, "break.json"))
    say("break-run: %d files as recorded" % len(files))
    return 0


def break_clear(run):
    build = os.path.join(run.work, "break-build")
    if os.path.islink(build):
        raise Stop(1, "not removed: %s is a link" % shown(build))
    if not os.path.isdir(build):
        raise Stop(1, "no build folder: %s" % shown(build))
    shutil.rmtree(build)
    say("break-run: removed %s" % shown(build))
    return 0


def cmd_break_run(run):
    if run.args.clear:
        return break_clear(run)
    files = load_breaks(run.work)
    if run.args.start:
        return break_start(run, files)
    if run.args.run is not None:
        return break_command(run, files)
    return break_end(run, files)


# copy, copy --bring and drop

def refuse_git_variables():
    """With one of these set, git would work on the main tree's index from inside the copy."""
    found = [name for name, there in (("GIT_DIR", "GIT_DIR" in os.environ),
                                      ("GIT_WORK_TREE", "GIT_WORK_TREE" in os.environ),
                                      ("GIT_INDEX_FILE", "GIT_INDEX_FILE" in os.environ)) if there]
    if found:
        raise Stop(2, "unset %s first: git would use it inside the copy" % ", ".join(found))


def copy_places(run):
    """(the copies folder, the task's copy, the copy's git folder)."""
    copies = os.path.abspath(run.path("copies"))
    folder = os.path.join(copies, "task-" + run.args.n)
    return copies, folder, folder + ".git"


def copy_git(run, folder, *args, index=None):
    """git's stdout, with the copy's own git folder and work tree named. With `index`, that
    file stands in for the copy's index, and the copy's config can't turn the comparing of
    modes or links off."""
    settings = () if index is None else ("-c", "core.filemode=true", "-c", "core.symlinks=true",
                                         "-c", "diff.autoRefreshIndex=true")
    done = run_git(run.git_name, ("--git-dir", folder + ".git", "--work-tree", folder, *settings, *args),
                   folder, index=index)
    if done.returncode != 0:
        reason = done.stderr.decode("utf-8", "replace").strip()
        raise Stop(1, "git %s failed in the copy (exit %d): %s" % (args[0], done.returncode, reason))
    return done.stdout


def differences(run, folder, tree):
    """The names that differ in the copy from the recorded tree, and those it doesn't hold.

    Read through a new index made from the tree: the copy's own index can mark a file as not
    to be looked at, and an edit would then not show.
    """
    scratch = tempfile.mkdtemp(prefix=".index-", dir=os.path.abspath(run.work))
    try:
        index = os.path.join(scratch, "index")
        copy_git(run, folder, "read-tree", tree, index=index)
        differ = split0(copy_git(run, folder, "diff", "--name-only", "--no-renames", "-z", tree, index=index))
        others = split0(copy_git(run, folder, "ls-files", "-o", "--exclude-standard", "-z", index=index))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return differ + others


def is_ignored(run, name, folder=None):
    """Whether the ignore rules of the main tree, or of the copy at `folder`, cover this name."""
    # The ./ keeps a name that starts with a colon from being read as pathspec magic.
    path = b"./" + name
    if folder:
        done = run_git(run.git_name, ("--git-dir", folder + ".git", "--work-tree", folder,
                                      "check-ignore", "-q", "--no-index", "--", path), folder)
    else:
        done = run_git(run.git_name, ("check-ignore", "-q", "--no-index", "--", path), run.top)
    if done.returncode not in (0, 1):
        reason = done.stderr.decode("utf-8", "replace").strip()
        raise Stop(1, "git check-ignore failed (exit %d): %s" % (done.returncode, reason))
    return done.returncode == 0


def way_fault(top, name):
    """What stands in the way of the folders this name goes in, under `top`, or None."""
    path = top
    for part in name.split(b"/")[:-1]:
        path = os.path.join(path, part)
        if os.path.islink(path):
            return "reached through a link"
        if not os.path.lexists(path):
            break
        if not os.path.isdir(path):
            return "a file stands on the way to it"
    return None


def name_fault(run, name, listed):
    """Why this name can't take a new file in the main tree, or None."""
    parts = name.split(b"/")
    if os.path.isabs(name) or any(part in (b"", b".", b"..") for part in parts):
        return "not a path from the top folder"
    if run.in_work(name):
        return "in the work folder"
    if any(part.lower() == b".git" for part in parts):
        return "in a .git folder"
    top = os.fsencode(run.top)
    fault = way_fault(top, name)
    if fault:
        return fault
    if name in listed:
        return "git lists it"
    if os.path.lexists(os.path.join(top, name)):
        return "something stands there"
    if is_ignored(run, name):
        return "git ignores it"
    return None


def named(faults):
    """The lines of a refusal: each name with its reason."""
    return "".join("\n  %s: %s" % (shown(name), why) for name, why in faults)


def leaves_top(top, name):
    """Whether following the link at this name is ever taken out of the top folder, by an
    absolute target or by a step above it. A way out and back in counts: from the copy it
    would lead somewhere else."""
    done, left, hops = [], name.split(b"/"), 0
    while left:
        part = left.pop(0)
        if part in (b"", b"."):
            continue
        if part == b"..":
            if not done:
                return True
            done.pop()
            continue
        path = os.path.join(top, *done, part)
        if not os.path.islink(path):
            done.append(part)
            continue
        target = os.readlink(path)
        hops += 1
        if hops > 40 or os.path.isabs(target):
            return True
        left = target.split(b"/") + left
    return False


def copy_sources(run):
    """((name, mode, link target) for each file git lists, (name, reason) for each that
    can't be copied). A link has no mode; a file has no target."""
    top = os.fsencode(run.top)
    found, faults = [], {}
    for item in split0(run.git("ls-files", "-s", "-z")):
        meta, name = item.split(b"\t", 1)
        mode, _, stage = meta.split()
        path = os.path.join(top, name)
        if stage != b"0":
            faults[name] = "an unmerged entry"
        elif mode == b"160000":
            faults[name] = "a submodule"
        elif way_fault(top, name):
            faults[name] = way_fault(top, name)
        else:
            try:
                now = os.lstat(path).st_mode
            except (FileNotFoundError, NotADirectoryError):
                faults[name] = "listed by git and not on disk"
                continue
            if stat.S_ISLNK(now):
                if leaves_top(top, name):
                    faults[name] = "a link that is absolute or leads outside the top folder"
                else:
                    found.append((name, None, os.readlink(path)))
            elif stat.S_ISREG(now):
                found.append((name, 0o755 if now & stat.S_IXUSR else 0o644, None))
            else:
                faults[name] = "not a file or a link"
    return found, sorted(faults.items())


def new_file(path, data, mode):
    """Write a file that isn't there yet, with this mode whatever the umask."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as handle:
        os.fchmod(handle.fileno(), mode)
        handle.write(data)


def fill_copy(run, folder, sources):
    """Write the files, give the copy a git of its own, and return the id of its tree."""
    top, into = os.fsencode(run.top), os.fsencode(folder)
    for name, mode, target in sources:
        path = os.path.join(into, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if target is None:
            with open(os.path.join(top, name), "rb") as handle:
                new_file(path, handle.read(), mode)
        else:
            os.symlink(target, path)
    run.git("init", "-q", "--template=", "--separate-git-dir", folder + ".git", folder)
    exclude = os.path.join(top, run.git("rev-parse", "--git-path", "info/exclude").rstrip(b"\n"))
    if os.path.isfile(exclude):
        os.makedirs(os.path.join(folder + ".git", "info"), exist_ok=True)
        shutil.copyfile(exclude, os.fsencode(os.path.join(folder + ".git", "info", "exclude")))
    # -f: a tracked file that an ignore rule covers is listed, so it belongs in the tree.
    copy_git(run, folder, "add", "-A", "-f")
    return copy_git(run, folder, "write-tree").strip().decode("ascii")


FILES_LINE = re.compile(r"\s*(?:[-*+]\s+)?(?:\*\*Files:\*\*|\*\*Files\*\*\s*:|Files\s*:)")
# A line that starts the next field of a task: any bold name with a colon, or one of the plan's own in plain text.
NEXT_FIELD = re.compile(r"\s*(?:[-*+]\s+)?(?:\*\*[A-Z][^*`/.]*(?::\*\*|\*\*\s*:)"
                        r"|(?:What to do|Verify|Needs|Weight|Covers|Builder)\s*:)")


def files_text(body, i):
    """A Files line, what is indented under it, and the list that follows it."""
    base = indent_of(body[i][0])
    parts, gap = [body[i][0]], False
    for line, fenced in body[i + 1:]:
        if fenced:
            continue
        if not line.strip():
            gap = True
            continue
        deeper = indent_of(line) > base
        entry = re.match(r"\s*(?:[-*+]|[0-9]+\.)\s", line)
        if heading_of(line, fenced) or (not deeper and NEXT_FIELD.match(line)):
            break
        # after a blank line only a list goes on; before one, a wrapped line does too
        if not deeper and (indent_of(line) < base if entry else gap or indent_of(line) < base):
            break
        parts.append(line)
        gap = False
    return " ".join(part.strip() for part in parts)


def refuse_planned(run, names):
    """A test file a task's Files line names is its builder's to write, not the tester's."""
    plan = run.plan_name()
    if not plan:
        return None
    try:
        with open(os.path.join(run.top, plan), "rb") as handle:
            tasks = plan_tasks(text_lines(handle.read()))
    except OSError:
        raise Stop(2, "can't read the plan: %s" % plan)
    listed = []
    for number, body in tasks:
        for i, (line, fenced) in enumerate(body):
            if not fenced and FILES_LINE.match(line):
                listed.append((number, files_text(body, i)))
    for name in names:
        # the whole path, so a longer name that ends or starts the same way is another file
        whole = r"(?<![\w./-])(?:\./)?%s(?![\w/-]|\.\w)" % re.escape(os.fsdecode(name))
        for number, text in listed:
            if re.search(whole, text):
                raise Stop(1, "copy: %s is named by the plan's Files (Task %s): pick a new name"
                              % (shown(name), number))


def make_copy(run):
    n = run.args.n
    base = run.recorded_base(n)
    head = run.git("rev-parse", "HEAD").strip()
    if head != run.git("rev-parse", "--verify", base + "^{commit}").strip():
        raise Stop(1, "HEAD is %s, not Task %s's recorded base %s: something was committed. No copy"
                      % (head.decode()[:len(base)], n, base))
    check_clean(run, run.plan_name())
    if run.work_name is not None:
        listed = split0(run.git("ls-files", "-o", "--exclude-standard", "-z"))
        listed = [name for name in listed if run.in_work(name)]
        if listed:
            raise Stop(1, "git would list the work folder's files: ignore it, or put it under the git "
                          "directory:" + "".join("\n  " + shown(name) for name in listed))
    copies, folder, git_dir = copy_places(run)
    if os.path.islink(copies):
        raise Stop(1, "no copy: %s is a link" % shown(copies))
    if os.path.lexists(folder) or os.path.lexists(git_dir):
        raise Stop(1, "there is a copy for Task %s already, or part of one: run drop %s first" % (n, n))

    names = [os.fsencode(name) for name in run.args.paths]
    listed = set(split0(run.git("ls-files", "-z")))
    faults = []
    for i, name in enumerate(names):
        if name in names[:i]:
            why = "named twice"
        elif any(name.startswith(other + b"/") for other in names):
            why = "inside another named file"
        else:
            why = name_fault(run, name, listed)
        if why:
            faults.append((name, why))
    if faults:
        raise Stop(1, "no copy: these can't be new files:" + named(faults))
    refuse_planned(run, names)
    sources, faults = copy_sources(run)
    if faults:
        raise Stop(1, "no copy: these can't be copied:" + named(faults))

    os.makedirs(copies, exist_ok=True)
    # Outside the try: what another call made is not this one's to remove.
    os.mkdir(folder)
    try:
        tree = fill_copy(run, folder, sources)
        with locked(run.work):
            state = run.state()
            task_entry(state, n)["copy"] = {"files": run.args.paths, "tree": tree, "brought": False}
            save_state(run.work, state)
            if "test-copy" not in open_steps(run.work, n):
                stamp(run.work, n, "test-copy", "open")
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        shutil.rmtree(git_dir, ignore_errors=True)
        raise
    say("copy: %s (%d files)" % (shown(folder), len(sources)))
    return 0


def bring(run):
    """Every check comes before the first write; the lock is held from the first to the last."""
    n = run.args.n
    state = run.state()
    made = state["tasks"].get(n, {}).get("copy") if state else None
    copies, folder, git_dir = copy_places(run)
    if not made or any(os.path.islink(path) or not os.path.isdir(path) for path in (copies, folder, git_dir)):
        raise Stop(1, "no copy for Task %s: run copy %s -- FILE... first" % (n, n))
    if made["brought"]:
        raise Stop(1, "Task %s's files were brought already: drop %s removes the copy" % (n, n))
    names = [os.fsencode(name) for name in made["files"]]
    tree = made["tree"]
    held = set(split0(copy_git(run, folder, "ls-tree", "-r", "-z", "--name-only", tree)))
    # Measured against the tree: a commit or a mark in the copy's index hides nothing.
    differ = differences(run, folder, tree)
    faults = [(name, "differs from the base in the copy") for name in sorted(set(differ) & held)]

    top, there = os.fsencode(run.top), os.fsencode(folder)
    listed = set(split0(run.git("ls-files", "-z")))
    found = []
    for name in names:
        path = os.path.join(there, name)
        why = way_fault(there, name)
        if not why:
            try:
                mode = os.lstat(path).st_mode
            except (FileNotFoundError, NotADirectoryError):
                why = "isn't in the copy"
            else:
                if not stat.S_ISREG(mode):
                    why = "a link or a folder in the copy, not a file"
                elif is_ignored(run, name, folder):
                    why = "git ignores it in the copy"
        if why:
            faults.append((name, why))
        taken = name_fault(run, name, listed)
        if taken:
            faults.append((name, "in the main tree: " + taken))
        if not why and not taken:
            with open(path, "rb") as handle:
                found.append((name, handle.read(), 0o755 if mode & stat.S_IXUSR else 0o644))
    if faults:
        raise Stop(1, "nothing is brought:" + named(faults))
    left = sorted(name for name in set(differ) - held - set(names)
                  if os.path.lexists(os.path.join(there, name)))

    for i, (name, data, mode) in enumerate(found):
        try:
            path = os.path.join(top, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            new_file(path, data, mode)
        except OSError as error:
            raise Stop(1, "a write failed: %s\nbrought: %s\nnot brought: %s (the first of these may be "
                          "there in part)" % (error, ", ".join(shown(other) for other in names[:i]) or "none",
                                              ", ".join(shown(other) for other in names[i:])))
    made["brought"] = True
    save_state(run.work, state)
    if "test-copy" in open_steps(run.work, n):
        stamp(run.work, n, "test-copy", "close")
    for name in names:
        say("brought " + shown(name))
    for name in left:
        say("left " + shown(name))
    say("copy: brought %d files, left %d" % (len(names), len(left)))
    return 0


def cmd_copy(run):
    refuse_git_variables()
    if not run.args.bring:
        return make_copy(run)
    with locked(run.work):
        return bring(run)


def cmd_drop(run):
    with locked(run.work):
        return drop(run)


def drop(run):
    n = run.args.n
    copies, folder, git_dir = copy_places(run)
    links = [path for path in (copies, folder, git_dir) if os.path.islink(path)]
    if links:
        raise Stop(1, "nothing removed: a link: " + ", ".join(shown(path) for path in links))
    there = [path for path in (folder, git_dir) if os.path.lexists(path)]
    if not there:
        raise Stop(1, "no copy for Task %s: nothing to remove" % n)
    state = run.state()
    made = state["tasks"].get(n, {}).get("copy") if state else None
    if made and not made["brought"]:
        for name in made["files"]:
            if os.path.lexists(os.path.join(folder, name)):
                say("not brought: " + shown(name))
    failed = []
    for path in there:
        try:
            if os.path.isdir(path):
                shutil.rmtree(path)
            else:
                os.remove(path)
        except OSError as error:
            failed.append("\n  %s: %s" % (shown(error.filename or path), error.strerror or error))
    if failed:
        raise Stop(1, "not removed:" + "".join(failed))
    if made:
        del state["tasks"][n]["copy"]
        save_state(run.work, state)
    if "test-copy" in open_steps(run.work, n):
        stamp(run.work, n, "test-copy", "close")
    say("drop: removed " + shown(folder))
    return 0


# The command line

COMMANDS = {
    "base": cmd_base,
    "brief": cmd_brief,
    "fingerprint": cmd_fingerprint,
    "package": cmd_package,
    "before": cmd_before,
    "after": cmd_after,
    "gate": cmd_gate,
    "ruling": cmd_ruling,
    "log": cmd_log,
    "count": cmd_count,
    "stamp": cmd_stamp,
    "times": cmd_times,
    "lint": cmd_lint,
    "break-run": cmd_break_run,
    "copy": cmd_copy,
    "drop": cmd_drop,
}
CREATES_WORK = ("base", "brief", "lint")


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
    base.add_argument("--resume", action="store_true", help="mid-task: don't ask for a clean tree")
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

    ruling = add("ruling", takes_n=False)
    ruling.add_argument("n", metavar="N", type=number_or_run)
    ruling.add_argument("text", metavar="TEXT", help="- reads standard input")
    ruling.add_argument("--rule", action="store_true", help="add it to rules.md too")
    ruling.add_argument("--replaces", type=number, metavar="K")
    ruling.add_argument("--plan-fix", action="store_true")
    ruling.add_argument("--misread", action="store_true")
    log = add("log", takes_n=False)
    log.add_argument("n", metavar="N", type=number_or_run)
    action = log.add_mutually_exclusive_group(required=True)
    action.add_argument("--note", metavar="LINE")
    action.add_argument("--progress", metavar="TEXT")
    action.add_argument("--complete", metavar="TEXT")
    action.add_argument("--flush", action="store_true")
    add("count", takes_n=False).add_argument("shell_command", metavar="COMMAND")
    step = add("stamp", takes_n=False).add_mutually_exclusive_group(required=True)
    step.add_argument("--open", choices=STEPS, metavar="STEP")
    step.add_argument("--close", choices=STEPS, metavar="STEP")
    add("times", takes_n=False).add_argument("--write", action="store_true", help="put it in the build log")
    lint = add("lint", takes_n=False)
    lint.add_argument("plan", metavar="PLAN")
    lint.add_argument("--git", help="the git to use for the rest of the run")
    lint.add_argument("--design", metavar="FILE")
    lint.add_argument("--section", type=number, metavar="N")
    breaks = add("break-run", takes_n=False)
    form = breaks.add_mutually_exclusive_group(required=True)
    form.add_argument("--start", nargs="+", metavar="FILE")
    form.add_argument("--run", metavar="CMD")
    form.add_argument("--end", action="store_true")
    form.add_argument("--clear", action="store_true")
    breaks.add_argument("--timeout", type=seconds_above_zero, metavar="S")
    add("copy").add_argument("--bring", action="store_true", help="bring the named files back")
    add("drop")
    return top


def parse(argv):
    """The arguments. Paths after `--` are package's and copy's own, and are taken off first."""
    paths = None
    if argv[:1] in (["package"], ["copy"]) and "--" in argv:
        split = argv.index("--")
        argv, paths = argv[:split], argv[split + 1:]
    top = parser()
    args = top.parse_args(argv)
    if paths == []:
        top.error("no path after --")
    if args.command == "copy":
        if args.bring and paths is not None:
            top.error("--bring takes no files: it brings the ones the copy was made with")
        if not args.bring and paths is None:
            top.error("copy takes the new files after --")
    args.paths = paths
    if args.command == "break-run" and args.timeout is not None and args.run is None:
        top.error("--timeout goes with --run")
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
