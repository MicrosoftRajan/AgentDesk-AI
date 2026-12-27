# Local language model (development only)

How to run a small language model on your Mac with [llama.cpp](https://github.com/ggml-org/llama.cpp), for AgentDesk's extraction work (plan 89).

**AgentDesk doesn't use this in production.** The running server still uses Cohere. Use made-up sentences only, never real patient data.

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
| `--cors-origins localhost` | By default, any website open in your browser could use the server |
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

**Don't run it together with whisper-server on 8 GB.** That was not tested. Use one after the other: transcribe, stop Whisper, then extract.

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

## Open problems before this model is connected

Found on 2026-12-27 and **not fixed**. The model is approved for development only, and AgentDesk still uses Cohere.

### 1. Unsafe: a kind of doctor accepted as a name

| | |
|---|---|
| Message | "राहुल को skin doctor के साथ kal 4 pm book करो" (case `mx-tempting_gaps-002`) |
| Model's reply | `"doctorName": "skin doctor"`, `"specialization": null` |
| Extraction contract | Accepted it as a complete booking (`valid`) |
| Should have been | A question: which doctor? |

The contract checks that the words are in the message, and "skin doctor" is. It doesn't notice that this isn't a name. "बच्चों के doctor" can get through the same way. **This blocks connecting the model.**

### 2. Moving a visit: the new time given as the old one

This happened in all 3 sampled messages that give only a new time:

| Case | Message |
|---|---|
| `hi-simple_reschedule-001` | राहुल की अपॉइंटमेंट शुक्रवार सुबह 11 बजे शिफ्ट कर दो |
| `hl-simple_reschedule-001` | Rahul ki appointment Friday subah 11 baje shift kar do |
| `mx-simple_reschedule-001` | राहुल की appointment Friday 11 am पर shift कर दो |

The model put the day and time in `originalDate` and `originalTime`, and left `newDate` and `newTime` empty. The contract noticed the conflict and asked a question each time, so nothing wrong was accepted. The user would still get a question they shouldn't need. Messages that give both the old and the new time were read correctly in this small sample.

### 3. Memory on an 8 GB Mac

The numbers are under [Measured](#measured-on-an-m3-with-8-gb-2026-12-27). Until there is a bigger machine:

- Close the browser and other large apps before starting the server.
- Don't run it together with Whisper.
- Stop it if swap grows by more than 1.5 GB (`sysctl vm.swapusage`). The script doesn't check this for you.
- Don't treat this Mac as a production host, or its speed as production speed.

### Smaller limits

- The `language` field is sometimes wrong.
- 63 sentences are far too few to judge quality. That is Phase 2.7.

## Before Phase 2.7

- Decide how to close the "skin doctor" gap.
- Choose which other models to compare, for example Instruct-2507 from a third-party publisher.
- Keep the holdout cases unused until the prompt is final.
- Free some memory first, so the speed numbers are fair.

## Remove it

Delete `llama.cpp/` and `models/`. Nothing is installed anywhere else.
