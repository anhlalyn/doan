import re


PLATE_INPUT_PATTERN = re.compile(r"[^A-Z0-9]")
PLATE_PATTERN = re.compile(r"^\d{2}[A-Z]{1,2}\d{4,6}$")
PLATE_MIN_LENGTH = 7
PLATE_MAX_LENGTH = 10

DIGIT_TRANSLATION = str.maketrans({
    "O": "0",
    "Q": "0",
    "D": "0",
    "I": "1",
    "L": "1",
    "T": "1",
    "Z": "2",
    "A": "4",
    "S": "5",
    "G": "6",
    "B": "8",
})

LETTER_TRANSLATION = str.maketrans({
    "0": "O",
    "1": "I",
    "2": "Z",
    "4": "A",
    "5": "S",
    "6": "G",
    "8": "B",
})


def sanitize_plate_text(plate_number):
    raw_plate = (plate_number or "").strip().upper()
    return PLATE_INPUT_PATTERN.sub("", raw_plate)


def correct_plate_ocr(plate_number):
    compact = sanitize_plate_text(plate_number)
    if PLATE_PATTERN.match(compact):
        return compact

    candidates = []
    for letter_count in (1, 2):
        if len(compact) < 2 + letter_count + 4:
            continue
        if len(compact) > 2 + letter_count + 6:
            continue

        province = compact[:2].translate(DIGIT_TRANSLATION)
        series = compact[2:2 + letter_count].translate(LETTER_TRANSLATION)
        serial = compact[2 + letter_count:].translate(DIGIT_TRANSLATION)
        candidate = f"{province}{series}{serial}"
        if PLATE_PATTERN.match(candidate):
            candidates.append(candidate)

    return candidates[0] if candidates else compact


def normalize_plate(plate_number):
    return correct_plate_ocr(plate_number)


def is_valid_plate(plate_number):
    plate = normalize_plate(plate_number)
    return bool(PLATE_PATTERN.match(plate))


def build_plate_candidates(text):
    compact = sanitize_plate_text(text)
    candidates = []

    for start in range(len(compact)):
        max_end = min(len(compact), start + PLATE_MAX_LENGTH)
        for end in range(start + PLATE_MIN_LENGTH, max_end + 1):
            candidate = correct_plate_ocr(compact[start:end])
            if PLATE_PATTERN.match(candidate) and candidate not in candidates:
                candidates.append(candidate)

    whole = correct_plate_ocr(compact)
    if PLATE_PATTERN.match(whole) and whole not in candidates:
        candidates.insert(0, whole)

    candidates.sort(key=lambda item: (len(item), item), reverse=True)
    return candidates
