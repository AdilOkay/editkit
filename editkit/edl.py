"""Marker EDL generation for DaVinci Resolve.

Import path in Resolve: Media Pool > right-click timeline > Timelines >
Import > Timeline Markers from EDL.

Format facts that matter:
- Timecodes are SMPTE HH:MM:SS:FF. FF is FRAMES and depends on --fps.
  A cue at 1.5 s is 00:00:01:15 at 30 fps but 00:00:01:30 at 60 fps.
- Resolve places each marker at the event's RECORD IN timecode on the
  CURRENT timeline. Resolve timelines start at 01:00:00:00 by default,
  so the record timecodes are offset by --start-tc (default 01:00:00:00).
  If your timeline starts at 00:00:00:00, pass --start-tc 00:00:00:00.
- The marker note/color line is " |C:<color> |M:<note> |D:<frames>".
"""

from __future__ import annotations

import re

from editkit.srt_io import Subtitle
from editkit.timecode import frames_to_smpte, seconds_to_frames, smpte_to_frames

DEFAULT_START_TC = "01:00:00:00"
DEFAULT_COLOR = "ResolveColorBlue"

_WS_RE = re.compile(r"\s+")


def _sanitize_note(text: str) -> str:
    """One line, no pipes (pipe is the EDL note field separator)."""
    return _WS_RE.sub(" ", text.replace("|", "/")).strip()


def subtitles_to_marker_edl(
    subs: list[Subtitle],
    fps: int,
    start_tc: str = DEFAULT_START_TC,
    title: str = "editkit markers",
    color: str = DEFAULT_COLOR,
) -> str:
    offset = smpte_to_frames(start_tc, fps)
    lines = [f"TITLE: {title}", "FCM: NON-DROP FRAME", ""]
    for n, sub in enumerate(subs, 1):
        rec_in = offset + seconds_to_frames(sub.start, fps)
        rec_out = rec_in + 1  # 1-frame event; marker duration lives in |D:
        tc_in = frames_to_smpte(rec_in, fps)
        tc_out = frames_to_smpte(rec_out, fps)
        num = f"{n:03d}"
        lines.append(f"{num}  001      V     C        {tc_in} {tc_out} {tc_in} {tc_out}  ")
        lines.append(f" |C:{color} |M:{_sanitize_note(sub.text)} |D:1")
        lines.append("")
    return "\n".join(lines)
