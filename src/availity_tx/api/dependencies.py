from functools import lru_cache

import httpx

from availity_tx.clients.availity_client import AvailityClient
from availity_tx.clients.token_provider import TokenProvider
from availity_tx.core.cipher import Cipher
from availity_tx.core.config import Settings
from availity_tx.core.fernet_cipher import FernetCipher
from availity_tx.parsers.claim_status_parser import ClaimStatusParser
from availity_tx.parsers.eligibility_parser import EligibilityParser
from availity_tx.repositories.transaction_repository import TransactionRepository
from availity_tx.schemas.endpoint import Endpoint
from availity_tx.services.claim_status_service import ClaimStatusService
from availity_tx.services.eligibility_service import EligibilityService
from availity_tx.utils.phi_masker import PhiMasker


@lru_cache
def get_settings() -> Settings:
    return Settings()


@lru_cache
def get_phi_masker() -> PhiMasker:
    return PhiMasker()


@lru_cache
def get_cipher() -> Cipher:
    return FernetCipher(get_settings().encryption_key.get_secret_value())


@lru_cache
def get_http_client() -> httpx.Client:
    settings = get_settings()
    return httpx.Client(base_url=settings.availity_base_url, timeout=settings.request_timeout_seconds)


@lru_cache
def get_repository() -> TransactionRepository:
    return TransactionRepository(get_settings().db_path, get_cipher())


@lru_cache
def get_availity_client() -> AvailityClient:
    settings = get_settings()
    tokens = TokenProvider(
        get_http_client(),
        settings.token_path,
        settings.availity_client_id.get_secret_value(),
        settings.availity_client_secret.get_secret_value(),
        settings.availity_scope,
    )
    return AvailityClient(get_http_client(), tokens)


@lru_cache
def get_eligibility_service() -> EligibilityService:
    settings = get_settings()
    return EligibilityService(
        client=get_availity_client(),
        parser=EligibilityParser(),
        repository=get_repository(),
        endpoint=Endpoint(path=settings.eligibility_path, scenario_id=settings.eligibility_scenario_id),
        run_by=settings.run_by,
        masker=get_phi_masker(),
        poll_attempts=settings.poll_attempts,
        poll_delay_seconds=settings.poll_delay_seconds,
    )


@lru_cache
def get_claim_status_service() -> ClaimStatusService:
    settings = get_settings()
    return ClaimStatusService(
        client=get_availity_client(),
        parser=ClaimStatusParser(),
        repository=get_repository(),
        endpoint=Endpoint(
            path=settings.claim_status_path,
            scenario_id=settings.claim_status_scenario_id,
            method_override="GET",
            query_params=True,
        ),
        run_by=settings.run_by,
        masker=get_phi_masker(),
        poll_attempts=settings.poll_attempts,
        poll_delay_seconds=settings.poll_delay_seconds,
    )
