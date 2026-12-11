import re
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar

from availity_tx.core.constants import DATE, REDACTED


class PhiMasker:
    """Masks PHI in text: values registered for the current request plus any date-like string."""

    def __init__(self) -> None:
        self._values: ContextVar[frozenset[str]] = ContextVar("phi_values", default=frozenset())

    @contextmanager
    def protect(self, *values: str) -> Generator[None, None, None]:
        token = self._values.set(self._values.get() | {v for v in values if v})
        try:
            yield
        finally:
            self._values.reset(token)

    def mask(self, text: str) -> str:
        for value in sorted(self._values.get(), key=len, reverse=True):
            text = re.sub(re.escape(value), REDACTED, text, flags=re.IGNORECASE)
        return DATE.sub(REDACTED, text)
