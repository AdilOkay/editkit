"""editkit CLI. Usage: editkit run <file> [options]"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from editkit import EditkitError, __version__
from editkit.chapters import build_chapters, format_chapters
from editkit.describe import build_description
from editkit.edl import DEFAULT_START_TC, subtitles_to_marker_edl
from editkit.srt_io import format_srt, load_srt
from editkit.timecode import smpte_to_frames, validate_fps

MEDIA_EXTS = {".mp4", ".mov", ".mkv", ".wav"}


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="editkit",
        description=(
            "Local toolkit for editors on DaVinci Resolve (free version): "
            "video/audio -> SRT subtitles + timeline marker EDL + YouTube chapters. "
            "Everything runs on your machine, nothing is uploaded."
        ),
    )
    parser.add_argument("--version", action="version", version=f"editkit {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser(
        "run",
        help="Process one media file (.mp4 .mov .mkv .wav) or an existing .srt",
    )
    run.add_argument("input", help="video/audio file, or .srt to skip transcription")
    run.add_argument(
        "--model",
        default="small",
        help="faster-whisper model: tiny, base, small (default), medium, large-v3",
    )
    run.add_argument(
        "--lang",
        choices=["fr", "en"],
        default=None,
        help="transcription language (default: auto-detect)",
    )
    run.add_argument(
        "--fps",
        type=int,
        default=30,
        help="timeline frame rate for EDL timecodes, integer (default 30; use 60 for 60 fps timelines)",
    )
    run.add_argument(
        "--start-tc",
        default=DEFAULT_START_TC,
        metavar="HH:MM:SS:FF",
        help=(
            "start timecode of your Resolve timeline (default 01:00:00:00, "
            "Resolve's default; use 00:00:00:00 if your timeline starts at zero)"
        ),
    )
    run.add_argument(
        "--out",
        default="out",
        help="output root directory (default ./out); files go to <out>/<input name>/",
    )
    run.set_defaults(func=_cmd_run)
    return parser


def _cmd_run(args: argparse.Namespace) -> int:
    input_path = Path(args.input)
    if not input_path.exists():
        raise EditkitError(f"File not found: {input_path}")
    if input_path.is_dir():
        raise EditkitError(f"{input_path} is a directory; editkit processes one file at a time.")

    fps = validate_fps(args.fps)
    smpte_to_frames(args.start_tc, fps)  # validate early, before any slow work

    outdir = Path(args.out) / input_path.stem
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
        print(f"Input is an SRT, skipping transcription: {input_path.name}")
        subs = load_srt(input_path)
    elif ext in MEDIA_EXTS:
        from editkit.transcribe import transcribe  # lazy: pulls faster-whisper

        subs = transcribe(input_path, model_size=args.model, lang=args.lang)
    else:
        supported = " ".join(sorted(MEDIA_EXTS | {".srt"}))
        raise EditkitError(f"Unsupported format: {ext or '(no extension)'} (supported: {supported})")

    chapters = build_chapters(subs)

    (outdir / "transcript.srt").write_text(format_srt(subs), encoding="utf-8")
    (outdir / "markers.edl").write_text(
        subtitles_to_marker_edl(subs, fps=fps, start_tc=args.start_tc,
                                title=f"{input_path.stem} markers"),
        encoding="utf-8",
    )
    (outdir / "chapters.txt").write_text(format_chapters(chapters), encoding="utf-8")
    (outdir / "description.txt").write_text(build_description(chapters), encoding="utf-8")

    print(f"Done: {len(subs)} subtitles, {len(chapters)} chapters -> {outdir}")
    print(f"  transcript.srt   ({len(subs)} cues)")
    print(f"  markers.edl      ({len(subs)} markers, {fps} fps, start {args.start_tc})")
    print(f"  chapters.txt     ({len(chapters)} chapters)")
    print("  description.txt")
    print("Import markers in Resolve: Media Pool > right-click timeline > "
          "Timelines > Import > Timeline Markers from EDL")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except EditkitError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
