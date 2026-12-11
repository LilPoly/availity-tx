from pydantic import BaseModel

from availity_tx.enums.transaction_type import TransactionType
from availity_tx.schemas.claim_status_summary import ClaimStatusSummary
from availity_tx.schemas.eligibility_summary import EligibilitySummary


class TransactionResponse(BaseModel):
    """What the API returns to its caller. Contains no PHI."""

    record_id: int
    transaction_type: TransactionType
    success: bool
    http_status: int | None
    error: str | None = None
    summary: EligibilitySummary | ClaimStatusSummary | None = None
