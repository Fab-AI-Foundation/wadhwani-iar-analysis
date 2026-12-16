"""Word-level normalisation shared by both scorers."""

import re
import unicodedata

_punct = re.compile(
    r"[^\w\s'\u2019\u00C0-\u024F\u0300-\u036F\u1AB0-\u1AFF"
    r"\u1DC0-\u1DFF\u1E00-\u1EFF\u20D0-\u20FF\uFE20-\uFE2F]"
)
_ws = re.compile(r"\s+")


def _keep_mark(match: re.Match[str]) -> str:
    # Preserve combining marks such as vowel signs outside the Latin ranges.
    char = match.group()
    return char if unicodedata.category(char).startswith("M") else " "


def text_normalize(text: str) -> str:
    if not isinstance(text, str):
        return ""
    t = unicodedata.normalize("NFC", text)
    t = t.lower()
    t = _punct.sub(_keep_mark, t)
    t = _ws.sub(" ", t).strip()
    return t
