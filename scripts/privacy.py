"""Conservative log minimization. Always review privately before sharing."""
import re
import unicodedata

SECRET = re.compile(
    r"(?i)(?:^|[._ -])(?:e?mail|phone|mobile|address|ssn|password|passwd|passphrase|"
    r"authorization|auth|secret|set.cookie|cookie|(?:access|refresh|id|session)?[._ -]?token|"
    r"session(?:[._ -]?id)?|(?:api|private|secret|access)[._ -]?key|card(?:[._ -]?number)?|cvv|dob|full[._ -]?name)$"
)
RULES = [
    (r"(?is)-----BEGIN [^-]*PRIVATE KEY-----.*?-----END [^-]*PRIVATE KEY-----", "[PRIVATE KEY]"),
    (r"(?im)\b(?:set-cookie|cookie|authorization|proxy-authorization)\s*[:=]\s*[^\r\n]+", "[HEADER]"),
    (r'(?i)\b(?:pass(?:word|wd)|api[_.-]?key|(?:session|access|refresh|id)?[_.-]?token|secret|session(?:[_.-]?id)?)["\x27]?\s*[:=]\s*[^&\s,;]+', "[SECRET]"),
    (r"(?i)\bbearer\s+[^\s,;]+", "[BEARER]"),
    (r"(?i)\b(?:gh[pousr]_|github_pat_|sk-)[\w-]{8,}", "[TOKEN]"),
    (r"\beyJ[\w-]+\.[\w-]+\.[\w-]+\b", "[JWT]"),
    (r"(?i)\b(https?://)[^/@\s]+@", r"\1[USER]@"),
    (r"(?i)(https?://[^\s?#]+)[?#][^\s]+", r"\1[QUERY]"),
    (r"[\w.+%-]{1,256}@[\w.-]{1,255}\.[\w-]+", "[EMAIL]"),
    (r"\b\d{3}-\d{2}-\d{4}\b", "[SSN]"),
    (r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)", "[CARD]"),
    (r"(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]?\d{3}[ .-]?\d{4}(?!\d)", "[PHONE]"),
    (r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "[IP]"),
]


def sensitive_key(key):
    # Split camelCase and initialisms before normalizing punctuation.
    key = unicodedata.normalize("NFKC", key)
    words = re.sub(r"([A-Z])([A-Z][a-z])", r"\1 \2", key)
    words = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", words)
    words = re.sub(r"[^a-zA-Z0-9]+", " ", words).strip()
    return bool(SECRET.search(words) or SECRET.search(key))


def redact(value):
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            safe = redact(key)
            if safe in out:
                raise ValueError("colliding keys after redaction")
            out[safe] = "[REDACTED]" if sensitive_key(key) else redact(item)
        return out
    if isinstance(value, list):
        return [redact(item) for item in value]
    if type(value) in (int, float) and 10**12 <= abs(value) < 10**19:
        return "[CARD]"
    if isinstance(value, str):
        for pattern, repl in RULES:
            value = re.sub(pattern, repl, value)
    return value
