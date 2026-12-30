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


ABBREV_RE = re.compile(r"\b(Mr|Mrs|Ms|Dr|St|Jr|Sr|Prof|vs|etc)\.$", re.IGNORECASE)


def split_sentences(text: str) -> list[str]:
    """Split text into sentences while preserving abbreviations like 'Mr.' or 'Dr.'."""
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    merged: list[str] = []
    for part in parts:
        part = part.strip()
        if not part or not re.search(r"[A-Za-z0-9]", part):
            continue
        if merged and ABBREV_RE.search(merged[-1]):
            merged[-1] = f"{merged[-1]} {part}"
        else:
            merged.append(part)
    return merged


def parse_srt(path: str | Path, max_gap_sec: float = 1.5) -> list[SubLine]:
    """Parse an .srt file, merge split sentences across cues, and normalize to sentence level."""
    raw = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    subs = list(srt.parse(raw))

    merged: list[SubLine] = []
    for sub in subs:
        text = clean_text(sub.content)
        if not text:
            continue

        start = sub.start.total_seconds()
        end = sub.end.total_seconds()

        # Split dual-speaker lines like "– Arms out. – Wait, really?"
        has_speaker_dash = bool(re.match(r"^[-–—]\s+", text))
        raw_turns = [t.strip() for t in re.split(r"(?:^|\s+)[-–—]\s+", text) if t.strip()]

        for i, turn in enumerate(raw_turns):
            if (
                i == 0
                and not has_speaker_dash
                and merged
                and (start - merged[-1].end_sec) <= max_gap_sec
                and not merged[-1].text.endswith((".", "?", "!", '"'))
            ):
                merged[-1].end_sec = end
                merged[-1].text = f"{merged[-1].text} {turn}"
            else:
                merged.append(SubLine(len(merged), start, end, turn))

    # Split multi-sentence blocks into individual sentences
    sentences: list[SubLine] = []
    for item in merged:
        for sentence in split_sentences(item.text):
            sentences.append(
                SubLine(
                    index=len(sentences),
                    start_sec=item.start_sec,
                    end_sec=item.end_sec,
                    text=sentence,
                )
            )

    return sentences


def parse_screenplay(path: str | Path) -> list[ScriptLine]:
    """Parse an IMSDb screenplay into a list of ScriptLine objects."""
    raw_lines = Path(path).read_text(encoding="utf-8", errors="ignore").expandtabs(8).splitlines()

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
    speaker_dialogue_indent: int | None = None
    buffer: list[str] = []

    def flush():
        nonlocal current_speaker, speaker_dialogue_indent, buffer
        if current_speaker and buffer:
            text = clean_text(" ".join(buffer))
            for sentence in split_sentences(text):
                utterances.append(
                    ScriptLine(
                        index=len(utterances),
                        scene=current_scene,
                        character=current_speaker,
                        text=sentence,
                    )
                )
        current_speaker = None
        speaker_dialogue_indent = None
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

        if transition_re.match(stripped):
            flush()
            continue

        # Character cue: indented well past base margin, ALL CAPS, not a parenthetical
        if (
            indent >= action_indent + 12
            and not stripped.startswith("(")
            and char_re.match(stripped)
            and len(stripped) <= 40
        ):
            flush()
            current_speaker = re.sub(r"\s*\([^)]+\)", "", stripped).strip()
            continue

        if current_speaker:
            if stripped.startswith("(") and stripped.endswith(")"):
                continue

            # Guard 1: Indented dialogue dropped back to flush-left action margin
            if (
                speaker_dialogue_indent is not None
                and speaker_dialogue_indent > action_indent
                and indent <= action_indent
            ):
                flush()
                continue

            # Guard 2: Wide flush-left line (action paragraph under a centered shot header)
            if indent <= action_indent and len(stripped) >= 52:
                flush()
                continue

            if speaker_dialogue_indent is None:
                speaker_dialogue_indent = indent
            buffer.append(stripped)

    flush()
    return utterances