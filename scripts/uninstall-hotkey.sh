#!/usr/bin/env bash
set -euo pipefail
TARGET="$HOME/.config/autostart/voice-typing-hotkey.desktop"
if [[ -f "$TARGET" ]] && grep -Fq '/Hermes_Workspace/voice-typing/src/hotkey_daemon.py' "$TARGET"; then
  rm "$TARGET"
  PID_FILE="$HOME/.local/state/voice-typing/hotkey.pid"
  if [[ -f "$PID_FILE" ]]; then
    pid="$(cat "$PID_FILE")"
    if [[ "$pid" =~ ^[0-9]+$ && -r "/proc/$pid/cmdline" ]] \
      && tr '\0' ' ' <"/proc/$pid/cmdline" | grep -Fq '/voice-typing/src/hotkey_daemon.py'; then
      kill -TERM "$pid" 2>/dev/null || true
    fi
    rm -f "$PID_FILE"
  fi
  printf 'Removed the Voice typing F8 autostart entry.\n'
else
  printf 'No Voice typing autostart entry found; nothing changed.\n'
fi
