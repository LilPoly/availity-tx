from datetime import datetime

from pydantic import BaseModel, Field

from availity_tx.enums.transaction_type import TransactionType


class TransactionRecord(BaseModel):
    """A persisted transaction, successful or failed. PHI fields are encrypted by the repository."""

    id: int | None = None
    transaction_type: TransactionType
    created_at: datetime
    run_by: str
    http_status: int | None
    success: bool
    error: str | None = None
    patient_name: str = Field(repr=False)
    member_id: str = Field(repr=False)
    raw_response: str = Field(repr=False)
