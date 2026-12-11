from pydantic import BaseModel, ConfigDict


class Endpoint(BaseModel):
    model_config = ConfigDict(frozen=True)

    path: str
    scenario_id: str | None = None
    method_override: str | None = None
    query_params: bool = False
