"""editkit: local CLI for editors. Video/audio -> SRT + Resolve marker EDL + YouTube chapters."""

__version__ = "0.1.0"


class EditkitError(Exception):
    """User-facing error. The CLI prints its message and exits with code 2."""
