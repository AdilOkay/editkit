# editkit

Free transcription workflow for DaVinci Resolve **free version**, 100% local.

One command turns a video (or an existing SRT) into:

1. `transcript.srt` - subtitles via [faster-whisper](https://github.com/SYSTRAN/faster-whisper), on your machine, no cloud, no account
2. `markers.edl` - timeline markers you import straight into Resolve (one marker per subtitle, text in the note)
3. `chapters.txt` - YouTube chapters, ready to paste
4. `description.txt` - description skeleton with the chapter block filled in

Native transcription in Resolve is a Studio feature (295 USD). If you edit on the free version, this is the missing piece.

![demo](docs/demo.gif)

*(demo GIF placeholder)*

## Install

Python 3.10+ required.

```
pip install ./editkit
```

or from a clone:

```
git clone <repo-url>
cd editkit
pip install .
```

## Usage

```
editkit run my_video.mp4
editkit run my_video.mp4 --lang en --model small --fps 60
editkit run existing_subs.srt          # skip transcription, just EDL + chapters
```

Outputs land in `./out/<video name>/`.

| Option | Default | What it does |
|---|---|---|
| `--model` | `small` | faster-whisper model (`tiny`, `base`, `small`, `medium`, `large-v3`). First run downloads it. |
| `--lang` | auto | force transcription language (`fr` or `en`) |
| `--fps` | `30` | frame rate of YOUR Resolve timeline. EDL timecodes are `HH:MM:SS:FF` where FF is frames, so this must match or every marker drifts. |
| `--start-tc` | `01:00:00:00` | start timecode of your timeline. Resolve defaults to 01:00:00:00; pass `00:00:00:00` if yours starts at zero. |
| `--out` | `out` | output root directory |

Input formats: `.mp4` `.mov` `.mkv` `.wav`, or `.srt` to reuse existing subtitles.

## Import the markers into Resolve

1. Open your timeline (check its frame rate matches `--fps`).
2. Media Pool > right-click your timeline > **Timelines > Import > Timeline Markers from EDL**.
3. Pick `markers.edl`. Each subtitle appears as a blue marker with its text as the note.

If markers land in the wrong place, the two usual causes:

- timeline frame rate differs from `--fps` (re-run with the right value)
- timeline start timecode differs from `--start-tc` (Resolve default is `01:00:00:00`)

## Notes and limits (v1)

- Integer frame rates only (24, 25, 30, 60...). Fractional NTSC rates (23.976, 29.97 drop-frame) are not supported yet; the EDL is written `FCM: NON-DROP FRAME`.
- Transcription runs on CPU (int8). A 20 min video takes a few minutes with the `small` model. GPU is a v2 topic.
- Chapter detection is a heuristic (silences over 8 s or a clear vocabulary shift, minimum 3 chapters, first at 00:00, 10 s minimum per chapter as YouTube requires). Treat `chapters.txt` as a solid draft, not gospel.
- Accented characters in marker notes are written as UTF-8. Tested on Resolve 18+; if your import shows garbled accents, open an issue with your Resolve version.
- Everything is local. No telemetry, no upload, no account.

## Development

```
pip install -e ".[dev]"
pytest
```

## License

MIT. See [LICENSE](LICENSE).
