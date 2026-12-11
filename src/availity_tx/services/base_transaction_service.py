import json
import time
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from typing import ClassVar, Generic, TypeVar
from urllib.parse import quote

from loguru import logger
from pydantic import BaseModel

from availity_tx.clients.availity_client import AvailityClient
from availity_tx.core.exceptions import AvailityError, ResponseFormatError
from availity_tx.enums.transaction_type import TransactionType
from availity_tx.parsers.base_parser import BaseResponseParser
from availity_tx.repositories.transaction_repository import TransactionRepository
from availity_tx.schemas.api_response import ApiResponse
from availity_tx.schemas.endpoint import Endpoint
from availity_tx.schemas.transaction_record import TransactionRecord
from availity_tx.schemas.transaction_request import TransactionRequest
from availity_tx.schemas.transaction_response import TransactionResponse
from availity_tx.utils.dict_lookup import first_item
from availity_tx.utils.phi_masker import PhiMasker

RequestT = TypeVar("RequestT", bound=TransactionRequest)
SummaryT = TypeVar("SummaryT", bound=BaseModel)


class BaseTransactionService(ABC, Generic[RequestT, SummaryT]):
    """Send a transaction, parse the answer and always persist the outcome (template method)."""

    transaction_type: ClassVar[TransactionType]

    def __init__(
        self,
        client: AvailityClient,
        parser: BaseResponseParser[SummaryT],
        repository: TransactionRepository,
        endpoint: Endpoint,
        run_by: str,
        masker: PhiMasker,
        poll_attempts: int,
        poll_delay_seconds: float,
    ) -> None:
        self._client = client
        self._parser = parser
        self._repository = repository
        self._endpoint = endpoint
        self._run_by = run_by
        self._masker = masker
        self._poll_attempts = poll_attempts
        self._poll_delay_seconds = poll_delay_seconds

    def execute(self, request: RequestT, scenario_id: str | None = None) -> TransactionResponse:
        member = request.member
        phi = (member.first_name, member.last_name, member.member_id, member.birth_date.isoformat())
        endpoint = (
            self._endpoint
            if scenario_id is None
            else self._endpoint.model_copy(update={"scenario_id": scenario_id})
        )
        with self._masker.protect(*phi):
            return self._run(request, endpoint)

    @abstractmethod
    def _build_payload(self, request: RequestT) -> dict[str, str]: ...

    def _send(self, request: RequestT, endpoint: Endpoint) -> ApiResponse:
        try:
            response = self._client.post_form(endpoint, self._build_payload(request))
        except AvailityError as exc:
            if exc.http_status is not None:
                logger.info("POST -> {}", exc.http_status)
            raise
        logger.info("POST -> {}", response.status_code)
        return response

    def _get_by_id(self, resource_id: str, scenario_id: str | None = None) -> ApiResponse:
        path = f"{self._endpoint.path.rstrip('/')}/{quote(resource_id, safe='')}"
        return self._client.get(path, scenario_id=scenario_id)

    @staticmethod
    def _is_pending(response: ApiResponse) -> bool:
        try:
            body = json.loads(response.body)
        except ValueError:
            return False
        if not isinstance(body, dict):
            return False

        resource = first_item(body, "coverages") or first_item(body, "claimStatuses") or body
        status_code = resource.get("statusCode")
        return status_code is not None and str(status_code) in {"0", "R1"}

    def _poll(
        self,
        resource_id: str,
        scenario_id: str | None = None,
        attempts: int | None = None,
        delay: float | None = None,
    ) -> ApiResponse:
        total_attempts = self._poll_attempts if attempts is None else attempts
        delay_seconds = self._poll_delay_seconds if delay is None else delay

        def get_attempt(attempt: int) -> ApiResponse:
            try:
                response = self._get_by_id(resource_id, scenario_id)
            except AvailityError as exc:
                if exc.http_status is not None:
                    logger.info("GET attempt {} -> {}", attempt, exc.http_status)
                raise
            logger.info("GET attempt {} -> {}", attempt, response.status_code)
            return response

        response = get_attempt(1)

        for attempt in range(2, total_attempts + 1):
            if response.status_code not in {200, 202} or not self._is_pending(response):
                break
            time.sleep(delay_seconds)
            response = get_attempt(attempt)

        return response

    def _run(self, request: RequestT, endpoint: Endpoint) -> TransactionResponse:
        logger.info("Sending {}", self.transaction_type)
        try:
            response = self._send(request, endpoint)
        except AvailityError as exc:
            return self._finish(request, exc.http_status, exc.body, summary=None, error=str(exc))
        except Exception as exc:  # noqa: BLE001 - unexpected failures must be persisted safely
            logger.error("Unexpected error while sending: {}", type(exc).__name__)
            return self._finish(
                request,
                None,
                "",
                summary=None,
                error="Unexpected error while sending",
            )
        try:
            summary = self._parser.parse(response.body)
        except ResponseFormatError as exc:
            return self._finish(request, response.status_code, response.body, None, str(exc))
        except Exception as exc:  # noqa: BLE001 - unexpected failures must be persisted safely
            logger.error("Unexpected error while parsing: {}", type(exc).__name__)
            return self._finish(
                request,
                response.status_code,
                response.body,
                summary=None,
                error="Unexpected error while parsing",
            )
        if getattr(summary, "state", None) == "error":
            return self._finish(request, response.status_code, response.body, summary, "Payer returned an error")
        return self._finish(request, response.status_code, response.body, summary, error=None)

    def _finish(
        self,
        request: RequestT,
        http_status: int | None,
        raw_response: str,
        summary: SummaryT | None,
        error: str | None,
    ) -> TransactionResponse:
        record_id = self._repository.save(
            TransactionRecord(
                transaction_type=self.transaction_type,
                created_at=datetime.now(UTC),
                run_by=self._run_by,
                http_status=http_status,
                success=error is None,
                error=error,
                patient_name=request.member.full_name,
                member_id=request.member.member_id,
                raw_response=raw_response,
            )
        )
        if error:
            logger.warning("{} failed: {}", self.transaction_type, error)
        logger.info("Saved {} as record {} (http_status={})", self.transaction_type, record_id, http_status)
        return TransactionResponse(
            record_id=record_id,
            transaction_type=self.transaction_type,
            success=error is None,
            http_status=http_status,
            error=error,
            summary=summary,
        )
