import re
from dataclasses import dataclass
from pathlib import Path
import srt


@dataclass
class ScriptLine:
    index: int
    scene: str
    character: str
    text: str


@dataclass
class SubLine:
    index: int
    start_sec: float
    end_sec: float
    text: str


def clean_text(text: str) -> str:
    """Strip HTML tags, speaker brackets, and extra whitespace."""
    text = re.sub(r"<[^>]+>", "", text)           # <i>italics</i>
    text = re.sub(r"\[[^\]]+\]", "", text)        # [music playing]
    text = re.sub(r"\([^)]+\)", "", text)         # (beat), (whispering)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def parse_srt(path: str | Path, max_gap_sec: float = 1.5) -> list[SubLine]:
    """Parse an .srt file and merge split sentences into single utterances."""
    raw = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    subs = list(srt.parse(raw))

    merged: list[SubLine] = []
    for sub in subs:
        text = clean_text(sub.content)
        if not text:
            continue

        start = sub.start.total_seconds()
        end = sub.end.total_seconds()

        if (
            merged
            and (start - merged[-1].end_sec) <= max_gap_sec
            and not merged[-1].text.endswith((".", "?", "!", '"'))
        ):
            merged[-1].end_sec = end
            merged[-1].text = f"{merged[-1].text} {text}"
        else:
            merged.append(SubLine(len(merged), start, end, text))

    return merged


def parse_screenplay_txt(path: str | Path) -> list[ScriptLine]:
    """
    Lightweight state-machine parser for standard plain-text screenplays.
    Detects INT./EXT. sluglines, ALL-CAPS character cues, and dialogue blocks.
    """
    lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    scene = "OPENING"
    current_char: str | None = None
    buffer: list[str] = []
    results: list[ScriptLine] = []

    slug_re = re.compile(r"^\s*(INT\.|EXT\.|INT\./EXT\.|I/E\.)", re.IGNORECASE)
    char_re = re.compile(r"^\s{10,}([A-Z][A-Z0-9\s\.\-']+?)(?:\s*\(.*\))?\s*$")

    def flush():
        nonlocal buffer, current_char
        if current_char and buffer:
            joined = clean_text(" ".join(buffer))
            if joined:
                results.append(ScriptLine(len(results), scene, current_char, joined))
        buffer = []

    for line in lines:
        stripped = line.strip()

        if not stripped:
            flush()
            current_char = None
            continue

        if slug_re.match(line):
            flush()
            current_char = None
            scene = stripped
            continue

        char_match = char_re.match(line)
        if char_match and len(char_match.group(1)) <= 35:
            flush()
            current_char = char_match.group(1).strip()
            continue

        if current_char:
            # Skip standalone parenthetical lines like "(whispering)"
            if stripped.startswith("(") and stripped.endswith(")"):
                continue
            buffer.append(stripped)

    flush()
    return results