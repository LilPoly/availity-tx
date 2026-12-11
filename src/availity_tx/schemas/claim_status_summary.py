from pydantic import BaseModel


class ClaimStatusSummary(BaseModel):
    status: str | None = None
    top_status: str | None = None
    top_status_code: str | None = None
    state: str = "complete"
    status_code: str | None = None
    category: str | None = None
    category_code: str | None = None
    claim_amount: str | None = None
    payment_amount: str | None = None
