import pytest

from editkit import EditkitError
from editkit.timecode import (
    seconds_to_frames,
    seconds_to_smpte,
    seconds_to_srt_time,
    seconds_to_youtube,
    smpte_to_frames,
    srt_time_to_seconds,
)


class TestSecondsToSmpte:
    def test_zero(self):
        assert seconds_to_smpte(0.0, 30) == "00:00:00:00"

    def test_whole_second_30fps(self):
        assert seconds_to_smpte(1.0, 30) == "00:00:01:00"

    def test_half_second_depends_on_fps(self):
        # THE trap: FF is frames, not milliseconds
        assert seconds_to_smpte(1.5, 30) == "00:00:01:15"
        assert seconds_to_smpte(1.5, 60) == "00:00:01:30"

    def test_rounding_carries_to_next_second(self):
        # 0.999 s * 30 fps = 29.97 -> rounds to frame 30 -> 00:00:01:00
        assert seconds_to_smpte(0.999, 30) == "00:00:01:00"

    def test_rounding_down(self):
        # 0.983 s * 30 fps = 29.49 -> frame 29
        assert seconds_to_smpte(0.983, 30) == "00:00:00:29"

    def test_minute_and_hour_carry(self):
        assert seconds_to_smpte(59.0, 30) == "00:00:59:00"
        assert seconds_to_smpte(60.0, 30) == "00:01:00:00"
        assert seconds_to_smpte(3600.0, 30) == "01:00:00:00"

    def test_frame_part_never_reaches_fps(self):
        for fps in (24, 25, 30, 60):
            for s in (0.01, 0.5, 0.99, 1.999, 61.03, 3599.97):
                ff = int(seconds_to_smpte(s, fps).split(":")[3])
                assert ff < fps

    def test_negative_rejected(self):
        with pytest.raises(EditkitError):
            seconds_to_smpte(-1.0, 30)


class TestSmpteToFrames:
    def test_roundtrip(self):
        for fps in (30, 60):
            for frames in (0, 1, 29, 30, 1799, 1800, 108000):
                from editkit.timecode import frames_to_smpte
                assert smpte_to_frames(frames_to_smpte(frames, fps), fps) == frames

    def test_default_resolve_start(self):
        assert smpte_to_frames("01:00:00:00", 30) == 108000
        assert smpte_to_frames("01:00:00:00", 60) == 216000

    def test_rejects_frame_part_at_fps(self):
        with pytest.raises(EditkitError):
            smpte_to_frames("00:00:00:30", 30)

    def test_rejects_garbage(self):
        for bad in ("", "1:2:3", "00:00:00,00", "aa:bb:cc:dd", "00:61:00:00"):
            with pytest.raises(EditkitError):
                smpte_to_frames(bad, 30)


class TestSrtTime:
    def test_parse(self):
        assert srt_time_to_seconds("00:00:01,500") == 1.5
        assert srt_time_to_seconds("01:02:03,004") == 3723.004
        assert srt_time_to_seconds("00:00:01.500") == 1.5  # dot variant

    def test_format(self):
        assert seconds_to_srt_time(1.5) == "00:00:01,500"
        assert seconds_to_srt_time(3723.004) == "01:02:03,004"

    def test_roundtrip(self):
        for s in (0.0, 0.001, 1.5, 59.999, 3600.0, 7261.042):
            assert srt_time_to_seconds(seconds_to_srt_time(s)) == pytest.approx(s)


class TestYoutubeTime:
    def test_under_an_hour(self):
        assert seconds_to_youtube(0) == "00:00"
        assert seconds_to_youtube(65.9) == "01:05"  # truncated, never rounded up
        assert seconds_to_youtube(600) == "10:00"

    def test_over_an_hour(self):
        assert seconds_to_youtube(3600) == "1:00:00"
        assert seconds_to_youtube(3725) == "1:02:05"
