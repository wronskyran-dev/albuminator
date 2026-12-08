#!/bin/bash
# Albuminator: sort new photos/videos as soon as they are copied into the
# trip folder (macOS launch agent). Safe to re-run.
# Usage: double-click, or: ./install_watcher.command "/path/to/Trip folder"
set -e
HERE="$(cd "$(dirname "$0")/.." && pwd)"
FOLDER="${1:-$(cat "$HERE/.trip_folder" 2>/dev/null)}"
if [ -z "$FOLDER" ]; then read -r -p "Drag the trip folder here and press Return: " FOLDER; fi
FOLDER="${FOLDER%/}"; FOLDER="${FOLDER//\\ / }"
[ -d "$FOLDER" ] || { echo "Folder not found: $FOLDER"; exit 1; }
echo "$FOLDER" > "$HERE/.trip_folder"
SUP="$HOME/Library/Application Support/Albuminator"
SLUG="$(basename "$FOLDER" | tr -cs 'A-Za-z0-9' '-' | tr 'A-Z' 'a-z')"
LABEL="com.albuminator.${SLUG%-}"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
LOG="$SUP/${SLUG%-}.log"
mkdir -p "$SUP" "$HOME/Library/LaunchAgents"

PY=""
for c in /opt/homebrew/bin/python3 /usr/local/bin/python3 /usr/bin/python3; do
  if [ -x "$c" ] && "$c" -c 'import venv' >/dev/null 2>&1; then PY="$c"; break; fi
done
if [ -z "$PY" ]; then
  echo "Python 3 isn't installed. Running: xcode-select --install"
  echo "Finish that installer, then run this file again."
  xcode-select --install || true; exit 1
fi
[ -x "$SUP/venv/bin/python3" ] || "$PY" -m venv "$SUP/venv"
"$SUP/venv/bin/python3" -m pip install -q --upgrade pip >/dev/null 2>&1 || true
"$SUP/venv/bin/python3" -m pip install -q pillow pillow-heif numpy "opencv-python-headless<5" reverse_geocoder
"$SUP/venv/bin/python3" -c 'import PIL, pillow_heif, numpy, cv2' && echo "Libraries OK"
mkdir -p "$HOME/models"
[ -f "$HOME/models/yunet.onnx" ] || curl -fsSL -o "$HOME/models/yunet.onnx" \
  https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx || true

RUN="$SUP/run-${SLUG%-}.sh"
cat > "$RUN" <<RUNEOF
#!/bin/bash
FOLDER="$FOLDER"; PYV="$SUP/venv/bin/python3"; SCRIPTS="$HERE/scripts"
ts() { date '+%Y-%m-%d %H:%M:%S'; }
ls "\$FOLDER" >/dev/null 2>&1 || { echo "\$(ts) NO_ACCESS"; exit 0; }
snap() { stat -f '%N %z %m' "\$FOLDER"/* 2>/dev/null; }
a="\$(snap)"; quiet=0
for i in \$(seq 1 120); do sleep 10; b="\$(snap)"
  if [ "\$a" = "\$b" ]; then quiet=\$((quiet+10)); else quiet=0; a="\$b"; fi
  [ \$quiet -ge 60 ] && break; done
out="\$(PYTHONDONTWRITEBYTECODE=1 "\$PYV" "\$SCRIPTS/sort_photos.py" "\$FOLDER" 2>&1)"
echo "\$(ts) \$out"
if [ "\$out" != "No new files to sort." ]; then
  date "+%Y-%m-%d %H:%M:%S" > "\$FOLDER/.pending_review"
  msg="\$(echo "\$out" | head -3 | tr '\n' ' ' | sed 's/"/'"'"'/g')"
  osascript -e "display notification \"\$msg - ask Claude to run the albuminator\" with title \"Albuminator\"" >/dev/null 2>&1 || true
fi
RUNEOF
chmod +x "$RUN"
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>$RUN</string></array>
  <key>WatchPaths</key><array><string>$FOLDER</string></array>
  <key>StartInterval</key><integer>300</integer>
  <key>RunAtLoad</key><true/>
  <key>ThrottleInterval</key><integer>15</integer>
  <key>StandardOutPath</key><string>$LOG</string>
  <key>StandardErrorPath</key><string>$LOG</string>
</dict></plist>
PL
launchctl bootout "gui/$(id -u)/$LABEL" >/dev/null 2>&1 || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
before=$(wc -l < "$LOG" 2>/dev/null || echo 0)
launchctl kickstart -k "gui/$(id -u)/$LABEL"; sleep 15
if tail -n +$((before+1)) "$LOG" 2>/dev/null | grep -q NO_ACCESS; then
  echo "!! macOS is blocking access to the folder. In the window that opens: click +,"
  echo "   press Cmd+Shift+G, type /bin/bash, click Open, switch 'bash' on. Then run this again."
  open "x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles"; exit 1
fi
echo "Done. New files in \"$FOLDER\" now sort themselves about a minute after copying ends"
echo "(and a safety check runs every 5 minutes). Log: $LOG"
