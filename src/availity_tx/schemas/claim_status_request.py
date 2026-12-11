from datetime import date
from decimal import Decimal

from pydantic import Field

from availity_tx.schemas.transaction_request import TransactionRequest


class ClaimStatusRequest(TransactionRequest):
    claim_amount: Decimal = Field(gt=0)
    service_start_date: date
    service_end_date: date
    claim_number: str | None = None
    submitter_id: str | None = None
    submitter_last_name: str | None = None
    patient_gender_code: str | None = None
    patient_subscriber_relationship_code: str | None = None
    facility_type_code: str | None = None
    frequency_type_code: str | None = None
