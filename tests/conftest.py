import pytest
from cryptography.fernet import Fernet

from availity_tx.core.fernet_cipher import FernetCipher
from availity_tx.repositories.transaction_repository import TransactionRepository
from availity_tx.schemas.eligibility_request import EligibilityRequest
from availity_tx.schemas.endpoint import Endpoint
from availity_tx.utils.phi_masker import PhiMasker

MEMBER = {
    "first_name": "Jane",
    "last_name": "Testperson",
    "member_id": "MEM123456",
    "birth_date": "1980-02-03",
    "payer_id": "PAYER1",
    "provider_npi": "1234567893",
}


@pytest.fixture
def member_payload() -> dict:
    return dict(MEMBER)


@pytest.fixture
def eligibility_request() -> EligibilityRequest:
    return EligibilityRequest(member=MEMBER)


@pytest.fixture
def endpoint() -> Endpoint:
    return Endpoint(path="/test", scenario_id="scenario-1")


@pytest.fixture
def masker() -> PhiMasker:
    return PhiMasker()


@pytest.fixture
def db_path(tmp_path) -> str:
    return str(tmp_path / "test.db")


@pytest.fixture
def repository(db_path) -> TransactionRepository:
    return TransactionRepository(db_path, FernetCipher(Fernet.generate_key().decode()))
