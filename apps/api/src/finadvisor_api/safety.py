import re

_GUARANTEE_PATTERN = re.compile(
    r"\b(?:guarantee(?:d|s|ing)?|promise(?:d|s|ing)?|certainly|definitely|"
    r"surefire|shall|will\s+(?:increase|grow|succeed|deliver|ensure|guarantee))\b|"
    r"гарантир\w*|обеспечит|обязательно|точно|kafolat\w*|albatta|shubhasiz|aniq oshir",
    re.IGNORECASE,
)


def contains_guarantee_language(value: object) -> bool:
    if isinstance(value, str):
        return _GUARANTEE_PATTERN.search(value) is not None
    if isinstance(value, dict):
        return any(contains_guarantee_language(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return any(contains_guarantee_language(item) for item in value)
    return False
