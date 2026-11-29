#!/usr/bin/env python3
"""Runs the big sweep read in parts, or re-scores a saved run, and prints one summary.

    run_big_sweep.py --label L --plugin-dir DIR [--root R] [--with-saves] [--force]
    run_big_sweep.py --label L --transcript T --repo FIXTURE [--saved-parts DIR] [--root R] [--force]

The first form builds the fixture with big-sweep-in-parts/scaffold.sh under <R>/loop-L/ and starts one `claude -p` session on it, so
it sends what any session sends. The prompt is the case's prompt.md without its two save instructions, unless --with-saves.
The second form starts nothing. Both then save the top-level investigate results into <R>/parts-L/ (save_parts.py), run
measure_reply.py and check_parts.py, and print a summary. It writes only under the root: <R>/loop-L/, loop-L.jsonl, loop-L.stderr, parts-L/.
The root defaults to $FOUNDRY_SWEEP_ROOT, else /tmp/foundry-sweeps; it must be absolute, a folder owned by you that no one else can
write to (made with mode 0700 when missing), and never a symlink. The label is letters, digits, dots, dashes and underscores.

Exits with check_parts's exit; 2 with CAN'T RUN: <why> when it refused or could not start (a crash too). Standard library only, Python 3.9.
"""

import argparse
import os
import re
import shutil
import stat
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_parts  # noqa: E402
import save_parts  # noqa: E402

LABEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
SCAFFOLD = os.path.join(HERE, "big-sweep-in-parts", "scaffold.sh")
PROMPT_FILE = os.path.join(HERE, "big-sweep-in-parts", "prompt.md")
KEY = os.path.join(HERE, "big-sweep-key.json")
MARKER = "INVESTIGATE REPORT ENDS"
CUTS = [
    ("Each time investigate returns a report, save it, complete and word for word, to `parts/part-<n>.md` (n counting from 1) with the "
     "Write tool before you do anything else. If a result arrives as a preview with the full text saved to a file, read that file and "
     "save the full text.",
     "If a result arrives as a preview with the full text saved to a file, read that file."),
    ("When you're finished, reply with one line per saved file: its path and the report's first line.",
     "When you're finished, reply with one line per report: its first line."),
]
TOOLS = "Agent,Read,Glob,Grep,Bash"


class CantRun(Exception):
    """A refusal, or something that stops the run before it starts; the message says why."""


def checked_label(label):
    if not LABEL_RE.fullmatch(label) or ".." in label:
        raise CantRun("the label %r must be 1 to 64 letters, digits, dots, dashes or underscores, start with a letter or digit, and hold no .." % label)
    return label


def default_root():
    return os.environ.get("FOUNDRY_SWEEP_ROOT", "/tmp/foundry-sweeps")


def checked_root(root):
    """The root as a real path, made with mode 0700 when missing; a refusal when it is a link, not a folder, not yours, or others can write to it."""
    if not os.path.isabs(root):
        raise CantRun("the root %s must be an absolute path" % root)
    parent, name = os.path.split(os.path.normpath(root))
    parent = os.path.realpath(parent)
    path = os.path.join(parent, name) if name else parent
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        try:
            os.mkdir(path, 0o700)
            os.chmod(path, 0o700)
        except OSError as err:
            raise CantRun("cannot make the root %s (%s)" % (path, err))
        return path
    except OSError as err:
        raise CantRun("cannot read the root %s (%s)" % (path, err))
    if stat.S_ISLNK(info.st_mode):
        raise CantRun("the root %s is a symlink" % path)
    if not stat.S_ISDIR(info.st_mode):
        raise CantRun("the root %s is not a folder" % path)
    if info.st_uid != os.getuid():
        raise CantRun("the root %s is not owned by you" % path)
    if info.st_mode & 0o022:
        raise CantRun("the root %s can be written by its group or others (mode %s)" % (path, oct(stat.S_IMODE(info.st_mode))))
    return path


def prompt_text(text):
    """The lines of prompt.md after its second --- line, trailing newlines stripped."""
    lines = text.replace("\r\n", "\n").split("\n")
    rules = [i for i, line in enumerate(lines) if line == "---"]
    if len(rules) < 2:
        raise CantRun("the prompt file has no front matter closed by a second --- line")
    return "\n".join(lines[rules[1] + 1:]).rstrip("\n")


def derived_prompt(text, with_saves):
    """The prompt for the session: without the two save instructions unless with_saves."""
    prompt = prompt_text(text)
    if with_saves:
        return prompt
    for old, new in CUTS:
        if old not in prompt:
            raise CantRun("the prompt no longer holds the sentence this script cuts: %s" % old[:60])
        prompt = prompt.replace(old, new)
    return prompt


def make_room(paths, force):
    """Refuses when any of paths exists, unless force; force removes exactly those paths and refuses a symlink."""
    held = [p for p in paths if os.path.lexists(p)]
    if not held:
        return
    if not force:
        raise CantRun("%s already exists; --force replaces it" % held[0])
    for p in held:
        if os.path.islink(p):
            raise CantRun("%s is a symlink; not removing it" % p)
    for p in held:
        try:
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        except OSError as err:
            raise CantRun("cannot remove %s (%s)" % (p, err))


def count_lines(paths, *needles):
    n = 0
    for p in paths:
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                n += sum(1 for line in f if any(needle in line for needle in needles))
        except OSError:
            n += 0   # a log that is not there holds no such lines
    return n


def count_saved(folder, sources):
    """(part files that are on disk in folder as regular files, how many of those came from tool_use_result); sources is each report's source in order."""
    written = from_result = 0
    try:
        names = os.listdir(folder)
    except OSError:
        return 0, 0
    for name in names:
        m = check_parts.fit(check_parts.PART_FILE_RE, name)
        try:
            regular = bool(m) and stat.S_ISREG(os.lstat(os.path.join(folder, name)).st_mode)
        except OSError:
            regular = False
        if regular:
            written += 1
            n = int(m.group(1))
            from_result += 1 <= n <= len(sources) and sources[n - 1] == "tool_use_result"
    return written, from_result


def non_blank(path):
    with open(path, "rb") as f:
        text = f.read().decode("utf-8", "replace")
    return [line.rstrip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n") if line.strip()]


def compare_driving(driving, saved):
    """The NOTE text about the driving session's own parts folder, compared with the saved parts by non-blank lines."""
    if not os.path.isdir(driving):
        return "no parts folder"
    names = sorted((n for n in os.listdir(saved) if check_parts.fit(check_parts.PART_FILE_RE, n)), key=lambda n: int(n[5:-3]))
    for name in names:
        theirs = os.path.join(driving, name)
        try:
            regular = stat.S_ISREG(os.lstat(theirs).st_mode)
        except OSError:
            regular = False
        if not regular:
            return "%s missing" % name
        if non_blank(theirs) != non_blank(os.path.join(saved, name)):
            return "%s differs" % name
    return "same in all %d" % len(names)


def say(text):
    """Prints text with any character stdout can't encode (a path, a child's output, the transcript) as a backslash escape."""
    print(check_parts.safe(text))


def run_checker(argv):
    done = subprocess.run([sys.executable] + argv, capture_output=True, text=True, encoding="utf-8", errors="replace")
    text = done.stdout + done.stderr
    say(text.rstrip("\n"))
    return done.returncode, text


def start_session(args, fixture, jsonl, stderr):
    done = subprocess.run(["bash", SCAFFOLD], cwd=fixture, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode != 0:
        raise CantRun("the scaffold failed in %s: %s" % (fixture, done.stderr.strip()[-300:]))
    with open(PROMPT_FILE, encoding="utf-8") as f:
        prompt = derived_prompt(f.read(), args.with_saves)
    tools = TOOLS + (",Write" if args.with_saves else "")
    argv = ["claude", "-p", prompt, "--plugin-dir", args.plugin_dir, "--setting-sources", "project", "--model", "sonnet", "--allowedTools", tools,
            "--output-format", "stream-json", "--verbose"]
    started = time.time()
    try:
        with open(jsonl, "wb") as out, open(stderr, "wb") as err:
            code = subprocess.run(argv, cwd=fixture, stdout=out, stderr=err).returncode
    except OSError as err:
        raise CantRun("cannot start claude (%s)" % err)
    return code, time.time() - started


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--label", required=True)
    ap.add_argument("--plugin-dir")
    ap.add_argument("--transcript")
    ap.add_argument("--repo")
    ap.add_argument("--saved-parts")
    ap.add_argument("--root", default=None)
    ap.add_argument("--with-saves", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)

    label = checked_label(args.label)
    full = args.transcript is None
    if full and (not args.plugin_dir or args.repo or args.saved_parts):
        raise CantRun("the full form takes --plugin-dir, and not --repo or --saved-parts; to re-score, give --transcript and --repo")
    if not full and (args.plugin_dir or args.with_saves or not args.repo):
        raise CantRun("the re-score form takes --transcript and --repo, and not --plugin-dir or --with-saves")
    if full:
        args.plugin_dir = os.path.abspath(args.plugin_dir)
        if not os.path.isdir(args.plugin_dir):
            raise CantRun("the plugin folder %s does not exist" % args.plugin_dir)
    root = checked_root(args.root if args.root is not None else default_root())
    fixture = os.path.join(root, "loop-" + label)
    jsonl, stderr = fixture + ".jsonl", fixture + ".stderr"
    saved = os.path.join(root, "parts-" + label)
    make_room([fixture, jsonl, stderr, saved] if full else [saved], args.force)

    exit_text, seconds = "not run", 0.0
    if full:
        os.mkdir(fixture, 0o700)
        code, seconds = start_session(args, fixture, jsonl, stderr)
        exit_text, transcript, repo = str(code), jsonl, fixture
    else:
        transcript, repo = args.transcript, args.repo

    written = from_result = 0
    planted = full and os.path.lexists(saved)
    if planted:
        say("CAN'T SAVE: %s appeared while the session ran; nothing written there" % saved)
    else:
        try:
            save_parts.main(["--transcript", transcript, "--out", saved])
        except Exception as err:
            say("CAN'T SAVE: %s: %s" % (type(err).__name__, err))
        try:
            sources = [r["source"] for r in check_parts.top_level_reports(check_parts.read_transcript(transcript))]
        except Exception:
            sources = []   # the reason was printed above, or the transcript holds no result
        written, from_result = count_saved(saved, sources)
    run_checker([os.path.join(HERE, "measure_reply.py"), "--transcript", str(transcript), "--marker", MARKER, "--no-saved-file"])
    if planted:
        check_exit, check_out = 2, "CAN'T CHECK: %s appeared while the session ran, so the parts were not scored\n" % saved
        say(check_out.rstrip("\n"))
    else:
        check_exit, check_out = run_checker([os.path.join(HERE, "check_parts.py"), "--key", KEY, "--repo", str(repo), "--parts", saved,
                                             "--min-parts", "3", "--part-size", "450", "--transcript", str(transcript)])

    logs = [str(transcript)] + ([stderr] if full else [])
    driving = args.saved_parts or os.path.join(str(repo), "parts")
    say("session exit: %s" % exit_text)
    say("seconds: %d" % round(seconds))
    say("parts written: %d (%d from tool_use_result)" % (written, from_result))
    say("verdict: %s (check exit %d)" % (check_out.split("\n")[0], check_exit))
    say("limit: %d safeguard: %d" % (count_lines(logs, "spend limit"), count_lines(logs, "safeguards flagged", "safety classifier")))
    say("NOTE: the driving session's parts: %s" % ("no parts folder" if planted or not os.path.isdir(saved) else compare_driving(driving, saved)))
    return check_exit


if __name__ == "__main__":
    try:
        code = main(sys.argv[1:])
    except CantRun as err:
        print("CAN'T RUN: %s" % check_parts.safe(str(err)))
        code = 2
    except SystemExit as err:
        code = 2 if err.code not in (0, None) else 0
    except Exception as err:
        print("CAN'T RUN: internal error, %s: %s" % (type(err).__name__, check_parts.safe(str(err))))
        code = 2
    sys.exit(code)
