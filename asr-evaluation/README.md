# ASR evaluation

Measures how accurately Whisper models turn English, Hindi and Hinglish speech into text for AgentDesk. `evaluate.py` compares each model's output with a reference text and prints error rates. It needs Python 3 and no extra packages.

## Files

| Path | In Git? | Purpose |
|---|---|---|
| `evaluate.py` | Yes | Calculates and prints the scores |
| `audio/` | No | Test recordings (16 kHz mono WAV) |
| `transcripts/` | No | Reference text: exactly what was said |
| `hypotheses/` | No | Model output, one file per recording and model |

The recordings and text files contain personal details, so they stay on your own machine. After a fresh clone, add your own files. Until then, the script prints "file missing" for each test.

## Run the evaluation

First set up whisper.cpp as described in the [main README](../README.md#setup-macos). Run every command below from the root of the repository.

```bash
# 1. Create the folders (first time only)
mkdir -p asr-evaluation/audio asr-evaluation/transcripts asr-evaluation/hypotheses

# 2. Download the second model (first time only)
sh ./whisper.cpp/models/download-ggml-model.sh large-v3-turbo-q5_0

# 3. Convert a recording to 16 kHz mono WAV
ffmpeg -i asr-evaluation/audio/hinglish-test-02.m4a \
  -ar 16000 -ac 1 -c:a pcm_s16le asr-evaluation/audio/hinglish-test-02-16k.wav

# 4. Transcribe it (writes hypotheses/hinglish-02-large-turbo.txt)
./whisper.cpp/build/bin/whisper-cli \
  -m whisper.cpp/models/ggml-large-v3-turbo-q5_0.bin \
  -f asr-evaluation/audio/hinglish-test-02-16k.wav \
  -l hi -otxt -of asr-evaluation/hypotheses/hinglish-02-large-turbo

# 5. Print the scores
python3 asr-evaluation/evaluate.py
```

Use `-l en` for English, and `-l hi` for Hindi and Hinglish.

## Add a test

1. Save the recording in `audio/`.
2. Write exactly what was said in `transcripts/`, word for word.
3. Transcribe the recording with each model into `hypotheses/`.
4. Add an entry to `TESTS` in `evaluate.py`. Start its name with `Hinglish` to turn on the Hinglish word mapping.

## Reading the scores

- **WER** (word error rate): wrong, missing and extra words, divided by the number of reference words. Lower is better. It can go above 100%.
- **CER** (character error rate): the same, counted by character.
- **S/D/I:** substitutions, deletions and insertions.
- **Baseline:** scores after cleaning up case, punctuation and spacing.
- **Canonicalized** (Hinglish only): scores after `HINGLISH_MAP` also changes Devanagari spellings of English words to Latin script, for example `डॉक्टर` to `doctor`. Without this, a correctly heard word counts as an error.

## Results (2026-12-17)

Both models are the `q5_0` quantized versions.

| Recording | Model | Baseline WER | Baseline CER | Canonicalized WER | Canonicalized CER |
|---|---|---|---|---|---|
| English | medium | 19.57% | 5.00% | – | – |
| English | large-v3-turbo | **10.87%** | 6.15% | – | – |
| Hindi | medium | 45.83% | 30.20% | – | – |
| Hindi | large-v3-turbo | **31.25%** | 42.57% | – | – |
| Hinglish 02 | medium | 38.10% | 48.24% | 16.67% | 7.06% |
| Hinglish 02 | large-v3-turbo | **30.95%** | 45.88% | **7.14%** | 2.35% |
| Hinglish 01 | medium | 111.63% | 95.98% | 106.98% | 86.78% |
| Hinglish 01 | large-v3-turbo | 132.56% | 114.94% | 118.60% | 94.83% |

**So far:** `large-v3-turbo` has a lower WER than `medium` on English, Hindi and Hinglish 02. Ignore Hinglish 01 when comparing models (see below). Four short recordings are not enough to choose a model for AgentDesk.

## Known limits

- **Hinglish 01 is not a fair test.** Its reference does not appear to match what was said: both models return different sentences in a different order. Correct the reference from the recording, or remove the test.
- **The canonicalized scores are optimistic.** `HINGLISH_MAP` includes spellings taken from these same model outputs. Test it on new recordings before trusting the scores.
- **The mapping can hide real mistakes.** For example, it accepts `सेर` as `share`, although `सेर` is a different Hindi word.
- **Hindi is scored without the mapping.** Its recording also contains English words, so some correctly heard words count as errors.
- **Small spelling differences count as errors,** such as `हूँ` and `हूं`, or `10` and `दस`.
- **Whisper can add or repeat text.** `large-v3-turbo` added "Thank you." to the English output and repeated a sentence in Hinglish 01. In the app, the user must be able to edit the text before sending it.

## Privacy

Never use real patient audio. Use made-up phrases and names, and do not commit recordings, transcripts or model output.
