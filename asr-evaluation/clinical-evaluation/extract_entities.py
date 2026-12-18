
import json
import re
import unicodedata
from pathlib import Path


# ==================================================
# 1. FILE PATHS
# ==================================================

BASE_DIR = Path(__file__).resolve().parent.parent

TRANSCRIPT_FILE = (
    BASE_DIR / "hypotheses" / "hinglish-04-large-turbo-fast.txt"
)

REFERENCE_FILE = (
    Path(__file__).resolve().parent
    / "references"
    / "test-04-reference.json"
)

OUTPUT_DIR = Path(__file__).resolve().parent / "reports"


# ==================================================
# 2. HINDI NUMBER MAPPING
# ==================================================

HINDI_NUMBERS = {
    "एक": 1,
    "दो": 2,
    "तीन": 3,
    "चार": 4,
    "पांच": 5,
    "पाँच": 5,
    "छह": 6,
    "सात": 7,
    "आठ": 8,
    "नौ": 9,
    "दस": 10,
}


# ==================================================
# 3. FILE LOADING
# ==================================================

def load_transcript():
    if not TRANSCRIPT_FILE.exists():
        raise FileNotFoundError(
            f"Transcript not found: {TRANSCRIPT_FILE}"
        )

    return TRANSCRIPT_FILE.read_text(
        encoding="utf-8"
    ).strip()


def load_reference():
    if not REFERENCE_FILE.exists():
        raise FileNotFoundError(
            f"Reference JSON not found: {REFERENCE_FILE}"
        )

    with open(REFERENCE_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


# ==================================================
# 4. UNICODE-AWARE NORMALIZATION
# ==================================================

def normalize_text(text):
    """
    Preserve Unicode letters, combining marks,
    numbers and whitespace.

    This prevents Devanagari matras from being removed.
    """

    text = unicodedata.normalize("NFC", text.lower())

    text = "".join(
        char
        for char in text
        if unicodedata.category(char)[0] in ("L", "M", "N")
        or char.isspace()
    )

    text = re.sub(r"\s+", " ", text)

    return text.strip()


# ==================================================
# 5. SYMPTOM DURATION EXTRACTION
# ==================================================

def extract_duration(text):
    text = normalize_text(text)

    pattern = (
        r"(एक|दो|तीन|चार|पांच|पाँच|छह|सात|आठ|नौ|दस|\d+)"
        r"\s*दिन(?:ों)?"
    )

    match = re.search(pattern, text)

    if not match:
        return None

    number = match.group(1)

    if number.isdigit():
        return int(number)

    return HINDI_NUMBERS.get(number)


# ==================================================
# 6. PATIENT NAME EXTRACTION
# ==================================================

def extract_patient_name(text):
    text = normalize_text(text)

    pattern = r"मेरा नाम\s+(.+?)\s+(?:है|हैं)"

    match = re.search(pattern, text)

    if not match:
        return None

    return match.group(1).strip()


# ==================================================
# 7. SYMPTOM AND SEVERITY EXTRACTION
# ==================================================

def extract_symptoms(text):
    text = normalize_text(text)

    symptom_patterns = {
        "headache": [
            r"हैड़ेक",
            r"हैडेक",
            r"हेडेक",
            r"headache",
        ],
        "fever": [
            r"फीवर",
            r"बुखार",
            r"fever",
        ],
    }

    severity_patterns = {
        "severe": [
            r"सीवियर",
            r"severe",
            r"गंभीर",
        ],
        "mild": [
            r"हलका",
            r"हल्का",
            r"mild",
        ],
    }

    # Find all symptoms and their positions.
    symptom_matches = []

    for symptom_name, patterns in symptom_patterns.items():

        for pattern in patterns:

            for match in re.finditer(pattern, text):

                symptom_matches.append({
                    "name": symptom_name,
                    "start": match.start(),
                    "end": match.end(),
                })

    # Sort symptoms by their position in the transcript.
    symptom_matches.sort(
        key=lambda item: item["start"]
    )

    extracted = []

    for index, symptom in enumerate(symptom_matches):

        # Include text after the previous symptom
        # and up to the end of the current symptom.
        context_start = (
            symptom_matches[index - 1]["end"]
            if index > 0
            else 0
        )

        context_end = symptom["end"]

        context = text[context_start:context_end]

        severity = None

        for severity_name, patterns in severity_patterns.items():

            if any(
                re.search(pattern, context)
                for pattern in patterns
            ):
                severity = severity_name
                break

        extracted.append({
            "name": symptom["name"],
            "severity": severity,
        })

    return extracted


# ==================================================
# 8. TEMPERATURE EXTRACTION
# ==================================================

def extract_temperature(text):
    text = normalize_text(text)

    pattern = r"(\d{2,3})\s*(?:डिगरी|डिग्री|degree)?"

    match = re.search(pattern, text)

    if not match:
        return {
            "value": None,
            "unit": None,
        }

    value = int(match.group(1))

    # Do not infer Fahrenheit from an uncertain
    # phonetic transcription such as "फॉरेन हाइट".

    return {
        "value": value,
        "unit": None,
    }


# ==================================================
# 9. APPOINTMENT EXTRACTION
# ==================================================

def extract_appointment(text):
    text = normalize_text(text)

    date_expression = None
    time = None
    provider_type = None

    # Date
    if re.search(r"कल", text):
        date_expression = "tomorrow"

    # Time
    if re.search(r"दो\s*बजे", text):

        if re.search(r"दोपहर", text):
            time = "14:00"

        elif re.search(r"सुबह", text):
            time = "02:00"

    # Provider
    if re.search(
        r"फिजीशन|फिजिशियन|physician",
        text
    ):
        provider_type = "physician"

    return {
        "date_expression": date_expression,
        "time": time,
        "provider_type": provider_type,
    }


# ==================================================
# 10. REQUESTED ACTION EXTRACTION
# ==================================================

def extract_requested_actions(text):
    text = normalize_text(text)

    actions = []

    appointment_patterns = [
        r"अपॉइमेंट",
        r"अपोइमेंट",
        r"अप्वाइमेंट",
        r"अपॉईमेंट",
        r"appointment",
    ]

    if any(
        re.search(pattern, text)
        for pattern in appointment_patterns
    ):
        actions.append("book_appointment")

    medical_history_patterns = [
        r"मेडिकल हिस्ट्री",
        r"medical history",
    ]

    if any(
        re.search(pattern, text)
        for pattern in medical_history_patterns
    ):
        actions.append("check_medical_history")

    return actions


# ==================================================
# 11. COMPLETE ENTITY EXTRACTION
# ==================================================

def extract_entities(text):
    return {
        "patient_name": extract_patient_name(text),

        "symptom_duration_days": extract_duration(text),

        "symptoms": extract_symptoms(text),

        "temperature": extract_temperature(text),

        "appointment": extract_appointment(text),

        "requested_actions": extract_requested_actions(text),
    }


# ==================================================
# 12. BASIC COMPARISON
# ==================================================

def compare_value(actual, expected):

    if actual is None:
        return "MISSING"

    if actual == expected:
        return "CORRECT"

    return "INCORRECT"


# ==================================================
# 13. PATIENT NAME COMPARISON
# ==================================================

def compare_patient_name(actual, expected):

    if actual is None:
        return "MISSING"

    # A Devanagari transcription cannot be directly
    # compared with a Latin-script reference name.
    # We need a verified transliteration mapping.

    has_devanagari = any(
        "DEVANAGARI" in unicodedata.name(char, "")
        for char in actual
    )

    if has_devanagari:
        return "UNCERTAIN"

    return compare_value(
        normalize_text(actual),
        normalize_text(expected),
    )


# ==================================================
# 14. SYMPTOM COMPARISON
# ==================================================

def compare_symptoms(actual, expected):

    results = {}

    actual_by_name = {
        item["name"]: item
        for item in actual
    }

    for expected_item in expected:

        name = expected_item["name"]

        actual_item = actual_by_name.get(name)

        if actual_item is None:

            results[name] = {
                "name": "MISSING",
                "severity": "MISSING",
            }

            continue

        results[name] = {
            "name": "CORRECT",

            "severity": compare_value(
                actual_item.get("severity"),
                expected_item.get("severity"),
            ),
        }

    return results


# ==================================================
# 15. TEMPERATURE COMPARISON
# ==================================================

def compare_temperature(actual, expected):

    unit_result = (
        "UNCERTAIN"
        if actual.get("unit") is None
        else compare_value(
            actual.get("unit"),
            expected.get("unit"),
        )
    )

    return {
        "value": compare_value(
            actual.get("value"),
            expected.get("value"),
        ),

        "unit": unit_result,
    }


# ==================================================
# 16. APPOINTMENT COMPARISON
# ==================================================

def compare_appointment(actual, expected):

    return {
        "date_expression": compare_value(
            actual.get("date_expression"),
            expected.get("date_expression"),
        ),

        "time": compare_value(
            actual.get("time"),
            expected.get("time"),
        ),

        "provider_type": compare_value(
            actual.get("provider_type"),
            expected.get("provider_type"),
        ),
    }


# ==================================================
# 17. REQUESTED ACTION COMPARISON
# ==================================================

def compare_actions(actual, expected):

    results = {}

    for action in expected:

        results[action] = (
            "CORRECT"
            if action in actual
            else "MISSING"
        )

    return results


# ==================================================
# 18. COMPLETE EVALUATION
# ==================================================

def evaluate_entities(extracted, reference):

    expected = reference["reference_entities"]

    return {
        "patient_name": compare_patient_name(
            extracted["patient_name"],
            expected["patient_name"],
        ),

        "symptom_duration_days": compare_value(
            extracted["symptom_duration_days"],
            expected["symptom_duration_days"],
        ),

        "symptoms": compare_symptoms(
            extracted["symptoms"],
            expected["symptoms"],
        ),

        "temperature": compare_temperature(
            extracted["temperature"],
            expected["temperature"],
        ),

        "appointment": compare_appointment(
            extracted["appointment"],
            expected["appointment"],
        ),

        "requested_actions": compare_actions(
            extracted["requested_actions"],
            expected["requested_actions"],
        ),
    }


# ==================================================
# 19. MAIN EXECUTION
# ==================================================

def main():

    print("\nStarting Clinical Entity Evaluation...\n")

    transcript = load_transcript()

    reference = load_reference()

    extracted = extract_entities(transcript)

    evaluation = evaluate_entities(
        extracted,
        reference,
    )

    report = {
        "test_id": reference["test_id"],

        "transcript_file": str(TRANSCRIPT_FILE),

        "reference_file": str(REFERENCE_FILE),

        "extracted_entities": extracted,

        "evaluation": evaluation,
    }

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_file = OUTPUT_DIR / "test-04-report.json"

    with open(
        output_file,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            ensure_ascii=False,
            indent=4,
        )

    print("EXTRACTED ENTITIES")

    print(
        json.dumps(
            extracted,
            ensure_ascii=False,
            indent=4,
        )
    )

    print("\nEVALUATION RESULTS")

    print(
        json.dumps(
            evaluation,
            ensure_ascii=False,
            indent=4,
        )
    )

    print(f"\nReport saved at: {output_file}")


if __name__ == "__main__":
    main()
