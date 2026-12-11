from pydantic import BaseModel


class EligibilitySummary(BaseModel):
    payer: str
    active: bool | None
    state: str = "complete"
    plan_begin: str | None = None
    plan_end: str | None = None
