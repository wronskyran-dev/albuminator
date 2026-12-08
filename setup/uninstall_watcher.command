#!/bin/bash
# Stops every Albuminator watcher. Photos and folders are not touched.
for p in "$HOME"/Library/LaunchAgents/com.albuminator.*.plist; do
  [ -f "$p" ] || continue; L="$(basename "$p" .plist)"
  launchctl bootout "gui/$(id -u)/$L" >/dev/null 2>&1 || true
  mv "$p" "$p.disabled"; echo "Stopped $L"
done
