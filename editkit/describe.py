"""YouTube description block: chapters + title/tags placeholders."""

from __future__ import annotations

from editkit.chapters import Chapter, format_chapters

_TEMPLATE = """\
[TITLE - paste your video title here]

[SHORT DESCRIPTION - 1-2 sentences, hook first]

Chapters:
{chapters}
[LINKS - channel, socials, tools]

[TAGS - comma-separated keywords]
"""


def build_description(chapters: list[Chapter]) -> str:
    return _TEMPLATE.format(chapters=format_chapters(chapters))
