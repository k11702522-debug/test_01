#!/usr/bin/env bash
set -euo pipefail
PROJECT_DIR="$(cd -- "$(dirname -- "$0")/.." && pwd)"
SOURCE="$PROJECT_DIR/share/voice-typing-hotkey.desktop"
TARGET="$HOME/.config/autostart/voice-typing-hotkey.desktop"

if ! /usr/bin/python3 -c 'import Xlib' >/dev/null 2>&1; then
  printf 'Python Xlib is missing. Install package: python3-xlib\n' >&2
  exit 1
fi
if [[ -e "$TARGET" ]]; then
  if grep -Fq "$PROJECT_DIR/src/hotkey_daemon.py" "$TARGET"; then
    printf 'Hotkey autostart already installed at %s\n' "$TARGET"
  else
    backup="$TARGET.before-voice-typing-$(date +%Y%m%d-%H%M%S)"
    cp -a "$TARGET" "$backup"
    printf 'Existing autostart entry saved to %s\n' "$backup"
    install -m 0644 "$SOURCE" "$TARGET"
    printf 'Installed F8 hotkey autostart at %s\n' "$TARGET"
  fi
else
  mkdir -p "$HOME/.config/autostart"
  install -m 0644 "$SOURCE" "$TARGET"
  printf 'Installed F8 hotkey autostart at %s\n' "$TARGET"
fi

if [[ -n "${DISPLAY:-}" ]]; then
  mkdir -p "$HOME/.local/state/voice-typing"
  /usr/bin/python3 "$PROJECT_DIR/src/hotkey_daemon.py" \
    >>"$HOME/.local/state/voice-typing/hotkey.log" 2>&1 &
  listener_pid=$!
  sleep 0.4
  if kill -0 "$listener_pid" 2>/dev/null; then
    printf 'F8 listener started (PID %s).\n' "$listener_pid"
  else
    printf 'The sandbox could not start the X11 listener. It will start at next desktop login.\n'
  fi
else
  printf 'Log in again to activate the F8 listener.\n'
fi
