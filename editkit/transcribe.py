"""Local transcription via faster-whisper. Imported lazily so the SRT-input
path (and the test suite) works without faster-whisper installed.

Progress is reported through optional callbacks instead of printing, so both
the CLI and the GUI can present it however they like. When no callback is
passed the function is silent (a library should not write to stderr on its
own); the CLI wires callbacks that reproduce the old stderr output."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

from editkit import EditkitError
from editkit.srt_io import Subtitle

# on_segment(subtitle, end_seconds, total_duration_seconds)
StatusFn = Callable[[str], None]
SegmentFn = Callable[[Subtitle, float, float], None]


def transcribe(
    path: Path,
    model_size: str = "small",
    lang: str | None = None,
    on_status: Optional[StatusFn] = None,
    on_segment: Optional[SegmentFn] = None,
) -> list[Subtitle]:
    def status(msg: str) -> None:
        if on_status:
            on_status(msg)

    try:
        from faster_whisper import WhisperModel
    except ImportError as e:
        raise EditkitError(
            "faster-whisper is not installed. Run: pip install faster-whisper"
        ) from e

    status(f"Loading whisper model '{model_size}' (first run downloads it)...")
    # CPU int8: runs everywhere, no CUDA setup. GPU support is a v2 topic.
    model = WhisperModel(model_size, device="cpu", compute_type="int8")

    status(f"Transcribing {path.name}...")
    try:
        segments, info = model.transcribe(str(path), language=lang, vad_filter=True)
    except Exception as e:
        raise EditkitError(f"Transcription failed on {path.name}: {e}") from e

    total = float(getattr(info, "duration", 0.0) or 0.0)
    subs: list[Subtitle] = []
    for seg in segments:
        text = seg.text.strip()
        if not text:
            continue
        sub = Subtitle(index=len(subs) + 1, start=seg.start, end=seg.end, text=text)
        subs.append(sub)
        if on_segment:
            on_segment(sub, float(seg.end), total)

    if not subs:
        raise EditkitError(
            f"No speech detected in {path.name} (language detected: {info.language})."
        )
    return subs
