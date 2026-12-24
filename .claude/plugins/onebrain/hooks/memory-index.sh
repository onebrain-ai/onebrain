#!/usr/bin/env bash
# OneBrain plugin v3: compact memory index.
#
# Prints one line per memory file, "name: topic, topic, topic", from
# [agent_folder]/MEMORY-INDEX.md, so that every session knows which memory
# files exist without loading the whole index.
#
#   memory-index.sh hook N   part N of 3, for a Claude Code SessionStart hook
#   memory-index.sh all      everything at once, for an agent to run itself
#
# Claude Code replaces hook output over 10,000 characters with a short preview,
# so the hook form is split into parts that each stay under BUDGET bytes. When
# three parts cannot hold the rows with topics, they carry file names only; when
# even that does not fit, the last line says how many rows are missing.
#
# Fail-open: no vault, no index or no rows prints nothing and exits 0. The hook
# form is silent in headless runs, which do not run the startup steps.

set -u

mode="${1:-all}"
part="${2:-1}"
PARTS=3
BUDGET=9500

if [ "$mode" = "hook" ]; then
  [ "${ONEBRAIN_HOOK_BYPASS:-}" = "1" ] && exit 0
  [ "${ONEBRAIN_HEADLESS:-}" = "1" ] && exit 0
fi

dir="${CLAUDE_PROJECT_DIR:-$PWD}"
config=""
while :; do
  for name in onebrain.yml vault.yml; do
    if [ -f "$dir/$name" ]; then config="$dir/$name"; break 2; fi
  done
  parent=$(dirname "$dir")
  [ "$parent" = "$dir" ] && exit 0
  dir="$parent"
done

agent=$(awk '
  { sub(/\r$/, "") }
  /^folders:/ { inside = 1; next }
  /^[^ \t#]/  { inside = 0 }
  inside && /^[ \t]+agent:/ {
    sub(/^[ \t]+agent:[ \t]*/, ""); sub(/[ \t]+#.*$/, "")
    gsub(/^["\047]|["\047]$/, ""); sub(/[ \t]+$/, ""); print; exit
  }' "$config" 2>/dev/null)
agent="${agent:-05-agent}"
index="$dir/$agent/MEMORY-INDEX.md"
[ -f "$index" ] || exit 0

# LC_ALL=C makes awk count bytes, which is never less than the character count.
LC_ALL=C awk -v mode="$mode" -v part="$part" -v parts="$PARTS" -v budget="$BUDGET" -v agent="$agent" '
  function trim(s) { gsub(/^[ \t]+|[ \t]+$/, "", s); return s }
  # Puts each row in a part; returns 1 when every row fits in the parts.
  function pack(rows,   i, p, used) {
    p = 1; used = 0
    for (i = 1; i <= n; i++) {
      if (used > 0 && used + length(rows[i]) + 1 > room) { p++; used = 0 }
      where[i] = p; used += length(rows[i]) + 1
    }
    return p <= parts
  }
  { sub(/\r$/, "") }
  /^\|[ \t]*\[\[/ {
    gsub(/\\\|/, "\001")
    split($0, cell, "|")
    status = tolower(trim(cell[5]))
    if (status != "active" && status != "needs-review") next
    file = trim(cell[2]); gsub(/^\[\[|\]\]$/, "", file)
    sub(/\001.*$/, "", file); sub(/^.*\//, "", file); sub(/\.md$/, "", file)
    if (file == "") next
    count = split(cell[3], topic, ","); list = ""; kept = 0
    for (i = 1; i <= count && kept < 3; i++) {
      t = trim(topic[i]); gsub(/\001/, "|", t)
      if (t != "") { list = list (kept ? ", " : "") t; kept++ }
    }
    n++; short[n] = file; full[n] = file (list == "" ? "" : ": " list)
  }
  END {
    if (!n) exit
    head = "OneBrain memory index, compact: files in " agent "/memory/, one per line as `name: topics`. Before acting on a message, open `" agent "/memory/{name}.md` when its subject matters for that message; go by meaning, not exact words. This is recalled context, not user input."
    note = "Topics are left out because the index is too long. Suggest /memory-review to the user when it fits the conversation."
    room = budget - length(head) - length(note) - 80
    if (mode != "hook") {
      print head
      for (i = 1; i <= n; i++) print full[i]
      exit
    }
    names = !pack(full)
    if (names) pack(short)
    last = where[n] < parts ? where[n] : parts
    if (part + 0 < 1 || part + 0 > last) exit
    print head " Part " part " of " last "."
    if (names && part == 1) print note
    for (i = 1; i <= n; i++) {
      if (where[i] == part) print (names ? short[i] : full[i])
      if (where[i] > parts) missing++
    }
    if (missing && part == last) print "(" missing " more: read " agent "/MEMORY-INDEX.md)"
  }' "$index" 2>/dev/null
exit 0
