#!/bin/bash
# Writes a status report next to this file, for Claude to read.
HERE="$(cd "$(dirname "$0")" && pwd)"
SUP="$HOME/Library/Application Support/Albuminator"
{ echo "== $(date)"
  for p in "$HOME"/Library/LaunchAgents/com.albuminator.*.plist; do
    [ -f "$p" ] || continue; L="$(basename "$p" .plist)"
    echo "== $L"; launchctl print "gui/$(id -u)/$L" 2>&1 | grep -E "state|last exit|runs" 
  done
  echo "== logs"; for l in "$SUP"/*.log; do echo "-- $l"; tail -20 "$l"; done
} > "$HERE/status.txt" 2>&1
echo "Saved to $HERE/status.txt"
