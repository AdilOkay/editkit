from pathlib import Path

from editkit.cli import main

FIFTY_LINES = "\n\n".join(
    f"{i}\n"
    f"00:{(i - 1) * 7 // 60:02d}:{(i - 1) * 7 % 60:02d},000 --> "
    f"00:{((i - 1) * 7 + 4) // 60:02d}:{((i - 1) * 7 + 4) % 60:02d},500\n"
    f"Synthetic cue number {i} talking about topic {(i - 1) // 10}"
    for i in range(1, 51)
) + "\n"


class TestRunOnSrt:
    def test_full_pipeline_from_srt(self, tmp_path, monkeypatch, capsys):
        src = tmp_path / "video_demo.srt"
        src.write_text(FIFTY_LINES, encoding="utf-8")
        monkeypatch.chdir(tmp_path)

        rc = main(["run", str(src)])

        assert rc == 0
        outdir = tmp_path / "out" / "video_demo"
        for name in ("transcript.srt", "markers.edl", "chapters.txt", "description.txt"):
            assert (outdir / name).exists(), name

        edl = (outdir / "markers.edl").read_text(encoding="utf-8")
        assert edl.startswith("TITLE: video_demo markers\nFCM: NON-DROP FRAME")
        assert edl.count("|M:") == 50

        chapters = (outdir / "chapters.txt").read_text(encoding="utf-8")
        assert chapters.startswith("00:00 ")
        assert len(chapters.strip().splitlines()) >= 3

        description = (outdir / "description.txt").read_text(encoding="utf-8")
        assert "Chapters:" in description
        assert "00:00 " in description

    def test_custom_fps_and_start_tc(self, tmp_path, monkeypatch):
        src = tmp_path / "clip.srt"
        src.write_text("1\n00:00:01,500 --> 00:00:03,000\nhello there\n", encoding="utf-8")
        monkeypatch.chdir(tmp_path)

        rc = main(["run", str(src), "--fps", "60", "--start-tc", "00:00:00:00"])

        assert rc == 0
        edl = (tmp_path / "out" / "clip" / "markers.edl").read_text(encoding="utf-8")
        # 1.5 s at 60 fps, zero offset -> 00:00:01:30
        assert "00:00:01:30 00:00:01:31" in edl


class TestErrors:
    def test_missing_file(self, capsys):
        rc = main(["run", "does_not_exist.mp4"])
        assert rc == 2
        assert "File not found" in capsys.readouterr().err

    def test_unsupported_format(self, tmp_path, capsys):
        bad = tmp_path / "notes.txt"
        bad.write_text("hello", encoding="utf-8")
        rc = main(["run", str(bad)])
        assert rc == 2
        err = capsys.readouterr().err
        assert "Unsupported format" in err
        assert ".srt" in err  # the message lists what IS supported

    def test_invalid_start_tc(self, tmp_path, capsys):
        src = tmp_path / "a.srt"
        src.write_text("1\n00:00:00,000 --> 00:00:01,000\nx\n", encoding="utf-8")
        rc = main(["run", str(src), "--start-tc", "garbage"])
        assert rc == 2
        assert "timecode" in capsys.readouterr().err.lower()

    def test_invalid_fps(self, tmp_path, capsys):
        src = tmp_path / "a.srt"
        src.write_text("1\n00:00:00,000 --> 00:00:01,000\nx\n", encoding="utf-8")
        rc = main(["run", str(src), "--fps", "-5"])
        assert rc == 2

    def test_directory_input(self, tmp_path, capsys):
        rc = main(["run", str(tmp_path)])
        assert rc == 2
        assert "directory" in capsys.readouterr().err
