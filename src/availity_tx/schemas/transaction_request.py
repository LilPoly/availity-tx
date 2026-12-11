from pydantic import BaseModel

from availity_tx.schemas.member import Member


class TransactionRequest(BaseModel):
    member: Member
