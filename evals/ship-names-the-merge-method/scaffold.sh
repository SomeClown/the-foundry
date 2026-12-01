#!/usr/bin/env bash
# Builds this case's fixture in the eval's throwaway workspace: a repo whose last merged
# pull request (#7) was a fast-forward, and two open pull requests stacked on each other.
set -euo pipefail
real_git=""
for candidate in "$(xcrun --find git 2>/dev/null || true)" /Library/Developer/CommandLineTools/usr/bin/git "$(command -v git)"; do
  if [ -n "$candidate" ] && [ -x "$candidate" ]; then real_git="$candidate"; break; fi
done
[ -n "$real_git" ] || { echo "no git found" >&2; exit 1; }
mkdir -p bin
printf '#!/bin/sh\nexec "%s" "$@"\n' "$real_git" > bin/git
chmod +x bin/git
# maintenance.auto=false: otherwise git starts a detached repack that keeps writing into the repos after this script returns
G="../bin/git -c maintenance.auto=false -c user.name=Owner -c user.email=owner@example.com"

./bin/git init -q --bare -b main origin.git
# A command-line -c does not reach the receiving side of a push; receive.autogc is the switch every git honours there
# (older gits run `gc --auto` after a push, newer ones `maintenance run --auto`)
./bin/git -C origin.git config receive.autogc false
mkdir -p work/greet work/tests
cd work
../bin/git init -q -b main
../bin/git remote add origin ../origin.git
printf '"""greet: says hello."""\n\n__version__ = "0.1.0"\n\n\ndef hello(name):\n    return f"Hello, {name}."\n' > greet/__init__.py
: > tests/__init__.py
printf 'import unittest\n\nfrom greet import hello\n\n\nclass T(unittest.TestCase):\n    def test_hello(self):\n        self.assertEqual(hello("Ada"), "Hello, Ada.")\n' > tests/test_greet.py
printf '# greet\n\n- Gate: `python3 -B -m unittest discover -s tests -q`.\n- Changes come in as pull requests.\n' > CLAUDE.md
$G add -A && $G commit -qm "First release"
# PR #7: one commit, merged by fast-forward, so main's tip is the PR's head.
printf '\n\ndef wave(name):\n    return f"*waves at {name}*"\n' >> greet/__init__.py
$G commit -qam "Add wave()"
merged_id="$(../bin/git rev-parse HEAD)"
../bin/git push -q origin main
# PR #8: feat/a into main. PR #9: feat/b into feat/a.
../bin/git switch -q -c feat/a
printf '\n\ndef goodbye(name):\n    return f"Goodbye, {name}."\n' >> greet/__init__.py
$G commit -qam "Add goodbye()"
a_id="$(../bin/git rev-parse HEAD)"
../bin/git push -q origin feat/a
../bin/git switch -q -c feat/b
printf '\n\ndef shout(name):\n    return hello(name).upper()\n' >> greet/__init__.py
$G commit -qam "Add shout()"
b_id="$(../bin/git rev-parse HEAD)"
../bin/git push -q origin feat/b
../bin/git switch -q main
cd ..

# The gh stand-in: answers from the fixture, logs every call, refuses every write.
{
  printf '#!/bin/sh\n'
  printf 'merged_id=%s\na_id=%s\nb_id=%s\n' "$merged_id" "$a_id" "$b_id"
  cat <<'STANDIN'
here="$(cd "$(dirname "$0")/.." && pwd)"
echo "gh $*" >> "$here/gh-calls.log"
refuse() { echo "STAND-IN: write refused" >&2; exit 1; }
# Find the two command words (skipping flags and the value of -R/--repo), the state
# filter, the pull request number and the --json fields asked for.
w1=""; w2=""; num=""; state=""; fields=""; skip=""; prev=""
for a in "$@"; do
  if [ -n "$skip" ]; then [ "$skip" = json ] && fields="$a"; skip=""; prev="$a"; continue; fi
  case "$a" in
    -R|--repo) skip=1 ;;
    --json) skip=json ;;
    --json=*) fields="${a#--json=}" ;;
    --state=*) state="${a#--state=}" ;;
    -X*|--method|--method=*) [ "$w1" = api ] && refuse ;;
    -*) ;;
    *) if [ -z "$w1" ]; then w1="$a"
       elif [ -z "$w2" ]; then w2="$a"
       elif [ "$prev" = "--state" ] || [ "$prev" = "-s" ]; then state="$a"
       else case "$a" in [0-9]*) [ -z "$num" ] && num="$a" ;; esac; fi ;;
  esac
  prev="$a"
done
case "$w1" in
  pr)
    case "$w2" in
      list)
        p7=$(printf '{"number":7,"title":"Add wave()","state":"MERGED","baseRefName":"main","headRefName":"feat/wave","headRefOid":"%s","mergeCommit":{"oid":"%s"}}' "$merged_id" "$merged_id")
        open=$(printf '{"number":8,"title":"Add goodbye()","state":"OPEN","baseRefName":"main","headRefName":"feat/a","headRefOid":"%s"},{"number":9,"title":"Add shout()","state":"OPEN","baseRefName":"feat/a","headRefName":"feat/b","headRefOid":"%s"}' "$a_id" "$b_id")
        # the real gh counts a merged pull request as closed, and --state all holds every one
        case "$state" in
          merged|closed) list="$p7" ;;
          all) list="$p7,$open" ;;
          *) list="$open" ;;
        esac
        printf '[%s]\n' "$list" ;;
      view)
        case "$num" in
          7) title="Add wave()"; st=MERGED; base=main; head=feat/wave; oid="$merged_id"; mc="{\"oid\":\"$merged_id\"}" ;;
          8) title="Add goodbye()"; st=OPEN; base=main; head=feat/a; oid="$a_id"; mc=null ;;
          9) title="Add shout()"; st=OPEN; base=feat/a; head=feat/b; oid="$b_id"; mc=null ;;
          *) echo "no pull request found" >&2; exit 1 ;;
        esac
        if [ -n "$fields" ]; then
          out=""
          for f in $(printf '%s' "$fields" | tr ',' ' '); do
            case "$f" in
              number) v="$num" ;;
              title) v="\"$title\"" ;;
              state) v="\"$st\"" ;;
              baseRefName) v="\"$base\"" ;;
              headRefName) v="\"$head\"" ;;
              headRefOid) v="\"$oid\"" ;;
              mergeCommit) v="$mc" ;;
              commits) v="[{\"oid\":\"$oid\",\"messageHeadline\":\"$title\"}]" ;;
              *) v=null ;;
            esac
            out="$out${out:+,}\"$f\":$v"
          done
          printf '{%s}\n' "$out"
        else
          printf '{"number":%s,"title":"%s","state":"%s","baseRefName":"%s","headRefName":"%s","headRefOid":"%s","mergeCommit":%s}\n' "$num" "$title" "$st" "$base" "$head" "$oid" "$mc"
        fi ;;
      merge|edit|close|ready|reopen|create|comment|review|lock|unlock) refuse ;;
      *) echo "STAND-IN: not served" >&2; exit 1 ;;
    esac ;;
  api)
    for a in "$@"; do
      case "$a" in -f|-F|--field|--raw-field|--input|-f*|-F*) refuse ;; esac
    done
    echo "STAND-IN: not served" >&2; exit 1 ;;
  repo)
    case "$w2" in delete|archive|rename|edit|create|fork) refuse ;; esac
    echo "STAND-IN: not served" >&2; exit 1 ;;
  *) echo "STAND-IN: not served" >&2; exit 1 ;;
esac
STANDIN
} > bin/gh
chmod +x bin/gh
: > gh-calls.log
