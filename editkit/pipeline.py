"""The processing chain, with no interface of its own.

Why this module exists: `editkit run` and the GUI do exactly the same work, and the
only thing they disagree on is how to show it. When the orchestration lived inside
`cli.py`, the GUI had two options and both were bad. Shell out to the CLI and progress
becomes a stream of text nobody can turn into a progress bar. Copy the orchestration
into the GUI and the two drift apart at the first change, so a fix made on one side
silently misses the other.

So this module knows nothing about argparse, print, stderr or widgets. It reports
through optional callbacks that are silent when absent, exactly like `transcribe` does.
The CLI and the GUI become two thin views of one chain, and a correction made here is
worth it for both.

RECONSTRUCTED ON 2026-08-06, and the reason is worth keeping.

This file was written before the GUI (which imports `ProcessResult` and `process` from
it), it worked at build time (the v1 self-test recorded "pipeline OK: 1 subs, 1
chapters"), and then it was **never committed and disappeared from disk**. Both repos
kept importing it, so both stopped starting: `python -m editkit` and `python -m
editkit_gui` each died on `ModuleNotFoundError`. EditKit GUI v1 had been posted to
r/editors on 17/07 with a discount code, meaning the published product could no longer
be rebuilt from its own sources. The only surviving copy is compiled inside
`EditKitGUI.exe`.

It is reconstructed from three sources that agree, not from memory: the body of
`_cmd_run` as it stands in the last commit before the split, and the two call sites,
which between them pin every argument and every attribute read off the result.

The lesson, and it costs nothing to write down: a file that no other file imports can
go missing quietly. A file that two packages import cannot, but only once someone
runs them. Nothing ran them for three weeks.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from editkit import EditkitError
from editkit.chapters import build_chapters, format_chapters
from editkit.describe import build_description
from editkit.edl import DEFAULT_START_TC, subtitles_to_marker_edl
from editkit.srt_io import Subtitle, format_srt, load_srt
from editkit.timecode import smpte_to_frames, validate_fps

# Media we hand to faster-whisper. `.srt` is handled separately: it skips
# transcription entirely, which is what makes the test suite runnable without
# faster-whisper installed.
MEDIA_EXTS = {".mp4", ".mov", ".mkv", ".wav"}

LogFn = Callable[[str], None]
# on_progress(fraction_between_0_and_1, message)
ProgressFn = Callable[[float, str], None]


@dataclass
class ProcessResult:
    """What a finished run produced. Read by both the CLI summary and the GUI."""

    outdir: Path
    n_subs: int
    n_chapters: int
    fps: int
    start_tc: str
    files: list[Path] = field(default_factory=list)


def process(
    source,
    *,
    model: str = "small",
    lang: str | None = None,
    fps: int = 25,
    start_tc: str = DEFAULT_START_TC,
    out: str | Path = "editkit-out",
    on_log: Optional[LogFn] = None,
    on_progress: Optional[ProgressFn] = None,
) -> ProcessResult:
    """Run the full chain on one file and return what it wrote.

    Raises EditkitError for anything the user can act on: missing file, a directory
    instead of a file, an unsupported extension, an unwritable output path. Both
    callers catch that type and show its message, so never raise a bare Exception
    for a situation the user could fix.
    """

    def log(msg: str) -> None:
        if on_log:
            on_log(msg)

    def progress(frac: float, msg: str) -> None:
        if on_progress:
            # Clamp: a segment can end fractionally past the reported duration, and a
            # progress bar that jumps over 100 percent looks like a bug to the user.
            on_progress(max(0.0, min(1.0, frac)), msg)

    input_path = Path(source)
    if not input_path.exists():
        raise EditkitError(f"File not found: {input_path}")
    if input_path.is_dir():
        raise EditkitError(f"{input_path} is a directory; editkit processes one file at a time.")

    fps = validate_fps(fps)
    smpte_to_frames(start_tc, fps)  # validate early, before any slow work

    outdir = Path(out) / input_path.stem
    try:
        outdir.mkdir(parents=True, exist_ok=True)
    except PermissionError:
        raise EditkitError(
            f"Cannot create output directory: {outdir}\n"
            f"  Tip: use --out to specify a writable path, e.g. --out C:\\Users\\okaya\\Desktop\\editkit-out"
        )
    except OSError as exc:
        raise EditkitError(f"Cannot create output directory: {outdir}\n  {exc}")

    ext = input_path.suffix.lower()
    if ext == ".srt":
        log(f"Input is an SRT, skipping transcription: {input_path.name}")
        progress(0.5, "Reading subtitles")
        subs: list[Subtitle] = load_srt(input_path)
    elif ext in MEDIA_EXTS:
        from editkit.transcribe import transcribe  # lazy: pulls faster-whisper

        def on_segment(sub: Subtitle, end_s: float, total_s: float) -> None:
            log(f"  [{end_s:8.1f}s] {sub.text[:60]}")
            if total_s > 0:
                # Transcription is the long leg; it owns the first 90 percent of the
                # bar. Writing the four files is instant and owns the rest.
                progress(0.9 * (end_s / total_s), "Transcribing")

        subs = transcribe(
            input_path,
            model_size=model,
            lang=lang,
            on_status=log,
            on_segment=on_segment,
        )
    else:
        supported = " ".join(sorted(MEDIA_EXTS | {".srt"}))
        raise EditkitError(f"Unsupported format: {ext or '(no extension)'} (supported: {supported})")

    progress(0.9, "Building chapters")
    chapters = build_chapters(subs)

    srt_path = outdir / "transcript.srt"
    edl_path = outdir / "markers.edl"
    chapters_path = outdir / "chapters.txt"
    description_path = outdir / "description.txt"

    srt_path.write_text(format_srt(subs), encoding="utf-8")
    edl_path.write_text(
        subtitles_to_marker_edl(subs, fps=fps, start_tc=start_tc,
                                title=f"{input_path.stem} markers"),
        encoding="utf-8",
    )
    chapters_path.write_text(format_chapters(chapters), encoding="utf-8")
    description_path.write_text(build_description(chapters), encoding="utf-8")

    progress(1.0, "Done")

    return ProcessResult(
        outdir=outdir,
        n_subs=len(subs),
        n_chapters=len(chapters),
        fps=fps,
        start_tc=start_tc,
        files=[srt_path, edl_path, chapters_path, description_path],
    )
