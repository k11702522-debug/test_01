# Local setup

The dictation tool uses PipeWire for recording, upstream `whisper.cpp` built with Vulkan for local recognition, and XClip/XDoTool to paste at the cursor. The audio file and transcript are temporary files in the user's runtime directory and are removed after the attempt. The model and third-party build live outside this Git repository.

## Build the local recognition backend

Run in a normal Linux Mint terminal, not the isolated agent shell:

```bash
sudo apt update
sudo apt install build-essential cmake libvulkan-dev spirv-headers glslc xclip
cd ~/Hermes_Workspace/voice-typing
./scripts/install-whisper-backend.sh
```

The script clones the upstream `whisper.cpp` v1.9.6 tag to `~/.local/src/voice-typing/whisper.cpp`, builds its `whisper-cli` with Vulkan, and downloads the multilingual `large-v3-turbo-q5_0` model to `~/.local/share/voice-typing/models/`. It does not install system packages or use `sudo` itself.

The current laptop's `vulkaninfo` lists the RTX 3050 as GPU1. The dictation command uses device 1 by default. Change it for a session with `VOICE_TYPING_DEVICE=0` or `VOICE_TYPING_DEVICE=1` if the backend's own device listing differs.

## Start/stop dictation

The same command toggles recording:

```bash
~/Hermes_Workspace/voice-typing/bin/voice-typing toggle
```

First invocation starts recording; the next stops it, transcribes in Russian, and pastes the text into the window that was focused when recording began. Check the text in the composer and press Enter yourself when ready. The tool never presses Enter or submits the message.

Useful commands:

```bash
~/Hermes_Workspace/voice-typing/bin/voice-typing status
~/Hermes_Workspace/voice-typing/bin/voice-typing cancel
```

## Enable the F8 hotkey

Install the user-session listener and its desktop autostart entry:

```bash
cd ~/Hermes_Workspace/voice-typing
./scripts/install-hotkey.sh
```

The listener grabs F8 globally. Press F8 once to begin recording and again to stop and transcribe. The result is pasted directly into the original window, so you can check it and press Enter yourself. If the listener cannot connect to the current desktop session, log out and back in once; the autostart entry will start it then. To remove the hotkey listener later, run `./scripts/uninstall-hotkey.sh`.

The same action remains available from a terminal with `bin/voice-typing toggle`.

If Vulkan cannot allocate enough GPU memory, the tool automatically retries recognition on the CPU; this fallback can take longer. Diagnostic details are written to `~/.local/state/voice-typing/voice-typing.log`. The log contains audio duration/level and Whisper errors, never the recording or recognized text.

Herdr and other terminal windows use their terminal paste shortcut (`Ctrl+Shift+V`, or `Shift+Insert` for XTerm). Other application windows use `Ctrl+V`.
