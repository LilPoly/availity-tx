class AvailityError(Exception):
    """A failure whose message is safe to show and log (never contains PHI)."""

    def __init__(self, message: str, http_status: int | None = None, body: str = "") -> None:
        super().__init__(message)
        self.http_status = http_status
        self.body = body


class ResponseFormatError(AvailityError):
    """Availity answered, but the payload is not what we expect."""
