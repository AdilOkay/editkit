"""Local transcription via faster-whisper. Imported lazily so the SRT-input
path (and the test suite) works without faster-whisper installed."""

from __future__ import annotations

import sys
from pathlib import Path

from editkit import EditkitError
from editkit.srt_io import Subtitle


def transcribe(
    path: Path,
    model_size: str = "small",
    lang: str | None = None,
) -> list[Subtitle]:
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:
        raise EditkitError(
            "faster-whisper is not installed. Run: pip install faster-whisper"
        ) from e

    print(f"Loading whisper model '{model_size}' (first run downloads it)...", file=sys.stderr)
    # CPU int8: runs everywhere, no CUDA setup. GPU support is a v2 topic.
    model = WhisperModel(model_size, device="cpu", compute_type="int8")

    print(f"Transcribing {path.name}...", file=sys.stderr)
    try:
        segments, info = model.transcribe(str(path), language=lang, vad_filter=True)
    except Exception as e:
        raise EditkitError(f"Transcription failed on {path.name}: {e}") from e

    subs: list[Subtitle] = []
    for seg in segments:
        text = seg.text.strip()
        if not text:
            continue
        subs.append(Subtitle(index=len(subs) + 1, start=seg.start, end=seg.end, text=text))
        print(f"  [{seg.end:8.1f}s] {text[:60]}", file=sys.stderr)

    if not subs:
        raise EditkitError(
            f"No speech detected in {path.name} (language detected: {info.language})."
        )
    return subs
