#!/usr/bin/env bash
# AgentDesk plan 79: starts whisper-server inside the AgentDesk-AI container.
#
# - The model must be mounted read-only at /models; its SHA-256 must match models.sha256.
# - Listens on 0.0.0.0:8090 so the backend can reach it on the internal Docker network. The port must
#   never be published (docker-compose.yml has no `ports:` for ai-service).
# - Takes no arguments, so a host, --convert or --public can't be added by mistake. Optional settings:
#     WHISPER_MODEL_FILE   default: ggml-large-v3-turbo-q5_0.bin (a name listed in models.sha256)
#     WHISPER_THREADS      default: 4
set -euo pipefail

if [ "$#" -gt 0 ]; then
  echo "docker-entrypoint.sh takes no arguments (refused: $1)." >&2
  exit 2
fi

NAME="${WHISPER_MODEL_FILE:-ggml-large-v3-turbo-q5_0.bin}"
THREADS="${WHISPER_THREADS:-4}"
SUMS=/etc/agentdesk-ai/models.sha256

if ! [[ "$NAME" =~ ^[A-Za-z0-9._-]+\.bin$ ]]; then
  echo "WHISPER_MODEL_FILE must be a plain .bin file name." >&2
  exit 1
fi
MODEL="/models/$NAME"
if [ ! -f "$MODEL" ]; then
  echo "Model file not found at $MODEL. Mount the models folder read-only at /models (see README)." >&2
  exit 1
fi
if ! [[ "$THREADS" =~ ^[1-9][0-9]?$ ]]; then
  echo "WHISPER_THREADS must be a whole number from 1 to 99." >&2
  exit 1
fi

EXPECTED="$(awk -v n="$NAME" '$1 !~ /^#/ && $2 == n { print $1 }' "$SUMS")"
if [ -z "$EXPECTED" ]; then
  echo "No checksum for $NAME in models.sha256: refusing to start." >&2
  exit 1
fi
ACTUAL="$(sha256sum "$MODEL" | awk '{ print $1 }')"
if [ "$ACTUAL" != "$EXPECTED" ]; then
  echo "Checksum mismatch for $NAME: refusing to start." >&2
  exit 1
fi

echo "Starting whisper-server on port 8090 (container network only) with $NAME"
exec /usr/local/bin/whisper-server -m "$MODEL" --host 0.0.0.0 --port 8090 -t "$THREADS" -l auto -bs 1 -bo 1 -nlp
