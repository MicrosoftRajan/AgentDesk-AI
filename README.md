# AgentDesk-AI

Speech-to-text workspace for [AgentDesk](https://github.com/MicrosoftRajan), a clinic app where staff give commands in English, Hindi or Hinglish. It runs [whisper.cpp](https://github.com/ggml-org/whisper.cpp) locally to turn audio into text.

## Status

**Used by AgentDesk for voice input (plans 79 and 80). The mic works in the web app; the check on phones is still to be done.**

- The model is `large-v3-turbo` (`ggml-large-v3-turbo-q5_0.bin`), chosen from the [evaluation](#results-2026-12-20).
- The AgentDesk backend sends audio to `whisper-server` here and returns an editable transcript (`/api/v1/asr`). Only the backend talks to it, never the app.
- The transcript goes into the assistant's message box as a draft. The user checks it and sends it; it is never sent automatically.
- For real use it runs on the Mac with Metal. The Docker CPU image works but is too slow (see [Run it with Docker](#run-it-with-docker-cpu)). No production host has been chosen.
- This is not the Node/TypeScript `agentdesk-ai` service described in AgentDesk plan 76.

## What is in this repository

| Path | In Git? | Purpose |
|---|---|---|
| `README.md`, `.gitignore` | Yes | Setup guide and ignore rules |
| `models.sha256` | Yes | SHA-256 of each model; the start scripts refuse any other file |
| `server/start-whisper-server.sh` | Yes | Local server on the Mac (Metal), `127.0.0.1:8090` only |
| `LOCAL-LLM.md`, `server/start-llama-server.sh` | Yes | Local language model, for development only (plan 89), `127.0.0.1:8080` only |
| `Dockerfile`, `.dockerignore`, `server/docker-entrypoint.sh` | Yes | CPU-only image for docker compose (`ai-service`) |
| `whisper.cpp/` | No | Third-party engine, cloned during setup |
| `whisper.cpp/models/ggml-large-v3-turbo-q5_0.bin` | No | Speech model (547 MiB), downloaded during setup |
| `whisper.cpp/models/ggml-medium-q5_0.bin` | No | Second model, used only by the evaluation |
| `asr-evaluation/evaluate.py` | Yes | Compares model output with the correct text |
| `asr-evaluation/audit_audio.py`, `audit_dataset.py`, `check_clipping.py` | Not yet | Check the recordings and text files |
| `asr-evaluation/clinical-evaluation/` | Partly | Checks clinical details (symptoms, times, names) in the transcripts |
| `asr-evaluation/reports/` | Not yet | JSON reports written by the scripts |
| `asr-evaluation/README.md` | Yes | How to run the evaluation, results and known limits |
| `asr-evaluation/transcripts/` | No | Reference text: what was actually said |
| `asr-evaluation/hypotheses/` | No | Model output |
| `asr-evaluation/audio/` | No | Test recordings, kept on your own machine |

## Setup (macOS)

You need Git, CMake and the Xcode Command Line Tools (`xcode-select --install`).

Run these from the root of this repository:

```bash
# 1. Get whisper.cpp at the version we tested
git clone https://github.com/ggml-org/whisper.cpp.git
cd whisper.cpp
git checkout c331e9ca

# 2. Download the model the backend uses, and check it
sh ./models/download-ggml-model.sh large-v3-turbo-q5_0
cd models && shasum -a 256 -c ../../models.sha256 && cd ..

# 3. Build
cmake -B build -DWHISPER_COREML=OFF
cmake --build build -j --config Release
```

The evaluation also uses the `medium` model: `sh ./models/download-ggml-model.sh medium-q5_0`.

## Usage

Run these from the `whisper.cpp/` folder.

### Transcribe a file

```bash
./build/bin/whisper-cli -m models/ggml-medium-q5_0.bin -f samples/jfk.wav
```

The default language is English. Use `-l hi` for Hindi or `-l auto` to detect the language.

To convert a recording to 16 kHz mono WAV first (needs `ffmpeg`):

```bash
ffmpeg -i input.m4a -ar 16000 -ac 1 -c:a pcm_s16le output.wav
```

### Run the server for the AgentDesk backend (Mac)

From the root of this repository:

```bash
./server/start-whisper-server.sh
```

It checks the model's SHA-256, then runs `whisper-server` on `127.0.0.1:8090` with Metal. It takes no arguments, so a public host can't be passed by mistake (optional settings: `WHISPER_THREADS`, `WHISPER_MODEL_PATH`, `WHISPER_SERVER_BIN`). Then set `ASR_URL=http://127.0.0.1:8090` in `backend/.env`; the backend also needs `ffmpeg` on its `PATH`.

Check it:

```bash
curl -s http://127.0.0.1:8090/health          # {"status":"ok"} once the model is loaded
lsof -iTCP:8090 -sTCP:LISTEN                  # must show 127.0.0.1:8090 only
```

The server has no login or access control, and it has a `/load` route that swaps the model. Keep it on `127.0.0.1` and never expose it to the network or the internet.

### Run it with Docker (CPU)

From the AgentDesk root, after the model is downloaded:

```bash
docker compose --profile ai up -d --build ai-service
```

- The image builds whisper.cpp at commit `c331e9ca` for the CPU only. It runs as a non-root user with a read-only filesystem.
- The model is never in the image. Compose mounts the one file read-only at `/models`, and the entrypoint checks its SHA-256 before starting.
- `ai-service` has no published port and joins only the internal `ai-internal` network (no internet). The backend reaches it at `http://ai-service:8090`, which compose sets as `ASR_URL`.
- **On CPU it is much slower than Metal.** Measured 2026-12-20 in Docker Desktop on an M3 (8 CPUs, 4 GB):

  | Recording | Metal (Mac) | CPU, 4 threads (default) | CPU, 8 threads |
  |---|---|---|---|
  | 20.1 s Hinglish | 2.9 s | 82.4 s | 51.4 s |
  | 30.7 s English | 3.8 s | 119.7 s | not run |

  Building with dot-product and int8 instructions made no real difference (50.0 s). With the backend's 60 s timeout, most recordings longer than about 15 s get 504 on this CPU. Set `WHISPER_THREADS` to the number of CPUs, and measure on the real server before relying on CPU.

## Operations

- **One request at a time.** whisper-server runs one transcription at a time; the backend sends at most one and never abandons it (plan 79, "Persistent inference").
- **Leftover requests.** A backend that dies mid-request (crash, `kill -9`) can leave one request waiting inside whisper-server. It can't be cancelled while it waits; it clears by itself once it gets the model, at its first check. Measured cost of each leftover: about **1.1 s on Metal**, about **26 s on CPU** (on CPU the first check comes only after a full encoder pass). Only a **crash loop** builds these up.
- **Symptom:** whisper-server has 8 worker threads. If leftovers block all 8, `/health` stops answering and the backend's `GET /api/v1/asr/status` reports `available: false`; transcriptions answer 503 or 504.
- **Fix:** restart the service, which clears every leftover (on the Mac, `/health` answered again 0.7 s after starting):
  - Docker: `docker compose --profile ai restart ai-service`
  - Mac: stop `start-whisper-server.sh` (Ctrl-C) and run it again.
  Then fix whatever made the backend crash.

## Evaluation

Measures how accurately Whisper models turn English, Hindi and Hinglish speech into text for AgentDesk. `asr-evaluation/evaluate.py` compares each model's output with a reference text, prints error rates and saves a JSON report. It needs Python 3 and no extra packages.

### Evaluation files

These are all inside `asr-evaluation/`.

| Path | In Git? | Purpose |
|---|---|---|
| `evaluate.py` | Yes | Calculates and prints the scores, and writes `reports/asr-evaluation-report.json` |
| `audit_audio.py` | Not yet | Checks each recording's format, volume, silence and clipping (needs `ffmpeg`) |
| `audit_dataset.py` | Not yet | Checks the text files for bad UTF-8, empty files and duplicates |
| `check_clipping.py` | Not yet | Checks the recordings for clipping only |
| `clinical-evaluation/` | Partly | See [Clinical details check](#clinical-details-check) |
| `reports/` | Not yet | Output of the scripts |
| `audio/` | No | Test recordings (16 kHz mono WAV) |
| `transcripts/` | No | Reference text: exactly what was said |
| `hypotheses/` | No | Model output, one file per recording and model |

The recordings and text files contain personal details, so they stay on your own machine. After a fresh clone, add your own files. Until then, the script reports each test as `SKIPPED`.

### Run the evaluation

First set up whisper.cpp as described in [Setup](#setup-macos). Run every command below from the root of the repository.

```bash
# 1. Create the folders (first time only)
mkdir -p asr-evaluation/audio asr-evaluation/transcripts asr-evaluation/hypotheses

# 2. Download the comparison model (first time only; setup already downloaded large-v3-turbo)
sh ./whisper.cpp/models/download-ggml-model.sh medium-q5_0

# 3. Convert a recording to 16 kHz mono WAV
ffmpeg -i asr-evaluation/audio/hinglish-test-02.m4a \
  -ar 16000 -ac 1 -c:a pcm_s16le asr-evaluation/audio/hinglish-test-02-16k.wav

# 4. Transcribe it (writes hypotheses/hinglish-02-large-turbo.txt).
#    whisper-cli uses beam 5 by default; add -bs 1 -bo 1 for the backend's settings
./whisper.cpp/build/bin/whisper-cli \
  -m whisper.cpp/models/ggml-large-v3-turbo-q5_0.bin \
  -f asr-evaluation/audio/hinglish-test-02-16k.wav \
  -l hi -otxt -of asr-evaluation/hypotheses/hinglish-02-large-turbo

# 5. Print the scores
python3 asr-evaluation/evaluate.py
```

Use `-l en` for English, and `-l hi` for Hindi and Hinglish.

### Add a test

1. Save the recording in `audio/`.
2. Write exactly what was said in `transcripts/`, word for word.
3. Transcribe the recording with each model into `hypotheses/`.
4. Add an entry to `TESTS` in `evaluate.py`. Set `"hinglish": True` to turn on the Hinglish word mapping.

### Reading the scores

- **WER** (word error rate): wrong, missing and extra words, divided by the number of reference words. Lower is better. It can go above 100%.
- **CER** (character error rate): the same, counted by character.
- **S/D/I:** substitutions, deletions and insertions.
- **Baseline:** scores after cleaning up case, punctuation and spacing.
- **Canonicalized** (Hinglish only): scores after `HINGLISH_MAP` also changes Devanagari spellings of English words to Latin script, for example `डॉक्टर` to `doctor`. Without this, a correctly heard word counts as an error.

### Results (2026-12-20)

Both models are the `q5_0` quantized versions. Scores come from the current `evaluate.py`, run on the saved model output.

| Recording | Model | Raw WER | Raw CER | Canonicalized WER | Canonicalized CER |
|---|---|---:|---:|---:|---:|
| English | medium | 19.57% | 5.00% | – | – |
| English | large-v3-turbo | **10.87%** | 6.15% | – | – |
| Hindi | medium | 45.83% | 30.20% | – | – |
| Hindi | large-v3-turbo | **31.25%** | 42.57% | – | – |
| Hinglish 02 | medium | 38.10% | 48.24% | 19.05% | 10.00% |
| Hinglish 02 | large-v3-turbo | **30.95%** | 45.88% | **9.52%** | 5.29% |
| Hinglish 03 | medium | 48.98% | 55.40% | 46.94% | 52.58% |
| Hinglish 03 | large-v3-turbo (B1) | **34.69%** | 46.95% | **24.49%** | 30.05% |
| Hinglish 04 | large-v3-turbo (B1) | 42.55% | 52.63% | 40.43% | 48.80% |
| Hinglish 04 | large-v3-turbo (B5) | 48.94% | 55.98% | 46.81% | 52.15% |
| Hinglish 05 | large-v3-turbo | 55.56% | 58.38% | 51.11% | 51.35% |

- **Model choice:** `large-v3-turbo` has a lower WER than `medium` on all four recordings scored with both. `medium` has the lower CER on English and Hindi, so it isn't better on every measure.
- **Hinglish 02 canonicalized scores are higher than those first published** (7.14% for `large-v3-turbo`), because `HINGLISH_MAP` was cut down to safer spellings. The raw scores did not change.
- **Hinglish 01 is no longer scored,** because its reference doesn't match the recording.

### Results through the AgentDesk API (2026-12-20)

The same recordings, sent through the real backend with the settings it uses (`large-v3-turbo`, B1). This run cleaned up the text in a simpler way, so don't compare it directly with the table above.

| English | Hindi | Hinglish 02 | Hinglish 03 | Hinglish 04 | Hinglish 05 |
|---:|---:|---:|---:|---:|---:|
| 11% | 42% | 29% | 35% | 43% | 33% |

- Each request took 1.8–5.8 s on the Mac (Metal), for recordings of 20–31 s.
- `auto` gave the same text as a fixed language, about 1 s slower.
- Hinglish comes back in Devanagari.

### Clinical details check

`clinical-evaluation/` looks for specific details in four Hinglish transcripts (02 to 05): name, symptoms, temperature, medication history, appointment and request. It compares them with a reference file.

```bash
python3 asr-evaluation/clinical-evaluation/extract_entities.py --test-id hinglish-test-04
python3 asr-evaluation/clinical-evaluation/summarize_evaluations.py   # after running all four tests
```

Result on 2026-12-19: of 41 details checked, 37 correct, 4 uncertain, 0 incorrect. **This is not a clinical accuracy score.** The rules were written with these same recordings in view, and Hinglish 03 uses the hand-edited transcript.

### Hinglish decoding benchmark (2026-12-18)

The same recordings and reference transcripts were evaluated with two decoding settings:

- **B1:** beam 1 / best 1
- **B5:** beam 5 / best 5

| Parameter | Configuration |
|---|---|
| ASR engine | whisper.cpp |
| Model | Whisper Large V3 Turbo, Q5_0 |
| Hardware | Apple Silicon M3, 8 GB unified memory |
| GPU backend | Metal |
| Audio format | PCM WAV, 16 kHz, mono |

#### Raw WER

Lower is better. Raw WER and CER are the primary metrics.

```mermaid
xychart-beta
    title "Raw WER (%) by test and setting"
    x-axis ["02 B1", "02 B5", "03 B1", "03 B5*", "04 B1", "04 B5"]
    y-axis "WER (%)" 0 --> 60
    bar [30.95, 30.95, 34.69, 12.24, 42.55, 48.94]
```

\* Scored from a hand-edited transcript. The unedited output scores 97.96%. See [Verification notes](#verification-notes).

#### Canonicalized WER

Lower is better. This is a supplementary metric: mapping Devanagari spellings to English words can improve a score without improving the transcript.

```mermaid
xychart-beta
    title "Canonicalized WER (%) by test and setting"
    x-axis ["02 B1", "02 B5", "03 B1", "03 B5*", "04 B1", "04 B5"]
    y-axis "WER (%)" 0 --> 60
    bar [9.52, 9.52, 24.49, 12.24, 40.43, 46.81]
```

\* Scored from the same hand-edited transcript.

#### Inference time

Lower is better.

```mermaid
xychart-beta
    title "Inference time (seconds) by test and setting"
    x-axis ["02 B1", "02 B5", "03 B1", "03 B5", "04 B1", "04 B5"]
    y-axis "Seconds" 0 --> 15
    bar [3.70, 3.80, 6.15, 13.62, 4.75, 9.97]
```

#### All numbers

| Test | Setting | Raw WER | Raw CER | Canonicalized WER | Canonicalized CER | Time |
|---|---|---:|---:|---:|---:|---:|
| 02 | B1 | 30.95% | 45.88% | 9.52% | 5.29% | 3.70 s |
| 02 | B5 | 30.95% | 45.88% | 9.52% | 5.29% | 3.80 s |
| 03 | B1 | 34.69% | 46.95% | 24.49% | 30.05% | 6.15 s |
| 03 | B5* | 12.24% | 5.63% | 12.24% | 5.63% | 13.62 s |
| 04 | B1 | 42.55% | 52.63% | 40.43% | 48.80% | 4.75 s |
| 04 | B5 | 48.94% | 55.98% | 46.81% | 52.15% | 9.97 s |

#### Verification notes

The tests were run again on 2026-12-18. Two results above differ from the unedited model output:

| Test | Setting | Reported raw WER | Unedited output, raw WER | Why |
|---|---|---:|---:|---|
| 03 | B5 | 12.24% | 97.96% | The model wrote the message twice. The reported score uses `hinglish-03-large-turbo-clean.txt`, where the first copy was removed. |
| 02 | B1 | 30.95% | 28.57% | The saved Test 02 file matches B5, which is the `whisper-cli` default. A new B1 run gave slightly different text. |

With unedited output, B1 has the lower raw WER in all three tests.

#### Key findings

1. On Test 03, B5 is much better than B1 only after the repeated text is removed.
2. On Test 02, the two settings perform almost the same.
3. On Test 04, B1 performed better and captured the full medical-history request. B5 cut it off.
4. B5 does not consistently improve accuracy, and it took longer in every test.
5. English technical terms inside Hindi speech remain a challenge, especially when Whisper writes them in Devanagari.
6. Medical values and units need separate validation.

#### Conclusion

The backend uses **B1** (beam 1, best-of 1, temperature 0): it was faster in every test and had the lower raw WER on unedited output. Three Hinglish recordings are a small sample, so check this again when there are more.

#### Next steps

- Expand the Hinglish dataset with different speakers and recording conditions.
- Test the clinical details check on new recordings, and agree on a pass mark for names, dates and medicines.
- Choose a production host with a GPU and measure it.

### Known limits

- **Patient names and temperature units can be wrong,** and phrases can be missing or cut off. WER and CER alone do not establish clinical safety.
- **The test set is very small:** seven recordings of 20–31 s.
- **Hinglish 01 is not a fair test,** so `evaluate.py` no longer scores it. Its reference does not appear to match what was said. Correct the reference from the recording before using it again.
- **The canonicalized scores are optimistic.** `HINGLISH_MAP` includes spellings taken from these same model outputs. Test it on new recordings before trusting the scores.
- **The mapping can hide real mistakes.** It accepts misspellings such as `अप्वाइमेंट` as `appointment`.
- **Hindi is scored without the mapping.** Its recording also contains English words, so some correctly heard words count as errors.
- **Small spelling differences count as errors,** such as `हूँ` and `हूं`, or `10` and `दस`.
- **Whisper can add or repeat text.** `large-v3-turbo` added "Thank you." to the English output and repeated a sentence in Hinglish 01. The app lets the user edit the text before sending it, and warns when 6 or more words are repeated in a row.

## Troubleshooting

**`failed to load Core ML model from 'models/ggml-small-encoder.mlmodelc'`**

The build has Core ML turned on, but the Core ML model file is missing. Repeat step 3 of the setup with `-DWHISPER_COREML=OFF`. The Mac's GPU is still used through Metal.

## Privacy rules

- Never commit recordings, transcripts, model output, model files or `.env` files.
- Do not test with real patient audio. Use sample or made-up phrases.
- Check evaluation reports before committing them: they can contain names taken from the transcripts and file paths on your machine.
- In AgentDesk, audio must not be stored or logged, and the user must be able to edit the transcript before it is sent.
- Never publish port 8090 or bind whisper-server to a public address.

## License

whisper.cpp is released under the MIT license. See `whisper.cpp/LICENSE` after setup.
