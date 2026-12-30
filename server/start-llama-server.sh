#!/usr/bin/env bash
# Plan 89 (AgentDesk): starts llama-server for LOCAL DEVELOPMENT on the Mac (Metal), with synthetic data
# only. The AgentDesk server uses it when LOCAL_LLM_URL is set, never in production. Guide: ../LOCAL-LLM.md
#
# - Listens on 127.0.0.1:8080 only. llama-server has no login, so it must never be reachable from the
#   network, a tunnel, a proxy or a published Docker port.
# - Checks the model's SHA-256 against ../models.sha256, and that the port is free, before starting.
# - Takes no arguments, so a host, a tool or a prompt log can't be added by mistake. It also starts with
#   an empty environment: llama-server reads LLAMA_ARG_* variables, which could do the same.
# - Runs in the foreground. Stop it with Ctrl-C. Optional settings:
#     LLAMA_SERVER_BIN   default: ../llama.cpp/b13368/llama-server
#     LLM_MODEL_PATH     default: ../models/Qwen3-4B-Q4_K_M.gguf
#     LLM_CONTEXT        4096 (default) or 2048, nothing else
set -euo pipefail

if [ "$#" -gt 0 ]; then
  echo "start-llama-server.sh takes no arguments (refused: $1). It always listens on 127.0.0.1:8080." >&2
  exit 2
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIN="${LLAMA_SERVER_BIN:-$ROOT/llama.cpp/b13368/llama-server}"
MODEL="${LLM_MODEL_PATH:-$ROOT/models/Qwen3-4B-Q4_K_M.gguf}"
SUMS="$ROOT/models.sha256"
CONTEXT="${LLM_CONTEXT:-4096}"

if [ "$CONTEXT" != 4096 ] && [ "$CONTEXT" != 2048 ]; then
  echo "LLM_CONTEXT must be 4096 or 2048." >&2
  exit 2
fi

if [ ! -x "$BIN" ]; then
  echo "llama-server not found or not executable at $BIN. See LOCAL-LLM.md." >&2
  exit 1
fi
if [ ! -f "$MODEL" ]; then
  echo "Model file not found at $MODEL. See LOCAL-LLM.md." >&2
  exit 1
fi

NAME="$(basename "$MODEL")"
EXPECTED="$(awk -v n="$NAME" '$1 !~ /^#/ && $2 == n { print $1 }' "$SUMS")"
if [ -z "$EXPECTED" ]; then
  echo "No checksum for $NAME in models.sha256: refusing to start." >&2
  exit 1
fi
# macOS's own sha256sum needs 1.5 s for this file, shasum 6 s (AgentDesk plan 105).
if [ -x /sbin/sha256sum ]; then
  ACTUAL="$(/sbin/sha256sum "$MODEL" | awk '{ print $1 }')"
else
  ACTUAL="$(shasum -a 256 "$MODEL" | awk '{ print $1 }')"
fi
if [ "$ACTUAL" != "$EXPECTED" ]; then
  echo "Checksum mismatch for $NAME: refusing to start. Download the model again (see LOCAL-LLM.md)." >&2
  exit 1
fi
if /usr/sbin/lsof -nP -iTCP:8080 -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Port 8080 is already in use: refusing to start. See who has it: lsof -nP -iTCP:8080 -sTCP:LISTEN" >&2
  exit 1
fi

# --cache-ram 0: the default keeps up to 8 GB of old prompts in memory.
# --cors-origins: the default lets any website open in the browser call the server. The second name is the one a
#   Docker container on this computer uses (plan 101); every other host or website still gets 403.
# --log-verbosity 3: request and reply bodies are logged only from level 5.
echo "Starting llama-server on 127.0.0.1:8080 with $NAME"
exec /usr/bin/env -i HOME="${HOME:-/}" PATH=/usr/bin:/bin "$BIN" \
  --model "$MODEL" --alias qwen3-4b --host 127.0.0.1 --port 8080 \
  --ctx-size "$CONTEXT" --parallel 1 --gpu-layers all --cache-ram 0 --predict 1000 \
  --reasoning off --cors-origins localhost,http://host.docker.internal:8080 --no-ui --no-slots --offline --log-verbosity 3
