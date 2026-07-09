"""SRT parsing and writing.

Tolerant parser: BOM, CRLF/LF, optional index lines, multi-line cues,
comma or dot millisecond separator. Cues are returned sorted by start time.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from editkit import EditkitError
from editkit.timecode import seconds_to_srt_time, srt_time_to_seconds

_TIMING_RE = re.compile(
    r"(\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})\s*-->\s*(\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})"
)


@dataclass
class Subtitle:
    index: int
    start: float  # seconds
    end: float    # seconds
    text: str     # may contain newlines


def parse_srt(content: str) -> list[Subtitle]:
    content = content.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")
    blocks = re.split(r"\n{2,}", content.strip())
    subs: list[Subtitle] = []
    for block in blocks:
        lines = block.split("\n")
        timing_at = None
        for i, ln in enumerate(lines):
            if _TIMING_RE.search(ln):
                timing_at = i
                break
        if timing_at is None:
            continue  # stray block (e.g. lone index or comment), skip
        m = _TIMING_RE.search(lines[timing_at])
        start = srt_time_to_seconds(m.group(1))
        end = srt_time_to_seconds(m.group(2))
        if end < start:
            raise EditkitError(
                f"SRT cue ends before it starts: {lines[timing_at].strip()!r}"
            )
        text = "\n".join(lines[timing_at + 1:]).strip()
        if not text:
            continue  # empty cue carries no marker/chapter value
        subs.append(Subtitle(index=len(subs) + 1, start=start, end=end, text=text))
    if not subs:
        raise EditkitError("No subtitles found in SRT input.")
    subs.sort(key=lambda s: s.start)
    for i, s in enumerate(subs, 1):
        s.index = i
    return subs


def load_srt(path: Path) -> list[Subtitle]:
    try:
        raw = path.read_bytes()
    except OSError as e:
        raise EditkitError(f"Cannot read {path}: {e}") from e
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            return parse_srt(raw.decode(enc))
        except UnicodeDecodeError:
            continue
    raise EditkitError(f"Cannot decode {path} as UTF-8 or CP1252.")


def format_srt(subs: list[Subtitle]) -> str:
    parts = []
    for i, s in enumerate(subs, 1):
        parts.append(
            f"{i}\n{seconds_to_srt_time(s.start)} --> {seconds_to_srt_time(s.end)}\n{s.text}"
        )
    return "\n\n".join(parts) + "\n"
