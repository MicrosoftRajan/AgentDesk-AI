from pathlib import Path
import re
import unicodedata



BASE_DIR = Path(__file__).parent


TESTS = {
    "Hindi": {
        "reference": "transcripts/hindi-clean-16k.txt",
        "hypothesis": "hypotheses/hindi-medium.txt",
    },
    "Hinglish": {
        "reference": "transcripts/hinglish-test-16k.txt",
        "hypothesis": "hypotheses/hinglish-medium.txt",
    },
    "English": {
    "reference": "transcripts/english-test-16k.txt",
    "hypothesis": "hypotheses/english-medium.txt",
    },
}

def normalize(text):
    """Normalize Unicode, punctuation and whitespace."""
    text = unicodedata.normalize("NFC", text)
    text = text.lower()
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    return " ".join(text.split())


def edit_distance(reference, hypothesis):
    """Return substitutions, deletions, insertions and total errors."""
    rows = len(reference) + 1
    cols = len(hypothesis) + 1

    dp = [[0] * cols for _ in range(rows)]

    for i in range(rows):
        dp[i][0] = i

    for j in range(cols):
        dp[0][j] = j

    for i in range(1, rows):
        for j in range(1, cols):
            cost = 0 if reference[i - 1] == hypothesis[j - 1] else 1

            dp[i][j] = min(
                dp[i - 1][j] + 1,       # Deletion
                dp[i][j - 1] + 1,       # Insertion
                dp[i - 1][j - 1] + cost  # Substitution
            )

    # Backtrack to count error types.
    i, j = len(reference), len(hypothesis)
    substitutions = deletions = insertions = 0

    while i > 0 or j > 0:
        if (
            i > 0 and j > 0
            and reference[i - 1] == hypothesis[j - 1]
            and dp[i][j] == dp[i - 1][j - 1]
        ):
            i -= 1
            j -= 1

        elif (
            i > 0 and j > 0
            and dp[i][j] == dp[i - 1][j - 1] + 1
        ):
            substitutions += 1
            i -= 1
            j -= 1

        elif i > 0 and dp[i][j] == dp[i - 1][j] + 1:
            deletions += 1
            i -= 1

        else:
            insertions += 1
            j -= 1

    return substitutions, deletions, insertions


def evaluate(reference, hypothesis):
    ref_words = normalize(reference).split()
    hyp_words = normalize(hypothesis).split()

    ref_chars = list(normalize(reference).replace(" ", ""))
    hyp_chars = list(normalize(hypothesis).replace(" ", ""))

    word_errors = edit_distance(ref_words, hyp_words)
    char_errors = edit_distance(ref_chars, hyp_chars)

    wer = sum(word_errors) / len(ref_words) if ref_words else 0
    cer = sum(char_errors) / len(ref_chars) if ref_chars else 0

    return {
        "reference_words": len(ref_words),
        "hypothesis_words": len(hyp_words),
        "WER": wer,
        "CER": cer,
        "word_errors": word_errors,
        "char_errors": char_errors,
    }


for language, files in TESTS.items():
    reference_path = BASE_DIR / files["reference"]
    hypothesis_path = BASE_DIR / files["hypothesis"]

    if not reference_path.exists() or not hypothesis_path.exists():
        print(f"\n{language}: Missing file!")
        continue

    reference = reference_path.read_text(encoding="utf-8")
    hypothesis = hypothesis_path.read_text(encoding="utf-8")

    result = evaluate(reference, hypothesis)

    print(f"\n{'=' * 45}")
    print(f"{language} Evaluation")
    print(f"{'=' * 45}")
    print(f"Reference words : {result['reference_words']}")
    print(f"Hypothesis words: {result['hypothesis_words']}")
    print(f"WER             : {result['WER']:.2%}")
    print(f"CER             : {result['CER']:.2%}")
    print(f"Word S/D/I      : {result['word_errors']}")
    print(f"Character S/D/I : {result['char_errors']}")