import re

_TRAILING_SPACES = re.compile(r"[ \t]+$", re.MULTILINE)
_MULTI_BLANK_LINES = re.compile(r"\n[ \t]*\n(?:[ \t]*\n)+")


def clean_page_text(text: str) -> str:
    """Clean page text without removing numbers, dates, or currency signs."""
    if not text:
        return ""

    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # The pipeline uses form feed between pages, so remove it from page text.
    text = text.replace("\f", "\n")
    text = _TRAILING_SPACES.sub("", text)
    text = _MULTI_BLANK_LINES.sub("\n\n", text)
    return text.strip()
