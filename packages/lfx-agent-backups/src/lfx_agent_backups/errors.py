"""Errors for the agent backup tool."""


class BackupError(Exception):
    """The backup cannot continue."""

    def __init__(self, message: str, *, code: int = 2) -> None:
        super().__init__(message)
        self.code = code
