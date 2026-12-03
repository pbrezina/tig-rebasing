"""Expected failures that can be explained without a traceback."""


class HistoryError(Exception):
    """The requested operation cannot safely proceed."""


class Cancelled(Exception):
    """The user cancelled without changing history."""
