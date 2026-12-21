#!/usr/bin/env bash
# Plan 79 (AgentDesk): starts whisper-server for LOCAL DEVELOPMENT on the Mac (Metal).
#
# - Listens on 127.0.0.1:8090 only. whisper-server has no login and has a model-swapping /load route,
#   so it must never be reachable from the network. Docker uses its own command instead (Dockerfile).
# - Checks the model's SHA-256 against ../models.sha256 before starting.
# - Takes no arguments, so a host, --convert or --public can't be passed by mistake. Optional settings:
#     WHISPER_SERVER_BIN   default: ../whisper.cpp/build/bin/whisper-server
#     WHISPER_MODEL_PATH   default: ../whisper.cpp/models/ggml-large-v3-turbo-q5_0.bin
#     WHISPER_THREADS      default: 4
# - Decoding defaults match what the AgentDesk backend sends on every request (it always sets them):
#   language auto, beam 1, best-of 1, no extra language-probability pass.
set -euo pipefail

if [ "$#" -gt 0 ]; then
  echo "start-whisper-server.sh takes no arguments (refused: $1). It always listens on 127.0.0.1:8090." >&2
  exit 2
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIN="${WHISPER_SERVER_BIN:-$ROOT/whisper.cpp/build/bin/whisper-server}"
MODEL="${WHISPER_MODEL_PATH:-$ROOT/whisper.cpp/models/ggml-large-v3-turbo-q5_0.bin}"
THREADS="${WHISPER_THREADS:-4}"
SUMS="$ROOT/models.sha256"

if [ ! -x "$BIN" ]; then
  echo "whisper-server not found or not executable at $BIN. Build whisper.cpp first (see README)." >&2
  exit 1
fi
if [ ! -f "$MODEL" ]; then
  echo "Model file not found at $MODEL. Download it first (see README)." >&2
  exit 1
fi
if ! [[ "$THREADS" =~ ^[1-9][0-9]?$ ]]; then
  echo "WHISPER_THREADS must be a whole number from 1 to 99." >&2
  exit 1
fi

NAME="$(basename "$MODEL")"
EXPECTED="$(awk -v n="$NAME" '$1 !~ /^#/ && $2 == n { print $1 }' "$SUMS")"
if [ -z "$EXPECTED" ]; then
  echo "No checksum for $NAME in models.sha256: refusing to start." >&2
  exit 1
fi
if command -v sha256sum >/dev/null 2>&1; then
  ACTUAL="$(sha256sum "$MODEL" | awk '{ print $1 }')"
else
  ACTUAL="$(shasum -a 256 "$MODEL" | awk '{ print $1 }')"
fi
if [ "$ACTUAL" != "$EXPECTED" ]; then
  echo "Checksum mismatch for $NAME: refusing to start. Download the model again (see README)." >&2
  exit 1
fi

echo "Starting whisper-server on 127.0.0.1:8090 with $NAME"
exec "$BIN" -m "$MODEL" --host 127.0.0.1 --port 8090 -t "$THREADS" -l auto -bs 1 -bo 1 -nlp
