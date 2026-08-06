"""editkit CLI. Usage: editkit run <file> [options]"""

from __future__ import annotations

import argparse
import sys

from editkit import EditkitError, __version__
from editkit.edl import DEFAULT_START_TC
from editkit.pipeline import process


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
    # All progress/log chatter goes to stderr; the result summary goes to stdout.
    result = process(
        args.input,
        model=args.model,
        lang=args.lang,
        fps=args.fps,
        start_tc=args.start_tc,
        out=args.out,
        on_log=lambda msg: print(msg, file=sys.stderr),
    )

    print(f"Done: {result.n_subs} subtitles, {result.n_chapters} chapters -> {result.outdir}")
    print(f"  transcript.srt   ({result.n_subs} cues)")
    print(f"  markers.edl      ({result.n_subs} markers, {result.fps} fps, start {result.start_tc})")
    print(f"  chapters.txt     ({result.n_chapters} chapters)")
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
