from decimal import Decimal, InvalidOperation
import re

_UNIT_ALIASES = {
    "watt": "w",
    "watts": "w",
    "megapixel": "mp",
    "megapixels": "mp",
    "inches": "inch",
}

_NUMBER_WORDS = {
    "hundred": "100",
    "thousand": "1000",
    "million": "1000000",
    "billion": "1000000000",
    "lakh": "100000",
    "crore": "10000000",
}

_TOKEN_PATTERN = re.compile(
    r"(?<!\w)(\d+(?:,\d{3})*(?:\.\d+)?)"
    r"(?:\s*(%|mah|mp|megapixels?|watts?|w|hz|gb|tb|inches|inch|in|mm|fps)(?![a-z])"
    r"|([a-z]+)(?![a-z]))?",
    re.IGNORECASE,
)

_WORD_NUM_PATTERN = re.compile(
    r"\b(?:hundred|thousand|million|billion|lakh|crore)\b",
    re.IGNORECASE,
)


def _norm_num(raw: str) -> str:
    cleaned = raw.replace(",", "")
    try:
        return format(Decimal(cleaned).normalize(), "f")
    except InvalidOperation:
        return cleaned


def _norm_unit(spaced_unit: str, glued_suffix: str) -> str:
    raw = (spaced_unit or glued_suffix or "").lower().strip()
    return _UNIT_ALIASES.get(raw, raw)


def extract_fact_tokens(texts: list[str]) -> set[str]:
    tokens: set[str] = set()
    for text in texts:
        for num, spaced_unit, glued_suffix in _TOKEN_PATTERN.findall(text):
            n = _norm_num(num)
            u = _norm_unit(spaced_unit, glued_suffix)
            tokens.add(f"{n}:{u}" if u else n)
        for word in _WORD_NUM_PATTERN.findall(text):
            tokens.add(f"word:{_NUMBER_WORDS[word.lower()]}")
    return tokens


def check_grounded_numbers(
    verified_facts: list[str],
    generated_texts: list[str],
) -> tuple[bool, list[str]]:
    allowed = extract_fact_tokens(verified_facts)
    used = extract_fact_tokens(generated_texts)
    missing = sorted(token for token in used if token not in allowed)
    return (len(missing) == 0, missing)
