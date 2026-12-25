import re

_NUM_PATTERN = re.compile(r"\b\d+(?:[.,]\d+)?\b")


def extract_numbers(texts: list[str]) -> set[str]:
    found: set[str] = set()
    for text in texts:
        for match in _NUM_PATTERN.findall(text):
            found.add(match.replace(",", ""))
    return found


def check_grounded_numbers(
    verified_facts: list[str],
    generated_texts: list[str],
) -> tuple[bool, list[str]]:
    allowed = extract_numbers(verified_facts)
    used = extract_numbers(generated_texts)
    missing = sorted(token for token in used if token not in allowed)
    return (len(missing) == 0, missing)
