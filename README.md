# AgentDesk-AI

Speech-to-text workspace for [AgentDesk](https://github.com/MicrosoftRajan), a clinic app where staff give commands in English, Hindi or Hinglish. It runs [whisper.cpp](https://github.com/ggml-org/whisper.cpp) locally to turn audio into text.

## Status

**Experimental. Not connected to the AgentDesk app or backend.**

- Voice input in the app is planned for a later phase (70h). No speech model has been chosen yet.
- First tests use the multilingual `medium-q5_0` model with one recording each in English, Hindi and Hinglish. English works well. Hindi and Hinglish are not accurate enough yet. See [Evaluation](#evaluation).
- This is not the Node/TypeScript `agentdesk-ai` service described in AgentDesk plan 76.

## What is in this repository

| Path | In Git? | Purpose |
|---|---|---|
| `README.md`, `.gitignore` | Yes | Setup guide and ignore rules |
| `whisper.cpp/` | No | Third-party engine, cloned during setup |
| `whisper.cpp/models/ggml-medium-q5_0.bin` | No | Speech model (514 MiB), downloaded during setup |
| `asr-evaluation/evaluate.py` | Yes | Compares model output with the correct text |
| `asr-evaluation/transcripts/` | Yes | Reference text: what was actually said |
| `asr-evaluation/hypotheses/` | Yes | Model output |
| `asr-evaluation/audio/` | No | Test recordings, kept on your own machine |

## Setup (macOS)

You need Git, CMake and the Xcode Command Line Tools (`xcode-select --install`).

Run these from the root of this repository:

```bash
# 1. Get whisper.cpp at the version we tested
git clone https://github.com/ggml-org/whisper.cpp.git
cd whisper.cpp
git checkout c331e9ca

# 2. Download the multilingual "medium" model (quantized)
sh ./models/download-ggml-model.sh medium-q5_0

# 3. Build
cmake -B build -DWHISPER_COREML=OFF
cmake --build build -j --config Release
```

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

### Run the local HTTP server

```bash
./build/bin/whisper-server -m models/ggml-medium-q5_0.bin --port 8080
```

In another terminal:

```bash
curl http://127.0.0.1:8080/inference \
  -F file=@samples/jfk.wav \
  -F response_format=json
```

The server has no login or access control. Keep it on `127.0.0.1` and never expose it to the internet.

## Evaluation

`asr-evaluation/` measures how close the model's text is to what was said. It needs Python 3 and no extra packages.

- **WER** (word error rate): share of words that are wrong, missing or extra. Lower is better, and it can go above 100%.
- **CER** (character error rate): the same, counted by character.
- **S/D/I:** substitutions, deletions and insertions.

### Run it

From the root of this repository:

```bash
# 1. Transcribe a recording (writes asr-evaluation/hypotheses/hindi-medium.txt)
./whisper.cpp/build/bin/whisper-cli \
  -m whisper.cpp/models/ggml-medium-q5_0.bin \
  -f asr-evaluation/audio/hindi-clean-16k.wav \
  -l hi -otxt -of asr-evaluation/hypotheses/hindi-medium

# 2. Compare all languages
python3 asr-evaluation/evaluate.py
```

Use `-l en` for English and `-l hi` for Hindi and Hinglish. The file names are listed in `TESTS` in `evaluate.py`.

### First results (2026-12-17, `medium-q5_0`)

| Language | WER from `evaluate.py` | WER with vowel signs kept |
|---|---|---|
| English | 19.57% | 19.57% |
| Hindi | 42.42% | 45.83% |
| Hinglish | 130.36% | 111.63% |

There is only one short recording per language, so these numbers are not enough to choose a model.

### Known issues

- **Hindi text is split incorrectly.** `normalize()` removes Devanagari vowel signs, so `मेरा` becomes `म र`. Do not rely on the script's Hindi and Hinglish scores until this is fixed. The last column above shows the scores without this bug.
- **Different scripts count as errors.** The references write English words in Latin script (`doctor`), but the model often writes them in Devanagari (`डॉक्टर`). A correctly heard word is then marked wrong.
- **The Hinglish reference may not be word for word.** The model output differs from it in sentence order and content. Check it against the recording.

## Troubleshooting

**`failed to load Core ML model from 'models/ggml-small-encoder.mlmodelc'`**

The build has Core ML turned on, but the Core ML model file is missing. Repeat step 3 of the setup with `-DWHISPER_COREML=OFF`. The Mac's GPU is still used through Metal.

## Privacy rules

- Never commit recordings, model files or `.env` files.
- Commit only made-up test transcripts, with no real names or personal details.
- Do not test with real patient audio. Use sample or made-up phrases.
- In AgentDesk, audio must not be stored or logged, and the user must be able to edit the transcript before it is sent.

## License

whisper.cpp is released under the MIT license. See `whisper.cpp/LICENSE` after setup.
