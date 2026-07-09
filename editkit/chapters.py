"""YouTube chapter generation from subtitles.

Heuristic (v1, deterministic):
- New chapter when the silence between two cues exceeds GAP_THRESHOLD (8 s),
  OR on a lexical break: the cue shares zero content words with the 3
  previous cues, has at least 3 content words of its own, and follows a
  silence of at least SOFT_GAP (2 s). The soft-gap condition keeps normal
  fast speech from over-splitting.
- Chapters shorter than MIN_CHAPTER_SEC (10 s, YouTube's own minimum) are
  merged into the previous one.
- YouTube requires at least 3 chapters and the first at 00:00. If the
  heuristic finds fewer, the largest remaining silences are promoted to
  boundaries; the first chapter always starts at 00:00.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from editkit.srt_io import Subtitle
from editkit.timecode import seconds_to_youtube

GAP_THRESHOLD = 8.0
SOFT_GAP = 2.0
MIN_CHAPTER_SEC = 10.0
MIN_CHAPTERS = 3
TITLE_MAX_CHARS = 48

_WORD_RE = re.compile(r"[\w']+", re.UNICODE)

_STOPWORDS = {
    # fr
    "le", "la", "les", "un", "une", "des", "de", "du", "et", "ou", "mais",
    "donc", "car", "que", "qui", "quoi", "dans", "sur", "avec", "pour",
    "pas", "plus", "moins", "tres", "bien", "tout", "tous", "toute",
    "c'est", "est", "sont", "etre", "avoir", "fait", "faire", "comme",
    "alors", "aussi", "apres", "avant", "ici", "vous", "nous", "ils",
    "elle", "elles", "mon", "ton", "son", "mes", "tes", "ses", "notre",
    "votre", "leur", "moi", "toi", "lui", "cette", "ces", "cet", "quand",
    # en
    "the", "a", "an", "and", "or", "but", "so", "of", "in", "on", "at",
    "to", "for", "with", "is", "are", "was", "were", "be", "been", "it",
    "this", "that", "these", "those", "i", "you", "we", "they", "he",
    "she", "my", "your", "our", "their", "not", "no", "yes", "do", "does",
    "did", "have", "has", "had", "will", "would", "can", "could", "just",
    "like", "get", "got", "go", "going", "now", "then", "here", "there",
    "what", "when", "where", "how", "why", "all", "some", "very", "really",
}


@dataclass
class Chapter:
    start: float  # seconds
    title: str


def _content_words(text: str) -> set[str]:
    return {
        t
        for t in (w.lower() for w in _WORD_RE.findall(text))
        if len(t) > 2 and t not in _STOPWORDS
    }


def _is_lexical_break(subs: list[Subtitle], i: int) -> bool:
    if subs[i].start - subs[i - 1].end < SOFT_GAP:
        return False
    cur = _content_words(subs[i].text)
    if len(cur) < 3:
        return False
    prev: set[str] = set()
    for s in subs[max(0, i - 3):i]:
        prev |= _content_words(s.text)
    if not prev:
        return False
    return not (cur & prev)


def _make_title(text: str) -> str:
    flat = re.sub(r"\s+", " ", text).strip().rstrip(".,;:!?")
    if len(flat) <= TITLE_MAX_CHARS:
        return flat
    cut = flat[:TITLE_MAX_CHARS]
    if " " in cut:
        cut = cut[: cut.rfind(" ")]
    return cut + "..."


def _boundaries(subs: list[Subtitle]) -> list[int]:
    bounds = [0]
    for i in range(1, len(subs)):
        gap = subs[i].start - subs[i - 1].end
        if gap > GAP_THRESHOLD or _is_lexical_break(subs, i):
            bounds.append(i)
    # merge chapters shorter than MIN_CHAPTER_SEC into the previous one
    filtered = [0]
    for b in bounds[1:]:
        if subs[b].start - subs[filtered[-1]].start >= MIN_CHAPTER_SEC:
            filtered.append(b)
    # promote largest silences until MIN_CHAPTERS is reached
    if len(filtered) < MIN_CHAPTERS and len(subs) >= MIN_CHAPTERS:
        by_gap = sorted(
            range(1, len(subs)),
            key=lambda i: subs[i].start - subs[i - 1].end,
            reverse=True,
        )
        for c in by_gap:
            if len(filtered) >= MIN_CHAPTERS:
                break
            if c in filtered:
                continue
            if all(abs(subs[c].start - subs[f].start) >= MIN_CHAPTER_SEC for f in filtered):
                filtered.append(c)
        filtered.sort()
    if len(filtered) < MIN_CHAPTERS and len(subs) >= MIN_CHAPTERS:
        # content shorter than 3 x MIN_CHAPTER_SEC: relax the duration rule,
        # 3 chapters beats YouTube's 10 s guideline for very short videos
        for c in by_gap:
            if len(filtered) >= MIN_CHAPTERS:
                break
            if c not in filtered:
                filtered.append(c)
        filtered.sort()
    return filtered


def build_chapters(subs: list[Subtitle]) -> list[Chapter]:
    bounds = _boundaries(subs)
    chapters = []
    for k, b in enumerate(bounds):
        start = 0.0 if k == 0 else subs[b].start  # first chapter must be 00:00
        chapters.append(Chapter(start=start, title=_make_title(subs[b].text)))
    return chapters


def format_chapters(chapters: list[Chapter]) -> str:
    return "\n".join(f"{seconds_to_youtube(c.start)} {c.title}" for c in chapters) + "\n"
