"""Pure text-parsing helpers (no hardware imports, easy to test)."""
import re

_NAME = r"(?P<name>.+?)"

SEND_PATTERNS = [
    re.compile(rf"^(?:send|text|whatsapp)\s+(?:a\s+)?(?:whatsapp\s+)?message\s+to\s+{_NAME}\s+(?:saying|that says|that|says)\s+(?P<msg>.+)$"),
    re.compile(rf"^(?:message|text|whatsapp)\s+{_NAME}\s+(?:saying|that says|that)\s+(?P<msg>.+)$"),
    re.compile(r"^send\s+this\s+to\s+(?P<name>[^:]+?)\s*:\s*(?P<msg>.+)$"),
]

DRAFT_PATTERNS = [
    re.compile(rf"^(?:send|text|whatsapp)\s+(?:a\s+)?message\s+to\s+{_NAME}\s+about\s+(?P<topic>.+)$"),
    re.compile(rf"^(?:message|text|whatsapp)\s+{_NAME}\s+about\s+(?P<topic>.+)$"),
]

REPLY_RE = re.compile(
    r"^(?:reply|respond)(?:\s+to\s+(?:him|her|them|it|that|this|the message))?"
    r"(?:\s+(?:with|saying|that))?(?:\s+(?P<msg>.+))?$"
)
IGNORE_RE = re.compile(r"^(?:ignore|skip|dismiss)(?:\s+(?:it|that|the message))?$")
READ_RE = re.compile(r"^(?:read|repeat)\s+(?:the\s+|my\s+)?(?:last\s+)?messages?$|^what did (?:he|she|they) say$")

NEGATIVE = {"no", "nope", "cancel", "don't", "dont", "stop", "never", "negative", "not"}
POSITIVE = {"yes", "yeah", "yep", "yup", "send", "okay", "ok", "sure", "confirm", "proceed", "go"}


def strip_wake_word(text, wake_words=("jarvis", "friday")):
    words = "|".join(sorted(wake_words, key=len, reverse=True))
    text = re.sub(rf"^(?:hey\s+|ok\s+|okay\s+)?(?:{words})[,\s]*", "", text.strip()).strip()
    return re.sub(rf"^(?:{words})[,\s]*", "", text).strip()


def contains_wake_word(text, wake_words=("jarvis", "friday")):
    return re.search(rf"\b(?:{'|'.join(wake_words)})\b", text) is not None


def parse_whatsapp_command(text):
    """Return ('send', name, message) | ('draft', name, topic) | ('reply', msg|None)
    | ('ignore',) | ('read',) | None."""
    text = text.lower().strip()

    for pattern in SEND_PATTERNS:
        m = pattern.match(text)
        if m:
            return ("send", m.group("name").strip(), m.group("msg").strip())

    for pattern in DRAFT_PATTERNS:
        m = pattern.match(text)
        if m:
            return ("draft", m.group("name").strip(), m.group("topic").strip())

    if IGNORE_RE.match(text):
        return ("ignore",)
    if READ_RE.match(text):
        return ("read",)

    m = REPLY_RE.match(text)
    if m:
        msg = (m.group("msg") or "").strip() or None
        return ("reply", msg)

    return None


def parse_approval(text):
    """True = yes, False = no, None = unclear. 'No' always wins."""
    text = text.lower().strip()
    if "do not" in text:
        return False
    words = set(re.findall(r"[a-z']+", text))
    if words & NEGATIVE:
        return False
    if words & POSITIVE:
        return True
    return None
