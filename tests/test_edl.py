from editkit.edl import subtitles_to_marker_edl
from editkit.srt_io import Subtitle


def _subs():
    return [
        Subtitle(index=1, start=0.0, end=2.0, text="First words"),
        Subtitle(index=2, start=1.5, end=3.0, text="One and a half"),
        Subtitle(index=3, start=90.25, end=92.0, text="Multi\nline | with pipe"),
    ]


class TestMarkerEdl:
    def test_header(self):
        edl = subtitles_to_marker_edl(_subs(), fps=30)
        lines = edl.splitlines()
        assert lines[0] == "TITLE: editkit markers"
        assert lines[1] == "FCM: NON-DROP FRAME"
        assert lines[2] == ""

    def test_record_tc_default_offset_30fps(self):
        # Resolve timelines start at 01:00:00:00 by default
        edl = subtitles_to_marker_edl(_subs(), fps=30)
        assert "001  001      V     C        01:00:00:00 01:00:00:01 01:00:00:00 01:00:00:01" in edl
        # 1.5 s at 30 fps = frame 45 -> 01:00:01:15
        assert "01:00:01:15 01:00:01:16 01:00:01:15 01:00:01:16" in edl
        # 90.25 s at 30 fps = frame 2707.5 -> round 2708 -> 90 s + 8 frames
        assert "01:01:30:08" in edl

    def test_record_tc_60fps_differs(self):
        edl = subtitles_to_marker_edl(_subs(), fps=60)
        # 1.5 s at 60 fps = frame 90 -> 01:00:01:30
        assert "01:00:01:30 01:00:01:31 01:00:01:30 01:00:01:31" in edl
        # 90.25 s at 60 fps = frame 5415 -> exactly 15 frames past 90 s
        assert "01:01:30:15" in edl

    def test_zero_start_tc(self):
        edl = subtitles_to_marker_edl(_subs(), fps=30, start_tc="00:00:00:00")
        assert "001  001      V     C        00:00:00:00 00:00:00:01" in edl

    def test_note_lines(self):
        edl = subtitles_to_marker_edl(_subs(), fps=30)
        assert " |C:ResolveColorBlue |M:First words |D:1" in edl

    def test_note_sanitized_no_pipes_no_newlines(self):
        edl = subtitles_to_marker_edl(_subs(), fps=30)
        assert "Multi line / with pipe" in edl
        for line in edl.splitlines():
            if line.startswith(" |"):
                # only the 3 field separators are allowed
                assert line.count("|") == 3

    def test_one_event_per_subtitle(self):
        edl = subtitles_to_marker_edl(_subs(), fps=30)
        events = [l for l in edl.splitlines() if l[:3].isdigit()]
        assert len(events) == 3
        assert [e[:3] for e in events] == ["001", "002", "003"]
