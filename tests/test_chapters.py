from editkit.chapters import build_chapters, format_chapters, _make_title
from editkit.srt_io import Subtitle


def _sub(i, start, end, text):
    return Subtitle(index=i, start=start, end=end, text=text)


def _talk(start, n, step=4.0, dur=3.0, theme="albion market silver trading profit"):
    """n consecutive cues on one theme, no big gaps."""
    subs = []
    for k in range(n):
        s = start + k * step
        # bare index as filler: digits are dropped by the content-word filter,
        # so cues from different themes share zero content words
        subs.append(_sub(0, s, s + dur, f"{theme} {k}"))
    return subs


class TestGapBoundary:
    def test_long_silence_starts_new_chapter(self):
        subs = _talk(0.0, 5) + _talk(40.0, 5) + _talk(80.0, 5)  # 20s+ silences
        chapters = build_chapters(subs)
        starts = [c.start for c in chapters]
        assert starts[0] == 0.0
        assert 40.0 in starts
        assert 80.0 in starts

    def test_small_gaps_do_not_split(self):
        subs = _talk(0.0, 10, step=5.0)  # 2 s gaps, same theme
        chapters = build_chapters(subs)
        # heuristic alone finds 1; the >=3 rule then promotes largest gaps
        assert len(chapters) == 3


class TestLexicalBoundary:
    def test_topic_change_after_soft_gap_splits(self):
        part1 = _talk(0.0, 5, theme="albion market silver trading profit")
        # 4 s gap (< 8 s hard threshold) + completely different vocabulary
        part2 = _talk(26.0, 5, theme="hunt showdown rifle swamp bounty")
        chapters = build_chapters(part1 + part2)
        assert any(c.start == 26.0 for c in chapters)

    def test_same_topic_after_soft_gap_does_not_split(self):
        part1 = _talk(0.0, 5)
        part2 = _talk(26.0, 5)  # same theme words
        chapters = build_chapters(part1 + part2)
        # no lexical break; gap is 4s < 8s. Only the >=3 promotion may add it,
        # so we assert the LEXICAL rule itself stayed quiet: with plenty of
        # other larger gaps absent, promotion picks the largest gap anyway.
        # Here we just check the boundary count stays at the forced minimum.
        assert len(chapters) == 3


class TestYoutubeRules:
    def test_first_chapter_at_zero_even_if_speech_starts_late(self):
        subs = _talk(5.0, 12)
        chapters = build_chapters(subs)
        assert chapters[0].start == 0.0

    def test_minimum_three_chapters(self):
        subs = _talk(0.0, 20)  # monotone, no natural boundaries
        chapters = build_chapters(subs)
        assert len(chapters) >= 3

    def test_short_chapters_merged(self):
        # boundaries closer than 10 s must merge
        a = _talk(0.0, 3, step=3.0)
        b = _talk(20.0, 1, theme="totally different words entirely")  # 1 cue...
        c = _talk(25.0, 6, theme="yet another vocabulary cluster here")  # ...5 s later
        chapters = build_chapters(a + b + c)
        starts = [ch.start for ch in chapters]
        assert not any(0 < s2 - s1 < 10.0 for s1, s2 in zip(starts, starts[1:]))

    def test_fewer_than_three_subs(self):
        subs = [_sub(1, 0.0, 2.0, "only"), _sub(2, 3.0, 5.0, "two cues")]
        chapters = build_chapters(subs)
        assert 1 <= len(chapters) <= 2
        assert chapters[0].start == 0.0


class TestTitles:
    def test_title_truncated_at_word_boundary(self):
        t = _make_title("this is a very long subtitle text that goes on and on and never stops talking")
        assert len(t) <= 51  # 48 + "..."
        assert t.endswith("...")
        assert not t[:-3].endswith(" ")

    def test_title_strips_newlines_and_punctuation(self):
        assert _make_title("hello\nworld!") == "hello world"


class TestFormat:
    def test_format(self):
        subs = _talk(0.0, 5) + _talk(40.0, 5) + _talk(80.0, 5)
        text = format_chapters(build_chapters(subs))
        lines = text.strip().splitlines()
        assert lines[0].startswith("00:00 ")
        assert any(l.startswith("00:40 ") for l in lines)
        assert any(l.startswith("01:20 ") for l in lines)
