"""Keep failure locations in Home Assistant logs without exposing exception messages."""


def safe_traceback(error: Exception) -> RuntimeError:
    """Preserve stack frames but exclude original arguments, notes and chained exceptions."""
    return RuntimeError(type(error).__name__).with_traceback(error.__traceback__)
