import re
from decimal import Decimal, InvalidOperation

_TOKEN_PATTERN = re.compile(
    r"(?<!\w)(\d+(?:,\d{3})*(?:\.\d+)?)\s*(%|mp|mah|w|hz|gb|tb|inch|in|mm|fps)?(?!\w)",
    re.IGNORECASE,
)


def _norm_num(raw: str) -> str:
    cleaned = raw.replace(",", "")
    try:
        val = Decimal(cleaned).normalize()
        return format(val, "f")
    except InvalidOperation:
        return cleaned


def extract_fact_tokens(texts: list[str]) -> set[str]:
    tokens: set[str] = set()
    for text in texts:
        for num, unit in _TOKEN_PATTERN.findall(text):
            n = _norm_num(num)
            u = unit.lower().strip() if unit else ""
            tokens.add(f"{n}:{u}" if u else n)
    return tokens


def check_grounded_numbers(
    verified_facts: list[str],
    generated_texts: list[str],
) -> tuple[bool, list[str]]:
    allowed = extract_fact_tokens(verified_facts)
    used = extract_fact_tokens(generated_texts)
    missing = sorted(token for token in used if token not in allowed)
    return (len(missing) == 0, missing)