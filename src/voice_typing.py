#!/usr/bin/env python3
"""Toggle local Russian dictation and paste its transcript into X11."""

from __future__ import annotations

import fcntl
import array
import json
import math
import os
import signal
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

APP = "Voice typing"
DEFAULT_WHISPER = Path.home() / ".local/src/voice-typing/whisper.cpp/build/bin/whisper-cli"
DEFAULT_MODEL = Path.home() / ".local/share/voice-typing/models/ggml-large-v3-turbo-q5_0.bin"


def runtime_dir() -> Path:
    base = Path(os.environ.get("XDG_RUNTIME_DIR", tempfile.gettempdir()))
    path = base / f"voice-typing-{os.getuid()}"
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.chmod(0o700)
    return path


RUNTIME = runtime_dir()
STATE = RUNTIME / "state.json"
LOCK = RUNTIME / "lock"
LOG_PATH = Path.home() / ".local/state/voice-typing/voice-typing.log"


def log_event(message: str) -> None:
    """Write diagnostics only; never log recognized text or audio contents."""
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a", encoding="utf-8") as handle:
            handle.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")
    except OSError:
        pass


def notify(message: str, urgency: str = "normal") -> None:
    log_event(f"notification urgency={urgency}: {message}")
    try:
        subprocess.run(
            [
                "notify-send", "--app-name", APP, "--urgency", urgency,
                "--hint=boolean:suppress-sound:true", APP, message,
            ],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=3,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass


def run_output(argv: list[str], timeout: float = 3) -> str:
    result = subprocess.run(
        argv, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, timeout=timeout,
    )
    return result.stdout.strip()


def read_state() -> dict | None:
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, json.JSONDecodeError):
        notify("Состояние записи повреждено. Выполни voice-typing cancel.", "critical")
        return {"status": "broken"}


def write_state(state: dict) -> None:
    temporary = STATE.with_suffix(".tmp")
    temporary.write_text(json.dumps(state), encoding="utf-8")
    temporary.chmod(0o600)
    temporary.replace(STATE)


def command_exists(command: str) -> bool:
    from shutil import which
    return which(command) is not None


def start_recording() -> None:
    required = ["pw-record", "xdotool", "notify-send"]
    missing = [name for name in required if not command_exists(name)]
    if missing:
        notify("Не найдены команды: " + ", ".join(missing), "critical")
        return

    try:
        target = run_output(["xdotool", "getactivewindow"])
        target_id = int(target, 10)
        audio = RUNTIME / f"dictation-{time.time_ns()}.wav"
        log = RUNTIME / "recorder.log"
        log_handle = log.open("ab")
        process = subprocess.Popen(
            [
                "pw-record", "--media-type", "Audio", "--media-category", "Capture",
                "--media-role", "Communication", "--rate", "16000", "--channels", "1",
                "--format", "s16", str(audio),
            ],
            stdin=subprocess.DEVNULL,
            stdout=log_handle,
            stderr=log_handle,
            start_new_session=True,
            close_fds=True,
        )
        log_handle.close()
        time.sleep(0.25)
        if process.poll() is not None:
            audio.unlink(missing_ok=True)
            notify("Не удалось открыть микрофон. Проверь PipeWire и источник записи.", "critical")
            return
        write_state({
            "status": "recording",
            "pid": process.pid,
            "target_window": target_id,
            "audio": str(audio),
            "started_at": time.time(),
        })
        log_event(f"recording started pid={process.pid} target={target_id} file={audio.name}")
        notify("Идёт запись. Нажми горячую клавишу ещё раз, чтобы остановить.")
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        notify(f"Не удалось начать запись: {exc}", "critical")


def stop_recorder(pid: int) -> bool:
    try:
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ")
    except OSError:
        return False
    if b"pw-record" not in cmdline:
        return False
    try:
        os.killpg(pid, signal.SIGINT)
    except ProcessLookupError:
        return False
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            stat = Path(f"/proc/{pid}/stat").read_text(encoding="ascii")
            if stat.rsplit(")", 1)[1].strip().startswith("Z"):
                return True
        except OSError:
            return True
        time.sleep(0.1)
    return False


def transcribe(audio: Path, output_base: Path) -> str:
    whisper = Path(os.environ.get("VOICE_TYPING_WHISPER", str(DEFAULT_WHISPER))).expanduser()
    model = Path(os.environ.get("VOICE_TYPING_MODEL", str(DEFAULT_MODEL))).expanduser()
    device = os.environ.get("VOICE_TYPING_DEVICE", "1")
    if not whisper.is_file():
        raise RuntimeError(f"Не найден whisper-cli: {whisper}")
    if not model.is_file():
        raise RuntimeError(f"Не найдена модель распознавания: {model}")
    common_args = [
        str(whisper), "--model", str(model), "--file", str(audio),
        "--language", "ru", "--output-txt", "--output-file", str(output_base),
        "--no-timestamps", "--suppress-nst",
    ]
    result = subprocess.run(
        [*common_args, "--device", device], check=False,
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=240,
    )
    stderr_lines = [line.strip() for line in (result.stderr or "").splitlines() if line.strip()]
    mode = f"Vulkan device={device}"
    stderr_lower = " ".join(stderr_lines).lower().replace(" ", "")
    gpu_oom = result.returncode != 0 and any(
        marker in stderr_lower
        for marker in ("outofdevicememory", "failedtoreservegraphbuffers", "failedtoallocate")
    )
    if gpu_oom:
        log_event("GPU memory exhausted; retrying transcription on CPU")
        notify("На видеокарте не хватило памяти. Повторяю распознавание на процессоре; это может занять дольше.")
        output_file = output_base.with_suffix(".txt")
        output_file.unlink(missing_ok=True)
        result = subprocess.run(
            [*common_args, "--no-gpu"], check=False,
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=240,
        )
        stderr_lines = [line.strip() for line in (result.stderr or "").splitlines() if line.strip()]
        mode = "CPU fallback"
    log_event(
        f"whisper finished mode={mode} returncode={result.returncode} "
        f"stderr_tail={' | '.join(stderr_lines[-8:]) or '(empty)'}"
    )
    if result.returncode:
        details = stderr_lines[-3:]
        suffix = ": " + " | ".join(details) if details else ""
        raise RuntimeError(f"whisper-cli завершился с кодом {result.returncode}{suffix}")
    transcript_path = output_base.with_suffix(".txt")
    transcript = transcript_path.read_text(encoding="utf-8").strip()
    log_event(f"transcript characters={len(transcript)}")
    return transcript


def paste_text(text: str, target_window: int) -> None:
    if not command_exists("xclip"):
        raise RuntimeError("Не найден xclip; установи пакет xclip")
    if not command_exists("xdotool"):
        raise RuntimeError("Не найден xdotool")

    # Preserve plain-text clipboard content when available.
    old_clipboard = b""
    try:
        old_clipboard = subprocess.run(
            ["xclip", "-selection", "clipboard", "-o"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=1.5,
            check=False,
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        pass

    subprocess.run(
        ["xclip", "-selection", "clipboard", "-i"],
        input=text.encode("utf-8"), check=True, timeout=3,
    )
    time.sleep(0.15)

    # Read WM_CLASS with xprop; xdotool does not provide getwindowclassname
    # on every packaged version, which previously left this as `unknown`.
    window_class = ""
    try:
        window_class = run_output(["xprop", "-id", str(target_window), "WM_CLASS"])
    except (OSError, subprocess.SubprocessError):
        try:
            window_class = run_output(["xdotool", "getwindowclassname", str(target_window)])
        except (OSError, subprocess.SubprocessError):
            pass
    class_lower = window_class.lower()
    if "xterm" in class_lower:
        paste_keys = ["shift+Insert"]
    elif any(name in class_lower for name in ("herdr-app", "terminal", "kitty", "alacritty", "konsole", "terminator", "tilix", "guake")):
        paste_keys = ["ctrl+shift+v"]
    else:
        paste_keys = ["ctrl+v"]
    subprocess.run(["xdotool", "windowactivate", "--sync", str(target_window)], check=True, timeout=3)
    subprocess.run(["xdotool", "key", "--clearmodifiers", *paste_keys], check=True, timeout=3)
    time.sleep(1.0)

    try:
        log_path = Path.home() / ".local/state/voice-typing/hotkey.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(
                f"{time.strftime('%Y-%m-%d %H:%M:%S')} paste shortcut={'+'.join(paste_keys)} "
                f"target={target_window} class={window_class or 'unknown'}\n"
            )
    except OSError:
        pass

    if old_clipboard:
        subprocess.run(
            ["xclip", "-selection", "clipboard", "-i"],
            input=old_clipboard, check=False, timeout=3,
        )


def finish_recording(state: dict) -> None:
    audio = Path(state["audio"])
    output_base = RUNTIME / f"transcript-{time.time_ns()}"
    try:
        if not stop_recorder(int(state["pid"])):
            raise RuntimeError("Не удалось штатно остановить запись")
        if not audio.is_file() or audio.stat().st_size < 4096:
            raise RuntimeError("Запись пустая или слишком короткая")
        try:
            with wave.open(str(audio), "rb") as wav_file:
                sample_rate = wav_file.getframerate()
                frame_count = wav_file.getnframes()
                samples = array.array("h")
                samples.frombytes(wav_file.readframes(frame_count))
                if sys.byteorder != "little":
                    samples.byteswap()
                peak = max((abs(sample) for sample in samples), default=0)
                rms = math.sqrt(sum(sample * sample for sample in samples) / len(samples)) if samples else 0.0
                duration = frame_count / sample_rate if sample_rate else 0.0
                log_event(
                    f"audio size={audio.stat().st_size} duration={duration:.2f}s "
                    f"rate={sample_rate}Hz peak={peak} rms={rms:.1f}"
                )
        except (OSError, EOFError, wave.Error, ZeroDivisionError) as exc:
            log_event(f"audio metadata failed: {exc}")
        notify("Распознаю речь локально…")
        transcript = transcribe(audio, output_base)
        if not transcript:
            raise RuntimeError("Речь не распознана; текст не вставлен")
        paste_text(transcript, int(state["target_window"]))
        notify("Текст распознан и вставлен. Проверь его и нажми Enter для отправки.")
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        log_event(f"dictation failed: {type(exc).__name__}: {exc}")
        notify(f"Диктовка не завершена: {exc}", "critical")
    finally:
        audio.unlink(missing_ok=True)
        output_base.with_suffix(".txt").unlink(missing_ok=True)
        STATE.unlink(missing_ok=True)


def toggle() -> None:
    with LOCK.open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = read_state()
        if state is None:
            start_recording()
            return
        if state.get("status") == "processing":
            notify("Предыдущая диктовка ещё обрабатывается.")
            return
        if state.get("status") != "recording":
            notify("Неизвестное состояние записи. Выполни voice-typing cancel.", "critical")
            return
        state["status"] = "processing"
        write_state(state)
        fcntl.flock(lock, fcntl.LOCK_UN)
    finish_recording(state)


def cancel() -> None:
    with LOCK.open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = read_state()
        if not state:
            notify("Сейчас диктовка не записывается.")
            return
        if state.get("status") == "recording":
            pid = state.get("pid")
            if pid:
                stop_recorder(int(pid))
        audio = state.get("audio")
        if audio:
            Path(audio).unlink(missing_ok=True)
        STATE.unlink(missing_ok=True)
    notify("Запись отменена и удалена.")


def main() -> int:
    command = sys.argv[1] if len(sys.argv) > 1 else "toggle"
    if command == "toggle":
        toggle()
    elif command == "cancel":
        cancel()
    elif command == "status":
        state = read_state()
        print(state.get("status", "idle") if state else "idle")
    else:
        print("Usage: voice-typing [toggle|cancel|status]", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
