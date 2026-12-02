#!/usr/bin/env bash
set -euo pipefail

# Build upstream whisper.cpp with Vulkan support outside the Git repository.
# Dependencies are intentionally not installed by this script.
for command in git cmake glslc xclip; do
  if ! command -v "$command" >/dev/null 2>&1; then
    printf 'Missing prerequisite: %s\n' "$command" >&2
    printf 'Install packages: build-essential cmake git libvulkan-dev spirv-headers glslc xclip\n' >&2
    exit 1
  fi
done
if [[ ! -f /usr/include/vulkan/vulkan.h ]]; then
  printf 'Missing Vulkan development headers. Install package: libvulkan-dev\n' >&2
  exit 1
fi
if ! dpkg-query -W -f='${db:Status-Abbrev}' spirv-headers 2>/dev/null | grep -q '^ii'; then
  printf 'Missing SPIR-V CMake headers package. Install package: spirv-headers\n' >&2
  exit 1
fi

SOURCE_DIR="$HOME/.local/src/voice-typing/whisper.cpp"
BUILD_DIR="$SOURCE_DIR/build"
MODEL_DIR="$HOME/.local/share/voice-typing/models"
INSTALL_DIR="$HOME/.local/opt/voice-typing"
mkdir -p "$(dirname "$SOURCE_DIR")" "$MODEL_DIR" "$INSTALL_DIR"

if [[ -e "$SOURCE_DIR" ]]; then
  if [[ ! -d "$SOURCE_DIR/.git" ]]; then
    printf 'Refusing to overwrite non-Git directory: %s\n' "$SOURCE_DIR" >&2
    exit 1
  fi
  if [[ -n "$(git -C "$SOURCE_DIR" status --porcelain)" ]]; then
    printf 'Upstream checkout has local changes; inspect it before updating: %s\n' "$SOURCE_DIR" >&2
    exit 1
  fi
else
  git clone --depth 1 --branch v1.9.6 https://github.com/ggml-org/whisper.cpp.git "$SOURCE_DIR"
fi

cmake -S "$SOURCE_DIR" -B "$BUILD_DIR" -DGGML_VULKAN=ON -DCMAKE_BUILD_TYPE=Release
cmake --build "$BUILD_DIR" --config Release --target whisper-cli -j2
"$SOURCE_DIR/models/download-ggml-model.sh" large-v3-turbo-q5_0 "$MODEL_DIR"

printf '\nBuilt: %s\nModel directory: %s\n' "$BUILD_DIR/bin/whisper-cli" "$MODEL_DIR"
printf 'Vulkan GPU1 is NVIDIA on this laptop. The app default is device 1; override with VOICE_TYPING_DEVICE.\n'
