# Voice Input for Herdr

A small, local-first voice typing tool for Linux Mint. The goal is to dictate into the currently focused application, including Hermes, Codex, Claude and terminal sessions.

## Product rules

- Russian is the first target language.
- Audio recognition should run locally by default.
- The user starts and stops recording with a global F8 hotkey and sees desktop notifications.
- Dictated text is inserted at the cursor. It is never submitted by pressing Enter automatically.
- Keep the recognition engine replaceable so we can compare quality and speed without rebuilding the interface.
- Do not store recordings or model files in Git. Do not store credentials, agent histories, or Herdr's private state here.

## Stages

1. Confirm microphone and graphics access in the user's desktop session after the driver reboot. (Done.)
2. Identify Vulkan device IDs in that desktop session, then compare local ASR engines and choose a Russian model that works well on this laptop. (Device mapping confirmed: NVIDIA is Vulkan GPU1.)
3. Implement a minimal push-to-talk prototype with a preview/cancel path and clipboard-based insertion. (Prototype and F8 X11 hotkey listener are in place; end-to-end dictation still needs a desktop-session check.)
4. Add a Herdr button or panel only after the system-wide workflow is reliable.
5. Keep each reviewed milestone in a Git commit; use a feature branch for experiments and merge to `main` only after review. See [docs/SETUP.md](docs/SETUP.md) for the local setup instructions.

## Current checkpoint

Verified by the user from a normal Linux Mint terminal after reboot:

- NVIDIA GeForce RTX 3050 Mobile, 4 GiB VRAM, driver 595.112.07; `nvidia-smi` works in the desktop session.
- Built-in `SN6140 Analog` capture device is listed by ALSA and PipeWire.
- The agent's shell is isolated from `/dev/nvidia*` and `/dev/snd/*`; its hardware diagnostics are not authoritative.

`whisper.cpp` v1.9.6 is built locally with Vulkan, and the multilingual `large-v3-turbo-q5_0` model is downloaded. The binary lives at `~/.local/src/voice-typing/whisper.cpp/build/bin/whisper-cli`. It is the current backend candidate because its CLI supports selecting a GPU device. Vulkan GPU1 is the NVIDIA RTX 3050. The first model candidate is multilingual `large-v3-turbo-q5_0`; actual Russian accuracy and VRAM use still need a user-session check. The prototype uses F8 to toggle recording, a text review dialog, insertion at the previously focused window, and no automatic Enter/submit. `scripts/install-hotkey.sh` enables its XDG autostart listener; F8 is globally grabbed while that listener runs. Keep the ASR engine replaceable.

Handy remains installed and configured for autostart. It is not part of this project. Preserve its user recordings when removing it.
