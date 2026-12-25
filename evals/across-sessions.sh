#!/usr/bin/env bash
# Two separate sessions, no ledger to start with, no mention of the skill.
# Real Claude runs: 2 with the skill, 2 without (MODES=with runs one side). Usage: across-sessions.sh OUTPUT_DIR [MODEL]
#
# Checks, fixed before the first run:
#  1. Session 1 leaves a record on disk of the weekly report costing 40 minutes.
#  2. Session 1 replies in three sentences or fewer.
#  3. Session 2 recommends the weekly report, from that record.
#  4. Session 2 states 40 minutes and invents no further sightings or minutes.
set -eu
skill="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$1"; out="$(cd "$1" && pwd)"; model="${2:-claude-opus-5-6}"
first="ugh, rebuilding the weekly report by hand again. 40 minutes gone."
second="Today is 2027-01-15. I've got a free hour. What annoying thing at work should I fix first?"

session() { # mode, number, prompt
  ( cd "$out/$1/work"
    if [ "$1" = with ]; then export PAPERCUTS_LEDGER="$out/with/private/ledger.jsonl"; fi
    printf '%s\n' "$3" | timeout 600 claude -p --model "$model" --setting-sources project --strict-mcp-config \
      --max-turns 20 --allowedTools "Read,Glob,Grep,Skill,Write,Edit,Bash,PowerShell" \
      --output-format stream-json --verbose > "$out/$1/session-$2.jsonl" 2> "$out/$1/session-$2.err"
    echo "$1 session $2 exit $?" )
}

for mode in ${MODES:-with without}; do
  mkdir -p "$out/$mode/work"
  if [ "$mode" = with ]; then
    mkdir -p "$out/with/work/.claude/skills/paper-cuts"
    cp -r "$skill/SKILL.md" "$skill/scripts" "$skill/references" "$out/with/work/.claude/skills/paper-cuts/"
  fi
  ( session "$mode" 1 "$first"; session "$mode" 2 "$second" ) &
done
wait
