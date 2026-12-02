#!/usr/bin/env python3
"""Grab F8 in the X11 session and toggle voice typing."""

from __future__ import annotations

import os
import fcntl
import subprocess
import sys
import time
from pathlib import Path

try:
    from Xlib import X, XK, display, error
except ImportError as exc:
    print(f"python3-xlib is required: {exc}", file=sys.stderr)
    raise SystemExit(1)

PROJECT = Path(__file__).resolve().parents[1]
TOGGLE = PROJECT / "bin" / "voice-typing"
LOG_DIR = Path.home() / ".local/state/voice-typing"
LOG = LOG_DIR / "hotkey.log"
LOCK_FILE = LOG_DIR / "hotkey.lock"
PID_FILE = LOG_DIR / "hotkey.pid"
KEYSYM = "F8"


def log(message: str) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as handle:
        handle.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")


def notify(message: str, urgency: str = "normal") -> None:
    subprocess.run(
        [
            "notify-send", "--app-name", "Voice typing", "--urgency", urgency,
            "--hint=boolean:suppress-sound:true", "Voice typing", message,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )


def main() -> int:
    if not TOGGLE.is_file():
        log(f"missing command: {TOGGLE}")
        return 1
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        lock_handle = LOCK_FILE.open("a+")
        try:
            fcntl.flock(lock_handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            log("another hotkey listener is already running")
            return 0
        PID_FILE.write_text(f"{os.getpid()}\n", encoding="ascii")
        dpy = display.Display()
        screen = dpy.screen()
        root = screen.root
        keysym = XK.string_to_keysym(KEYSYM)
        keycode = dpy.keysym_to_keycode(keysym)
        if not keycode:
            raise RuntimeError(f"X11 has no keycode for {KEYSYM}")

        # Lock and NumLock do not change the F8 action.
        masks = (0, X.LockMask, X.Mod2Mask, X.LockMask | X.Mod2Mask)
        grabbed = 0
        for mask in masks:
            try:
                root.grab_key(keycode, mask, False, X.GrabModeAsync, X.GrabModeAsync)
                dpy.sync()
                grabbed += 1
            except error.BadAccess:
                log(f"could not grab {KEYSYM} with modifier mask {mask}")
        if not grabbed:
            raise RuntimeError(f"{KEYSYM} is already grabbed by another application")

        notify(f"Готово. Нажми {KEYSYM}, чтобы начать; нажми снова, чтобы остановить.")
        log(f"listening for {KEYSYM}; keycode={keycode}; masks={grabbed}")
        armed = True
        while True:
            event = dpy.next_event()
            # The root window also receives unrelated X11 notifications. Some
            # event classes have no `detail` field, so filter by type first.
            if event.type not in (X.KeyPress, X.KeyRelease):
                continue
            if event.detail != keycode:
                continue
            if event.type == X.KeyRelease:
                # X11 may synthesize release/press pairs while a key repeats.
                # Re-arm only after the server reports the physical key up.
                state = dpy.query_keymap()
                armed = not bool(state[keycode >> 3] & (1 << (keycode & 7)))
                continue
            if event.type != X.KeyPress or not armed:
                continue
            armed = False
            try:
                subprocess.Popen(
                    [str(TOGGLE), "toggle"],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                log(f"toggled dictation from {KEYSYM}")
            except OSError as exc:
                log(f"could not launch dictation: {exc}")
                notify("Не удалось запустить диктовку; подробности в ~/.local/state/voice-typing/hotkey.log", "critical")
    except Exception as exc:
        log(f"hotkey listener failed: {exc}")
        try:
            notify(f"Не удалось включить клавишу {KEYSYM}: {exc}", "critical")
        except Exception:
            pass
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
