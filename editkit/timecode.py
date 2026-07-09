"""Timecode conversions.

EDL timecodes are SMPTE HH:MM:SS:FF where FF is a FRAME count (not
milliseconds) and depends on the frame rate. v1 supports integer frame
rates only (30, 60, also 24/25/50...). Fractional NTSC rates (23.976,
29.97 drop-frame) are NOT supported; the EDL header says NON-DROP FRAME.

SRT timestamps are HH:MM:SS,mmm (milliseconds).
"""

from __future__ import annotations

import re

from editkit import EditkitError

_SMPTE_RE = re.compile(r"^(\d{1,2}):(\d{2}):(\d{2}):(\d{2})$")
_SRT_TIME_RE = re.compile(r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})")


def validate_fps(fps: int) -> int:
    if not isinstance(fps, int) or fps <= 0:
        raise EditkitError(
            f"--fps must be a positive integer (e.g. 30 or 60), got: {fps!r}. "
            "Fractional rates like 29.97 are not supported in v1."
        )
    return fps


def seconds_to_frames(seconds: float, fps: int) -> int:
    """Nearest-frame rounding. 0.999 s at 30 fps rounds to frame 30 = 00:00:01:00."""
    if seconds < 0:
        raise EditkitError(f"Negative timestamp: {seconds}")
    return round(seconds * fps)


def frames_to_smpte(frames: int, fps: int) -> str:
    ff = frames % fps
    total_seconds = frames // fps
    ss = total_seconds % 60
    mm = (total_seconds // 60) % 60
    hh = total_seconds // 3600
    if hh > 99:
        raise EditkitError(f"Timecode beyond 99 hours: {frames} frames at {fps} fps")
    return f"{hh:02d}:{mm:02d}:{ss:02d}:{ff:02d}"


def seconds_to_smpte(seconds: float, fps: int) -> str:
    return frames_to_smpte(seconds_to_frames(seconds, fps), fps)


def smpte_to_frames(tc: str, fps: int) -> int:
    m = _SMPTE_RE.match(tc.strip())
    if not m:
        raise EditkitError(f"Invalid timecode {tc!r}, expected HH:MM:SS:FF")
    hh, mm, ss, ff = (int(g) for g in m.groups())
    if mm > 59 or ss > 59:
        raise EditkitError(f"Invalid timecode {tc!r}: minutes/seconds out of range")
    if ff >= fps:
        raise EditkitError(
            f"Invalid timecode {tc!r}: frame part {ff} is >= fps {fps}"
        )
    return ((hh * 3600 + mm * 60 + ss) * fps) + ff


def srt_time_to_seconds(text: str) -> float:
    m = _SRT_TIME_RE.search(text)
    if not m:
        raise EditkitError(f"Invalid SRT timestamp: {text!r}")
    hh, mm, ss, frac = m.groups()
    ms = int(frac.ljust(3, "0"))
    return int(hh) * 3600 + int(mm) * 60 + int(ss) + ms / 1000.0


def seconds_to_srt_time(seconds: float) -> str:
    if seconds < 0:
        raise EditkitError(f"Negative timestamp: {seconds}")
    total_ms = round(seconds * 1000)
    ms = total_ms % 1000
    total_s = total_ms // 1000
    ss = total_s % 60
    mm = (total_s // 60) % 60
    hh = total_s // 3600
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def seconds_to_youtube(seconds: float) -> str:
    """YouTube chapter timestamp: MM:SS, or H:MM:SS past one hour (truncated, not rounded)."""
    total = int(seconds)
    hh = total // 3600
    mm = (total % 3600) // 60
    ss = total % 60
    if hh:
        return f"{hh}:{mm:02d}:{ss:02d}"
    return f"{mm:02d}:{ss:02d}"
