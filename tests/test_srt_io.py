import pytest

from editkit import EditkitError
from editkit.srt_io import Subtitle, format_srt, load_srt, parse_srt

BASIC = """1
00:00:00,000 --> 00:00:02,500
Hello world

2
00:00:03,000 --> 00:00:05,000
Second cue
"""


class TestParse:
    def test_basic(self):
        subs = parse_srt(BASIC)
        assert len(subs) == 2
        assert subs[0].start == 0.0
        assert subs[0].end == 2.5
        assert subs[0].text == "Hello world"
        assert subs[1].text == "Second cue"

    def test_crlf_and_bom(self):
        content = "﻿" + BASIC.replace("\n", "\r\n")
        subs = parse_srt(content)
        assert len(subs) == 2
        assert subs[0].text == "Hello world"

    def test_multiline_cue(self):
        content = "1\n00:00:00,000 --> 00:00:02,000\nline one\nline two\n"
        subs = parse_srt(content)
        assert subs[0].text == "line one\nline two"

    def test_missing_index_lines(self):
        content = "00:00:00,000 --> 00:00:02,000\nno index here\n"
        subs = parse_srt(content)
        assert len(subs) == 1

    def test_out_of_order_cues_sorted(self):
        content = (
            "1\n00:00:10,000 --> 00:00:12,000\nlater\n\n"
            "2\n00:00:01,000 --> 00:00:03,000\nearlier\n"
        )
        subs = parse_srt(content)
        assert [s.text for s in subs] == ["earlier", "later"]
        assert [s.index for s in subs] == [1, 2]

    def test_empty_cue_skipped(self):
        content = (
            "1\n00:00:00,000 --> 00:00:02,000\n\n\n"
            "2\n00:00:03,000 --> 00:00:05,000\nreal text\n"
        )
        subs = parse_srt(content)
        assert len(subs) == 1
        assert subs[0].text == "real text"

    def test_no_subtitles_is_error(self):
        with pytest.raises(EditkitError):
            parse_srt("just some text, no timings")

    def test_end_before_start_is_error(self):
        with pytest.raises(EditkitError):
            parse_srt("1\n00:00:05,000 --> 00:00:01,000\nbackwards\n")


class TestFormat:
    def test_roundtrip(self):
        subs = parse_srt(BASIC)
        again = parse_srt(format_srt(subs))
        assert [(s.start, s.end, s.text) for s in again] == [
            (s.start, s.end, s.text) for s in subs
        ]

    def test_renumbers(self):
        subs = [
            Subtitle(index=7, start=0.0, end=1.0, text="a"),
            Subtitle(index=99, start=2.0, end=3.0, text="b"),
        ]
        out = format_srt(subs)
        assert out.startswith("1\n")
        assert "\n\n2\n" in out


class TestLoad:
    def test_utf8_file(self, tmp_path):
        p = tmp_path / "t.srt"
        p.write_text("1\n00:00:00,000 --> 00:00:01,000\ncafe creme\n", encoding="utf-8")
        assert load_srt(p)[0].text == "cafe creme"

    def test_cp1252_file(self, tmp_path):
        p = tmp_path / "t.srt"
        p.write_bytes("1\n00:00:00,000 --> 00:00:01,000\ncaf\xe9\n".encode("cp1252"))
        assert load_srt(p)[0].text == "café"
