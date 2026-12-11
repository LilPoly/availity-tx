from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Member(BaseModel):
    """Sandbox test member. PHI fields are excluded from repr to avoid accidental leaks."""

    model_config = ConfigDict(frozen=True)

    first_name: str = Field(min_length=1, repr=False)
    last_name: str = Field(min_length=1, repr=False)
    member_id: str = Field(min_length=1, repr=False)
    birth_date: date = Field(repr=False)
    payer_id: str = Field(min_length=1)
    provider_npi: str = Field(pattern=r"^[1-4]\d{9}$")
    provider_last_name: str | None = Field(default=None, repr=False)
    provider_user_id: str | None = None
    patient_gender: Literal["F", "M", "U"] | None = Field(default=None, repr=False)
    patient_state: str | None = Field(
        default=None,
        min_length=2,
        max_length=2,
        pattern=r"^[A-Z]{2}$",
        repr=False,
    )

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"
