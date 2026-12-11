from datetime import date

from pydantic import Field

from availity_tx.schemas.transaction_request import TransactionRequest


class EligibilityRequest(TransactionRequest):
    service_type: str = "30"  # X12 service type 30: health benefit plan coverage
    as_of_date: date = Field(default_factory=date.today)
    subscriber_relationship_code: str = "18"
    submitter_id: str | None = None
    requested_patient_search_option: str | None = None
