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


def parse_screenplay(path: str) -> list[dict]:
    """Parse an IMSDb screenplay into a list of ScriptLine objects."""
    raw_lines = Path(path).read_text(encoding="utf-8", errors="ignore").splitlines()

    # Collapse double-spaced IMSDb files (where nearly every other line is blank)
    non_empty = [l for l in raw_lines if l.strip()]
    if len(raw_lines) > 100 and len(non_empty) / len(raw_lines) < 0.55:
        lines = []
        i = 0
        while i < len(raw_lines):
            lines.append(raw_lines[i])
            if raw_lines[i].strip() and i + 1 < len(raw_lines) and not raw_lines[i + 1].strip():
                i += 2
            else:
                i += 1
    else:
        lines = raw_lines

    indents = sorted({len(l) - len(l.lstrip(" ")) for l in non_empty})
    action_indent = indents[0] if indents else 0

    scene_re = re.compile(r"^(INT\.|EXT\.|INT/EXT\.|I/E\.|EST\.)")
    page_num_re = re.compile(r"^\d+\.?$")
    char_re = re.compile(r"^[A-Z0-9][A-Z0-9\s\.\-']+(\s*\([^)]+\))?$")
    transition_re = re.compile(r"^(FADE|CUT|DISSOLVE|SMASH|MATCH|TITLE|THE END).*:$")

    utterances: list[ScriptLine] = []
    current_scene = "OPENING"
    current_speaker = None
    buffer = []

    def flush():
        nonlocal current_speaker, buffer
        if current_speaker and buffer:
            text = clean_text(" ".join(buffer))
            if text:
                utterances.append(
                    ScriptLine(
                        index=len(utterances),
                        scene=current_scene,
                        character=current_speaker,
                        text=text,
                    )
                )
        current_speaker = None
        buffer = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            flush()
            continue

        if page_num_re.match(stripped):
            continue

        indent = len(line) - len(line.lstrip(" "))

        if scene_re.match(stripped):
            flush()
            current_scene = stripped
            continue

        if indent <= action_indent + 2 or transition_re.match(stripped):
            flush()
            continue

        if (
            not current_speaker
            and indent >= action_indent + 15
            and not stripped.startswith("(")
            and char_re.match(stripped)
            and len(stripped) <= 40
        ):
            current_speaker = re.sub(r"\s*\([^)]+\)", "", stripped).strip()
            continue

        if current_speaker:
            if stripped.startswith("(") and stripped.endswith(")"):
                continue
            buffer.append(stripped)

    flush()
    return utterances