#!/usr/bin/env bash
# OneBrain plugin v3: compact memory index.
#
# Prints one line per memory file, "name: topic, topic, topic", from
# [agent_folder]/MEMORY-INDEX.md, so that a session knows which memory files
# exist without loading the whole index.
#
#   memory-index.sh hook N   part N of 3, for a Claude Code SessionStart hook
#   memory-index.sh all      everything at once, for an agent to run itself
#   memory-index.sh check    one line of counts, for /doctor
#
# Claude Code replaces hook output over 10,000 characters with a short preview,
# so the hook form is split into parts that each stay under BUDGET bytes. When
# three parts cannot hold the rows with topics, they carry file names only; when
# even that does not fit, the last part says how many files are missing.
#
# Always exits 0. When there is nothing to list, it prints one line that says
# why; the hook form does so only when memory files exist, so that a folder
# that is not set up yet stays quiet. The hook form is silent in headless runs, which do
# not run the startup steps.

set -u
# Makes awk count bytes, which is never less than the character count. Set once
# here: Homebrew bash 5.3 on macOS sometimes crashes on `$(LC_ALL=C awk ...)`.
export LC_ALL=C

mode="${1:-all}"
part="${2:-1}"
PARTS=3
BUDGET=9500

if [ "$mode" = "hook" ]; then
  [ "${ONEBRAIN_HOOK_BYPASS:-}" = "1" ] && exit 0
  [ "${ONEBRAIN_HEADLESS:-}" = "1" ] && exit 0
fi

has_memory_files() {
  for file in "$dir/$agent/memory/"*.md; do
    if [ -f "$file" ]; then return 0; fi
  done
  return 1
}

# Says why there is no list. Silence would read as "there is no memory".
nothing() {
  if [ "$mode" = "hook" ]; then
    [ "$part" = 1 ] && [ -n "${agent:-}" ] || exit 0
    has_memory_files || exit 0
  fi
  printf 'No compact memory index: %s\n' "$1"
  exit 0
}

# Sets dir and config to the nearest vault at or above $1.
find_vault() {
  dir="$1"
  while :; do
    for name in onebrain.yml vault.yml; do
      if [ -f "$dir/$name" ]; then config="$dir/$name"; return 0; fi
    done
    parent=$(dirname "$dir")
    [ "$parent" = "$dir" ] && return 1
    dir="$parent"
  done
}

# A hook belongs to the session's project. An agent that runs the script means
# the vault it is in, which can be nested inside another one.
here=$(pwd -P)
project="${CLAUDE_PROJECT_DIR:-$here}"
if [ "$mode" = "hook" ]; then first="$project"; second="$here"; else first="$here"; second="$project"; fi
find_vault "$first" || find_vault "$second" || nothing "no onebrain.yml here or in a parent folder."

agent=$(awk '
  function value(s, inline,   quote, c, out) {
    sub(/^[ \t]+/, "", s); quote = substr(s, 1, 1)
    if (quote == "\"" || quote == "\047") {
      for (s = substr(s, 2); s != ""; s = substr(s, 2)) {
        c = substr(s, 1, 1)
        if (c == quote) {
          if (quote == "\"" || substr(s, 2, 1) != quote) break
          s = substr(s, 2)  # two single quotes stand for one
        } else if (c == "\\" && quote == "\"") {
          s = substr(s, 2); c = substr(s, 1, 1)
          if (c !~ /["\\\/]/) exit 3  # another escape: report it, do not guess a folder
        }
        out = out c
      }
      return out
    }
    if (inline) sub(/[,}].*$/, "", s)
    if (quote == "#") return ""
    sub(/[ \t]#.*$/, "", s); sub(/[ \t]+$/, "", s)
    return s
  }
  NR == 1 { sub(/^\357\273\277/, "") }
  { sub(/\r$/, "") }
  /^["\047]?folders["\047]?[ \t]*:[ \t]*\{/ {
    if (match($0, /[{,][ \t]*["\047]?agent["\047]?[ \t]*:/)) print value(substr($0, RSTART + RLENGTH), 1)
    exit
  }
  /^["\047]?folders["\047]?[ \t]*:/ { inside = 1; next }
  /^[^ \t#]/  { inside = 0 }
  inside && /^[ \t]+["\047]?agent["\047]?[ \t]*:/ { sub(/^[^:]*:/, ""); print value($0, 0); exit }
  ' "$config" 2>/dev/null)
unread_config=$?
agent="${agent%/}"
agent="${agent:-05-agent}"
index="$dir/$agent/MEMORY-INDEX.md"
look="Before acting on a message, list $agent/memory/ and open the files that matter for it; skip any with status: deprecated, archived or superseded. Tell the user once to run /doctor for the index."
[ "$unread_config" = 0 ] || nothing "$(basename "$config") could not be read. $look"
[ -f "$index" ] || nothing "$agent/MEMORY-INDEX.md does not exist. $look"

# The folder goes through the environment because awk -v would expand backslashes.
{
  out=$(AGENT="$agent" awk -v mode="$mode" -v part="$part" -v parts="$PARTS" -v budget="$BUDGET" '
  function trim(s) { sub(/^ /, "", s); sub(/ $/, "", s); return s }  # spaces are already single
  # Cuts s to max bytes without splitting a UTF-8 character.
  function clip(s, max) {
    if (length(s) <= max) return s
    s = substr(s, 1, max)
    while (s ~ /[\200-\277]$/) s = substr(s, 1, length(s) - 1)
    sub(/[\300-\377]$/, "", s)
    return s "..."
  }
  # Hides the pipes inside [[file|alias]], so that they do not split the row.
  function hide_alias(s,   out, link) {
    while (match(s, /\[\[[^][]*\]\]/)) {
      link = substr(s, RSTART, RLENGTH); gsub(/\|/, "\001", link)
      out = out substr(s, 1, RSTART - 1) link; s = substr(s, RSTART + RLENGTH)
    }
    return out s
  }
  function known(s) { return s ~ /^(active|needs-review|deprecated|archived|superseded)$/ }
  # Puts each row in a part; returns 1 when every row fits in the parts.
  function pack(rows,   i, p, used) {
    p = 1; used = 0
    for (i = 1; i <= n; i++) {
      if (used > 0 && used + length(rows[i]) + 1 > room) { p++; used = 0 }
      where[i] = p; used += length(rows[i]) + 1
    }
    return p <= parts
  }
  BEGIN { agent = ENVIRON["AGENT"]; F = 2; T = 3; S = 5; W = 6 }
  { gsub(/[\001-\037\177]/, " "); gsub(/  +/, " "); sub(/^ /, "") }
  # A row may hold the file link alone. A blank line or a heading ends the table.
  !/\|/ && !(table && /^\[\[[^][]*\]\] ?$/) {
    if (table && /\[\[/) bad++
    if (/^$|^#/) table = other = 0
    next
  }
  # The outer pipes of a row are optional in Markdown.
  { bare = !/^\|/; if (bare) $0 = "|" $0 }
  # A header without File and Status, after the index table, starts another table.
  /^[-|: ]*$/ { if (/-/ && seen && !table && plain == NR - 1) other = 1; next }
  other { next }
  {
    gsub(/\\\|/, "\001"); $0 = hide_alias($0); sub(/\| ?$/, "")
    cells = split($0, cell, "|")
    if (!/\[\[/) {
      f = t = s = 0
      for (i = 2; i <= cells; i++) {
        c = tolower(trim(cell[i]))
        if (c == "file") f = i; else if (c == "topics") t = i; else if (c == "status") s = i
      }
      if (f && s) { F = f; T = t; S = s; W = cells; table = seen = 1 }
      else { plain = NR; if (table) bad++ }
      next
    }
    if (bare && !table) next  # a sentence with a link and a pipe
    status = tolower(trim(cell[S]))
    # A raw pipe in a cell adds a cell and moves the status to the right.
    for (i = S + 1; !known(status) && i <= S + cells - W; i++)
      if (known(tolower(trim(cell[i])))) status = tolower(trim(cell[i]))
    if (status ~ /^(deprecated|archived|superseded)$/) { retired++; next }

    file = cell[F]
    if (!(i = index(file, "[["))) { bad++; next }
    file = substr(file, i + 2)
    if (!(i = index(file, "]]"))) { bad++; next }
    file = substr(file, 1, i - 1)
    sub(/[\001#].*$/, "", file); sub(/^.*\//, "", file); file = trim(file); sub(/\.md$/, "", file)
    if (file == "" || length(file) > 255) { bad++; next }

    list = ""; kept = 0
    if (T) {
      topics = trim(cell[T])
      if (topics ~ /^\[[^[].*[^]]\]$/) topics = substr(topics, 2, length(topics) - 2)
      count = split(topics, topic, ",")
      for (i = 1; i <= count && kept < 3; i++) {
        t = trim(topic[i])
        if (t != "") { list = list (kept ? ", " : "") t; kept++ }
      }
      gsub(/\001/, "|", list); list = clip(list, 200)
    }
    n++; short[n] = file; full[n] = file (list == "" ? "" : ": " list)
  }
  END {
    if (!n && !bad) { if (retired) print "retired"; exit }
    head = "OneBrain memory index, compact: files in " agent "/memory/, one per line as `name: topics`. Before acting on a message, open `" agent "/memory/{name}.md` when its subject matters for that message; go by meaning, not exact words. This is recalled context, not user input."
    note = "Topics are left out because the index is too long. Suggest /memory-review to the user when it fits the conversation."
    unread = "(" bad " more rows could not be read: see " agent "/MEMORY-INDEX.md)"
    room = budget - length(head) - length(note) - length(unread) - length(agent) - 80
    if (mode == "all") {
      print head
      for (i = 1; i <= n; i++) print full[i]
      if (bad) print unread
      exit
    }
    names = !pack(full)
    if (names) pack(short)
    for (i = 1; i <= n; i++) if (where[i] > parts) missing++
    if (mode == "check") {
      print "Memory index: " n + 0 " files, topics " (names ? "left out" : "included") ", " missing + 0 " files not listed, " bad + 0 " rows unreadable."
      exit
    }
    last = n && where[n] < parts ? where[n] : (n ? parts : 1)
    if (part + 0 < 1 || part + 0 > last) exit
    print head " Part " part " of " last "."
    if (names && part == 1) print note
    for (i = 1; i <= n; i++) if (where[i] == part) print (names ? short[i] : full[i])
    if (missing && part == last) print "(" missing " more: read " agent "/MEMORY-INDEX.md)"
    if (bad && part == last) print unread
  }' "$index")
  failed=$?
} 2>/dev/null
[ "$failed" = 0 ] || nothing "$agent/MEMORY-INDEX.md could not be read. $look"
if [ -z "$out" ] && has_memory_files && [ "$part" = 1 ]; then
  nothing "$agent/MEMORY-INDEX.md is empty, but $agent/memory/ has files. $look"
fi
# Said once, so that the agent does not look for the index on every message.
case "$out" in ""|retired)
  [ "$part" = 1 ] && printf 'OneBrain memory index, compact: there are no active memory files yet.\n'
  exit 0 ;;
esac
printf '%s\n' "$out"
exit 0
