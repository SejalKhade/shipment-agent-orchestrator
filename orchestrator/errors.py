class TransientError(Exception):
    """A failure worth retrying (carrier did not answer, timeout, API blip)."""

class PermanentError(Exception):
    """A failure retrying cannot fix (every carrier declined). Goes to a human."""

class Crash(BaseException):
    """Simulated process death. BaseException so no retry logic can swallow it."""
