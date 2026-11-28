"""Conservative OCR/text cleanup. Avoids rewriting legal wording."""

from __future__ import annotations
import re
import unicodedata


def clean_text(text: str) -> str:
    if not isinstance(text, str):
        raise TypeError("text must be a string")

    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\x00", "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Remove repeated horizontal whitespace, preserving paragraph/page breaks.
    text = re.sub(r"[ \t\f\v]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
