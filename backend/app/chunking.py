import re


def split(text: str, max_chars: int = 700) -> list[str]:
    """Groups whole paragraphs, and keeps the current heading with each group.

    Without its heading, a passage such as "It takes 5 days" does not say what "it" is.
    """
    chunks: list[str] = []
    heading = ""
    current: list[str] = []

    def close() -> None:
        if current:
            body = "\n\n".join(current)
            chunks.append(f"{heading}\n{body}" if heading else body)
            current.clear()

    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        block = block.strip()
        if match := re.match(r"#{1,6}\s+(.+)", block):
            close()
            heading = match.group(1).strip()
            block = block[match.end() :].strip()
        for part in _cut(block, max_chars):
            if current and sum(map(len, current)) + len(part) > max_chars:
                close()
            current.append(part)
    close()
    return chunks


def _cut(block: str, limit: int) -> list[str]:
    """Splits an oversized paragraph at sentence ends, or by length as a last resort."""
    parts: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+", block):
        while len(sentence) > limit:
            parts.append(sentence[:limit])
            sentence = sentence[limit:]
        if parts and len(parts[-1]) + len(sentence) < limit:
            parts[-1] += " " + sentence
        elif sentence:
            parts.append(sentence)
    return parts
