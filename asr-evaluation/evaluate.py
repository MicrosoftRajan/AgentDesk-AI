
from pathlib import Path
import re
import unicodedata


# ==================================================
# 1. HINGLISH NORMALIZATION DICTIONARY
# ==================================================

HINGLISH_MAP = {
    "डॉक्टर": "doctor",
    "अप्वाइमेंट": "appointment",
    "अपॉईमेंट": "appointment",
    "बुक": "book",
    "हैडेक": "headache",
    "हैड़ेक": "headache",
    "पॉसिबल": "possible",
    "रिमाइंडर": "reminder",
    "कंसॉलतेशन": "consultation",
    "कंसल्टेशन": "consultation",
    "रिपोट": "report",
    "रिपोर्ट": "report",
    "सेर": "share",
    "सेयर": "share",
}


# ==================================================
# 2. PROJECT PATH
# ==================================================

BASE_DIR = Path(__file__).parent


# ==================================================
# 3. TEST DATASET
# ==================================================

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

    "English Large Turbo": {
        "reference": "transcripts/english-test-16k.txt",
        "hypothesis": "hypotheses/english-large-turbo.txt",
    },

    "Hindi Large Turbo": {
        "reference": "transcripts/hindi-clean-16k.txt",
        "hypothesis": "hypotheses/hindi-large-turbo.txt",
    },

    "Hinglish Large Turbo": {
        "reference": "transcripts/hinglish-test-16k.txt",
        "hypothesis": "hypotheses/hinglish-large-turbo.txt",
    },

    "Hinglish 02 Medium": {
        "reference": "transcripts/hinglish-test-02-16k.txt",
        "hypothesis": "hypotheses/hinglish-02-medium.txt",
    },

    "Hinglish 02 Large Turbo": {
        "reference": "transcripts/hinglish-test-02-16k.txt",
        "hypothesis": "hypotheses/hinglish-02-large-turbo.txt",
    },
    "Hinglish 02 Large Turbo": {
        "reference": "transcripts/hinglish-test-02-16k.txt",
        "hypothesis": "hypotheses/hinglish-02-large-turbo.txt",
    },
    "Hinglish 03 Medium": {
        "reference": "transcripts/hinglish-test-03-16k.txt",
        "hypothesis": "hypotheses/hinglish-03-medium.txt",
    },

    "Hinglish 03 Large Turbo": {
        "reference": "transcripts/hinglish-test-03-16k.txt",
        "hypothesis": "hypotheses/hinglish-03-large-turbo-clean.txt",
    },
    "Hinglish 03 Large Turbo Fast Auto": {
        "reference": "transcripts/hinglish-test-03-16k.txt",
        "hypothesis": "hypotheses/hinglish-03-large-turbo-fast-auto.txt",
    },
    "Hinglish 02 Large Turbo Beam5 Best5": {
        "reference": "transcripts/hinglish-test-02-16k.txt",
        "hypothesis": "hypotheses/hinglish-02-large-turbo-beam5-bestof5.txt",
    },
        "Hinglish 04 Large Turbo Fast": {
        "reference": "transcripts/hinglish-test-04-16k.txt",
        "hypothesis": "hypotheses/hinglish-04-large-turbo-fast.txt",
    },

    "Hinglish 04 Large Turbo Beam5 Bestof5": {
        "reference": "transcripts/hinglish-test-04-16k.txt",
        "hypothesis": "hypotheses/hinglish-04-large-turbo-beam5-bestof5.txt",
    },
}


# ==================================================
# 4. TEXT NORMALIZATION
# ==================================================

def normalize(text, hinglish=False):
    """
    Normalize Unicode, case, punctuation and whitespace.

    Preserve Devanagari combining marks.
    Apply manually reviewed Hinglish mappings when requested.
    """

    # Normalize Unicode representation.
    text = unicodedata.normalize("NFC", text)

    # Convert to lowercase.
    text = text.lower()

    # Preserve:
    # L = Letters
    # M = Combining marks (matras)
    # N = Numbers
    # Whitespace
    cleaned = []

    for char in text:
        category = unicodedata.category(char)

        if (
            category.startswith("L")
            or category.startswith("M")
            or category.startswith("N")
            or char.isspace()
        ):
            cleaned.append(char)
        else:
            cleaned.append(" ")

    text = "".join(cleaned)

    # Split into words.
    words = text.split()

    # Apply Hinglish transliteration mappings.
    if hinglish:
        words = [
            HINGLISH_MAP.get(word, word)
            for word in words
        ]

    return " ".join(words)


# ==================================================
# 5. EDIT DISTANCE
# ==================================================

def edit_distance(reference, hypothesis):
    """
    Calculate Levenshtein edit distance.

    Returns:
        substitutions, deletions, insertions
    """

    rows = len(reference) + 1
    cols = len(hypothesis) + 1

    dp = [[0] * cols for _ in range(rows)]

    # Initialize first column.
    for i in range(rows):
        dp[i][0] = i

    # Initialize first row.
    for j in range(cols):
        dp[0][j] = j

    # Calculate edit distance.
    for i in range(1, rows):
        for j in range(1, cols):

            cost = (
                0
                if reference[i - 1] == hypothesis[j - 1]
                else 1
            )

            dp[i][j] = min(
                dp[i - 1][j] + 1,          # Deletion
                dp[i][j - 1] + 1,          # Insertion
                dp[i - 1][j - 1] + cost    # Substitution
            )

    # Backtracking.
    i = len(reference)
    j = len(hypothesis)

    substitutions = 0
    deletions = 0
    insertions = 0

    while i > 0 or j > 0:

        # Correct match.
        if (
            i > 0
            and j > 0
            and reference[i - 1] == hypothesis[j - 1]
            and dp[i][j] == dp[i - 1][j - 1]
        ):
            i -= 1
            j -= 1

        # Substitution.
        elif (
            i > 0
            and j > 0
            and dp[i][j] == dp[i - 1][j - 1] + 1
        ):
            substitutions += 1
            i -= 1
            j -= 1

        # Deletion.
        elif (
            i > 0
            and dp[i][j] == dp[i - 1][j] + 1
        ):
            deletions += 1
            i -= 1

        # Insertion.
        else:
            insertions += 1
            j -= 1

    return substitutions, deletions, insertions


# ==================================================
# 6. WER AND CER CALCULATION
# ==================================================

def calculate_metrics(reference, hypothesis, hinglish=False):

    normalized_reference = normalize(
        reference,
        hinglish=hinglish
    )

    normalized_hypothesis = normalize(
        hypothesis,
        hinglish=hinglish
    )

    # Word-level comparison.
    reference_words = normalized_reference.split()
    hypothesis_words = normalized_hypothesis.split()

    word_errors = edit_distance(
        reference_words,
        hypothesis_words
    )

    # Character-level comparison.
    reference_chars = list(
        normalized_reference.replace(" ", "")
    )

    hypothesis_chars = list(
        normalized_hypothesis.replace(" ", "")
    )

    char_errors = edit_distance(
        reference_chars,
        hypothesis_chars
    )

    # Word Error Rate.
    wer = (
        sum(word_errors) / len(reference_words)
        if reference_words else 0
    )

    # Character Error Rate.
    cer = (
        sum(char_errors) / len(reference_chars)
        if reference_chars else 0
    )

    return {
        "reference_words": len(reference_words),
        "hypothesis_words": len(hypothesis_words),
        "WER": wer,
        "CER": cer,
        "word_errors": word_errors,
        "char_errors": char_errors,
        "normalized_reference": normalized_reference,
        "normalized_hypothesis": normalized_hypothesis,
    }


# ==================================================
# 7. EVALUATE ONE TRANSCRIPT
# ==================================================

def evaluate(reference, hypothesis, is_hinglish=False):

    # Baseline metrics without transliteration mapping.
    baseline = calculate_metrics(
        reference,
        hypothesis,
        hinglish=False
    )

    # Canonicalized metrics with Hinglish mapping.
    canonicalized = calculate_metrics(
        reference,
        hypothesis,
        hinglish=is_hinglish
    )

    return {
        "baseline": baseline,
        "canonicalized": canonicalized,
    }


# ==================================================
# 8. PRINT METRICS
# ==================================================

def print_metrics(title, result):

    print(f"\n--- {title} ---")

    print(
        f"Reference words : "
        f"{result['reference_words']}"
    )

    print(
        f"Hypothesis words: "
        f"{result['hypothesis_words']}"
    )

    print(f"WER             : {result['WER']:.2%}")
    print(f"CER             : {result['CER']:.2%}")

    print(
        f"Word S/D/I      : "
        f"{result['word_errors']}"
    )

    print(
        f"Character S/D/I : "
        f"{result['char_errors']}"
    )


# ==================================================
# 9. NORMALIZATION DEBUG
# ==================================================

def print_normalization_debug(reference, hypothesis):

    print("\n--- NORMALIZATION DEBUG ---")

    print("\nReference (canonicalized):")
    print(normalize(reference, hinglish=True))

    print("\nHypothesis (unmapped):")
    print(normalize(hypothesis, hinglish=False))

    print("\nHypothesis (canonicalized):")
    print(normalize(hypothesis, hinglish=True))


# ==================================================
# 10. MAIN EVALUATION
# ==================================================

def main():

    for language, files in TESTS.items():

        reference_path = BASE_DIR / files["reference"]
        hypothesis_path = BASE_DIR / files["hypothesis"]

        # Verify files exist.
        if not reference_path.exists():
            print(f"\n{language}: Reference file missing!")
            continue

        if not hypothesis_path.exists():
            print(f"\n{language}: Hypothesis file missing!")
            continue

        # Read transcripts.
        reference = reference_path.read_text(
            encoding="utf-8"
        )

        hypothesis = hypothesis_path.read_text(
            encoding="utf-8"
        )

        is_hinglish = language.startswith("Hinglish")

        # Evaluate.
        result = evaluate(
            reference,
            hypothesis,
            is_hinglish=is_hinglish
        )

        print("\n" + "=" * 55)
        print(f"{language} Evaluation")
        print("=" * 55)

        print_metrics(
            "Baseline Metrics",
            result["baseline"]
        )

        if is_hinglish:
            print_metrics(
                "Hinglish Canonicalized Metrics",
                result["canonicalized"]
            )

        # Debug the second Large Turbo recording.
        if language == "Hinglish 02 Large Turbo":

            print_normalization_debug(
                reference,
                hypothesis
            )

    print("\n" + "=" * 55)
    print("Evaluation completed.")
    print("=" * 55)


# ==================================================
# 11. EXECUTION ENTRY POINT
# ==================================================

if __name__ == "__main__":
    main()
