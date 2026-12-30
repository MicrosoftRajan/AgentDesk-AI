# Local language model (development only)

How to run a small language model on your Mac with [llama.cpp](https://github.com/ggml-org/llama.cpp), for AgentDesk's extraction work (plan 89).

**AgentDesk doesn't use this in production.** It is AgentDesk's only language model (plan 100), for development only: the server uses it when `LOCAL_LLM_URL` is set, with a database on this computer. Drafts from it can't be sent or confirmed. For the Docker backend with a real database, see plan 101 in `docs/12-staff-assistant-local.md`; the server still listens on `127.0.0.1` only. Use made-up sentences only, never real patient data.

## What you need

- An Apple Silicon Mac. Tested on an M3 with 8 GB, macOS 27.3.1.
- About 3 GB of free disk and about 4 GB of memory to spare. On 8 GB, close the browser first.
- `backend/` installed (`npm install`), to run the checks.

## Setup

Run from the root of this repository (`AgentDesk-AI/`).

```bash
# 1. The runtime: official prebuilt llama.cpp v1.2.0 (build b13368), 17.6 MB
mkdir -p llama.cpp models
curl -fL -o llama.cpp/llama.tar.gz https://github.com/ggml-org/llama.cpp/releases/download/b13368/llama-b13368-bin-macos-arm64.tar.gz
echo "615d610946ca893197d29d6fe4fced29db4a65aafc06c6883617902cdf8b066c  llama.cpp/llama.tar.gz" | shasum -a 256 -c -
```

Go on only if that prints `OK`.

```bash
tar -xzf llama.cpp/llama.tar.gz -C llama.cpp && mv llama.cpp/llama-b13368 llama.cpp/b13368 && rm llama.cpp/llama.tar.gz
./llama.cpp/b13368/llama-server --list-devices      # must list MTL0 (Metal)

# 2. The model, 2.5 GB. The start script checks its SHA-256 every time.
curl -fL -C - -o models/Qwen3-4B-Q4_K_M.gguf https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/bc640142c66e1fdd12af0bd68f40445458f3869b/Qwen3-4B-Q4_K_M.gguf
```

Git ignores both folders. Never commit a model, put one in a Docker image or upload one.

### The model

| | |
|---|---|
| Model | Qwen3-4B, by Qwen ([model page](https://huggingface.co/Qwen/Qwen3-4B-GGUF)) |
| Quantization | Q4_K_M, 2,497,280,256 bytes |
| Licence | Apache 2.0 |
| SHA-256 | in `models.sha256` |

This is the original hybrid Qwen3-4B, which can "think" before it answers, so thinking is switched off. It is **not** `Qwen3-4B-Instruct-2507`: Qwen has published no GGUF of that one.

## Start, check, stop

```bash
./server/start-llama-server.sh                    # runs in this terminal
curl -s http://127.0.0.1:8080/health              # {"status":"ok"} when the model is loaded
lsof -nP -iTCP:8080 -sTCP:LISTEN                  # must show 127.0.0.1:8080 only
```

Stop it with **Ctrl-C**. If that terminal is gone: `kill -INT $(pgrep -x llama-server)`. It never starts by itself.

The script takes no arguments. These settings are fixed:

| Setting | Why |
|---|---|
| `127.0.0.1:8080` | This Mac only |
| Context 4096, one request at a time | Bounded memory. An extraction uses about 800–1,250 tokens. |
| `--gpu-layers all` | Everything on Metal |
| `--cache-ram 0` | The default keeps up to 8 GB of old prompts |
| `--reasoning off` | No thinking |
| `--cors-origins localhost,http://host.docker.internal:8080` | By default, any website open in your browser could use the server. Only this computer and its Docker containers get in |
| `--no-ui --no-slots --offline` | Fewer open routes, no downloads |
| `--log-verbosity 3` | Messages and replies are logged only at level 5. **Never raise it.** |
| Empty environment | `LLAMA_ARG_*` variables are ignored |

## Use it from the backend

Run these in `backend/`, with the server running. The settings apply only to that terminal, so don't put them in `backend/.env`.

```bash
export LOCAL_LLM_URL=http://127.0.0.1:8080
export LOCAL_LLM_MODEL=qwen3-4b
export LOCAL_LLM_CAPABILITIES=json_schema,json_object,thinking_control

npm run llm:smoke                # 15 fixed sentences
npm run llm:smoke -- --sample    # 48 dev cases of the extraction dataset
```

Reports go to `backend/eval/reports/` (ignored by git). `npm run test:llm` checks the connection itself. It starts its own server, so stop yours first.

`json_schema` is the mode to use: the server really enforces it. `json_object` also works, but promises only JSON, not our fields.

## Measured on an M3 with 8 GB (2026-12-27)

VS Code and Chrome were open.

| | |
|---|---|
| Ready after start | 7–13 s, including the checksum |
| First request | 3.1–4.4 s |
| Later requests | 1.5–2.5 s, median about 1.8 s |
| Writing speed | about 31 tokens a second |
| Free memory (macOS figure) | 63% before, about 15% with the model loaded |
| Swap | **+1.95 GB on the first start**; at most +0.4 GB on the second |

The first start pushed other apps into swap. **8 GB is enough for one developer testing, with little to spare.** GPU use wasn't measured.

**Don't run it together with whisper-server on 8 GB.** Use one after the other. AgentDesk's test app does this by itself (`AI_MANAGED_MODELS=1`, plan 105).

## Problems

| What you see | What to do |
|---|---|
| `Port 8080 is already in use` | `lsof -nP -iTCP:8080 -sTCP:LISTEN`, then stop that program |
| `Checksum mismatch` | Delete the model file and download it again |
| `[llm] local failed: network` | The server isn't running |
| `http_503` | The model is still loading |
| `http_400` | The prompt is longer than the context |
| `timeout` | Usually memory: close other apps. The first request is the slowest. |
| The Mac becomes slow | Stop the server; check `sysctl vm.swapusage` |

`--cache-idle-slots requires --cache-ram` in the log is harmless.

## Privacy and security

- Made-up data only. **A local model isn't automatically HIPAA-compliant or ready for production.**
- The server has no login. While it runs, any program on this Mac can use it.
- Never open it to the network: no `0.0.0.0`, tunnel, reverse proxy or published Docker port.
- The last message stays in the server's memory until the next one or a stop. macOS may write memory to its (encrypted) swap.
- Readable JSON isn't the same as a correct answer. Every reply still goes through the extraction contract, and nothing here can book, move or cancel.

## Open problems before this model may be used for real

Phase 2.7 measured the model on 588 made-up sentences: **blocked.** Phase 2.8 connected it for development only and tested 100 new sentences: **still blocked.** All numbers are in the backend, in `eval/extraction/RESULTS-2.7.md` and `RESULTS-2.8.md`.

| Problem | Status |
|---|---|
| A kind of doctor ("skin doctor") accepted as a name | Fixed in the extraction contract |
| A relative's visit accepted for the person named | Fixed in the extraction contract |
| A person who only passed the message on is taken as the patient | Not seen in the 40 newest sentences of this kind. **The caller can still be taken as the doctor** (`hl-relayed-607`). |
| **A patient accepted although the speaker isn't sure who it is** (`hi-ambiguous_patient-601`) | **Open. Keeps drafts from being sent.** |
| A new time given as the old one when a visit is moved | Better with the new prompt, 84% right on new sentences. The contract asks, so nothing wrong is accepted. |
| Intent right in 86% of new sentences (target 95%) | Open. Mostly extra questions and refusals. |

**Memory on an 8 GB Mac.** The server needs about 3.3 GB, and three benchmark runs had to stop because of swap.
- Close the browser and other large apps before starting it, and don't run it together with Whisper.
- Stop it if swap grows by more than 1.5 GB (`sysctl vm.swapusage`). `npm run llm:bench` checks this; the start script doesn't.
- Don't treat this Mac as a production host, or its speed as production speed.

`LLM_CONTEXT=2048` saves about 0.3 GB, but a long Hindi message and its reply may not fit. 4096 is the default.

## Remove it

Delete `llama.cpp/` and `models/`. Nothing is installed anywhere else.
