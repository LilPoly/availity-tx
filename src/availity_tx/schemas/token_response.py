from pydantic import BaseModel


class TokenResponse(BaseModel):
    access_token: str
    expires_in: int = 300  # Availity tokens live five minutes
