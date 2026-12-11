import json
from abc import ABC, abstractmethod
from typing import Any, Generic, TypeVar

from pydantic import BaseModel

from availity_tx.core.exceptions import ResponseFormatError

SummaryT = TypeVar("SummaryT", bound=BaseModel)


class BaseResponseParser(ABC, Generic[SummaryT]):
    def parse(self, raw: str) -> SummaryT:
        try:
            body = json.loads(raw)
        except ValueError:
            raise ResponseFormatError("Response is not valid JSON") from None
        if not isinstance(body, dict):
            raise ResponseFormatError("Response is not a JSON object")
        return self._to_summary(body)

    @abstractmethod
    def _to_summary(self, body: dict[str, Any]) -> SummaryT: ...
