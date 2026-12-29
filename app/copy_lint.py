import re

_SUPERLATIVE = re.compile(
    r"(?<!\w)(best|ultimate|insane|cheapest|unbeatable|guaranteed)(?!\w)",
    re.IGNORECASE,
)
_COMPARISON = re.compile(r"(?<!\w)(twice|half|double)(?!\w)", re.IGNORECASE)
_FREE = re.compile(r"(?<![\w-])free(?![\w-])", re.IGNORECASE)
_CTA_DELIVERY = re.compile(
    r"(?<!\w)(dms?|direct messages?|link in bio|sent (?:to|straight)|we'?ll send)(?!\w)",
    re.IGNORECASE,
)

_TEXT_RULES = [
    ("superlative", _SUPERLATIVE),
    ("comparison", _COMPARISON),
    ("free_claim", _FREE),
]
_LINT_FIELDS = ("hooks", "caption", "cta")


def lint_copy(fields: dict) -> list[dict[str, str]]:
    flags: list[dict[str, str]] = []
    for field in _LINT_FIELDS:
        value = fields.get(field, "")
        texts = value if isinstance(value, list) else [value]
        for text in texts:
            if not isinstance(text, str):
                continue
            for reason, pattern in _TEXT_RULES:
                for m in pattern.finditer(text):
                    flags.append({"field": field, "phrase": m.group(0), "reason": reason})
            if field == "cta":
                for m in _CTA_DELIVERY.finditer(text):
                    flags.append({"field": field, "phrase": m.group(0), "reason": "cta_delivery"})
    return flags