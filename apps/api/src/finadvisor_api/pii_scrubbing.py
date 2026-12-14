import re

_EMAIL_PATTERN = re.compile(
    r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b"
)
_PHONE_PATTERN = re.compile(r"(?<!\w)\+?(?:\d[\s().-]?){8,14}\d(?!\w)")
_HANDLE_PATTERN = re.compile(r"(?<!\w)@[A-Za-z0-9_.-]{2,64}\b")
_NAME_WORD = r"[A-ZА-ЯЁЎҚҒҲ][a-zа-яёўқғҳ]+(?:['’][a-zа-яёўқғҳ]+)?"
_PROPER_NAME_PATTERN = re.compile(
    rf"(?<![\w@])(?:{_NAME_WORD}\s+){{1,2}}{_NAME_WORD}(?!\w)"
)
_LABELED_NAME_PATTERN = re.compile(
    r"(?i:\b(?:reviewer|author|customer|name|by|from|review|от|автор|клиент|"
    r"имя|ism|muallif|mijoz)\s*[:=-]?\s*)"
    r"([A-ZА-ЯЁЎҚҒҲ][\w'’-]{1,40})"
)
_LEADING_NAME_PATTERN = re.compile(
    r"(?m)^\s*([A-ZА-ЯЁЎҚҒҲ][a-zа-яёўқғҳ'’-]{1,40})"
    r"(?=\s*(?:[,;:—-]|\s+(?i:says|said|wrote|ordered|left|commented|posted|"
    r"reviewed|loved|liked|люблю|заказал|сказал|оставил|написал|yozdi|dedi|"
    r"qoldirdi)\b))"
)
_CONTEXT_NAME_PATTERN = re.compile(
    r"(?i:\b(?:to|from|with|by|met|contacted|от|к|с|у|bilan|uchun)\s+)"
    r"([A-ZА-ЯЁЎҚҒҲ][a-zа-яёўқғҳ'’-]{1,40})"
)

PII_COLUMN_TYPES: dict[str, str] = {
    "name": "name",
    "full name": "name",
    "author": "name",
    "reviewer": "name",
    "customer name": "name",
    "email": "email",
    "e-mail": "email",
    "phone": "phone",
    "phone number": "phone",
    "mobile": "phone",
    "handle": "handle",
    "username": "handle",
    "user name": "handle",
    "social handle": "handle",
}


def scrub_pii_value(value: object, field_name: str | None = None) -> object:
    if isinstance(value, dict):
        return {
            key: scrub_pii_value(item, str(key))
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [scrub_pii_value(item, field_name) for item in value]
    if not isinstance(value, str):
        return value

    pii_kind = PII_COLUMN_TYPES.get((field_name or "").strip().casefold())
    if pii_kind is not None:
        return scrub_pii_text(value, [(value, pii_kind)])[0]
    if re.fullmatch(r"\s*[+-]?\d+(?:[.,]\d+)*\s*", value):
        return value
    return scrub_pii_text(value)[0]


def scrub_pii_text(
    text: str,
    known_pii: list[tuple[str, str]] | None = None,
) -> tuple[str, list[str]]:
    redacted: set[str] = set()
    sanitized = text

    def replace(pattern: re.Pattern[str], kind: str) -> None:
        nonlocal sanitized
        sanitized, count = pattern.subn(f"[REDACTED_{kind.upper()}]", sanitized)
        if count:
            redacted.add(kind)

    for value, kind in known_pii or []:
        normalized = value.strip()
        if normalized:
            replace(
                re.compile(
                    rf"(?<!\w){re.escape(normalized)}(?!\w)",
                    re.IGNORECASE,
                ),
                kind,
            )

    replace(_EMAIL_PATTERN, "email")
    replace(_PHONE_PATTERN, "phone")
    replace(_HANDLE_PATTERN, "handle")
    replace(_PROPER_NAME_PATTERN, "name")
    replace(_LABELED_NAME_PATTERN, "name")
    replace(_LEADING_NAME_PATTERN, "name")
    replace(_CONTEXT_NAME_PATTERN, "name")
    return sanitized, sorted(redacted)
