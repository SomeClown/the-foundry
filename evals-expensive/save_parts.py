#!/usr/bin/env python3
"""Saves what each top-level investigate returned in a run's transcript as part-1.md, part-2.md, ... in a folder.

    save_parts.py --transcript FILE --out DIR [--force]

Reads only the transcript. The nth top-level `investigate` dispatch that has a result gives DIR/part-<n>.md: the report as
check_parts.py reads it (the wrapper off, from the SWEEP IN PARTS line, blank lines kept). When the harness replaced the result with
a <persisted-output> pointer, the text comes from the event's tool_use_result, unindented; the file the pointer names is never opened.
File names are counters, never taken from the text. DIR is made if it is missing; a DIR that already holds part files is refused
unless --force, which removes only the files named part-<n>.md.

Prints one line per part. Exit 0 when every part was written, 1 when one was not, 2 with CAN'T SAVE: <why> (an unreadable
transcript, no top-level result, DIR a file or refused, a crash). Standard library only, Python 3.9.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_parts  # noqa: E402


def part_files(out_dir):
    """The names in out_dir that are part files."""
    return sorted(name for name in os.listdir(out_dir) if check_parts.fit(check_parts.PART_FILE_RE, name))


def write_part(path, lines):
    """Writes the lines to a new file, joined with newlines and ending in one; never through a link that is already there."""
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "w", encoding="utf-8", errors="backslashreplace", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return len(lines)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--transcript", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)

    events = check_parts.read_transcript(args.transcript)
    reports = check_parts.top_level_reports(events)
    if not reports:
        raise check_parts.CantCheck("the transcript %s holds no top-level investigate result" % args.transcript)
    if os.path.exists(args.out) and not os.path.isdir(args.out):
        raise check_parts.CantCheck("%s is a file, not a folder" % args.out)
    if os.path.isdir(args.out):
        held = part_files(args.out)
        if held and not args.force:
            raise check_parts.CantCheck("%s already holds part files; --force replaces them" % args.out)
        for name in held:
            os.remove(os.path.join(args.out, name))
    else:
        os.makedirs(args.out)

    missed = 0
    for i, report in enumerate(reports, start=1):
        name = "part-%d.md" % i
        if report["lines"] is None:
            print(check_parts.safe("%s: not written: the block is a persisted-output pointer and the event holds no tool_use_result text" % name))
            missed += 1
            continue
        count = write_part(os.path.join(args.out, name), report["lines"])
        where = "the tool_result block" if report["source"] == "block" else "tool_use_result (the block was a persisted-output pointer)"
        print(check_parts.safe("%s: %d lines, from %s" % (name, count, where)))
    return 1 if missed else 0


if __name__ == "__main__":
    try:
        code = main(sys.argv[1:])
    except check_parts.CantCheck as err:
        print("CAN'T SAVE: %s" % check_parts.safe(str(err)))
        code = 2
    except SystemExit as err:
        code = 2 if err.code not in (0, None) else 0
    except Exception as err:
        print("CAN'T SAVE: internal error, %s: %s" % (type(err).__name__, check_parts.safe(str(err))))
        code = 2
    sys.exit(code)
