from pydantic import BaseModel, ConfigDict


class ApiResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    status_code: int
    body: str
    mock_response: bool = False
