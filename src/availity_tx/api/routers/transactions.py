from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from availity_tx.api.dependencies import (
    get_claim_status_service,
    get_eligibility_service,
    get_settings,
)
from availity_tx.core.config import Settings
from availity_tx.schemas.claim_status_request import ClaimStatusRequest
from availity_tx.schemas.eligibility_request import EligibilityRequest
from availity_tx.schemas.transaction_response import TransactionResponse
from availity_tx.services.claim_status_service import ClaimStatusService
from availity_tx.services.eligibility_service import EligibilityService

router = APIRouter(tags=["transactions"])


def _with_upstream_status(result: TransactionResponse, response: Response) -> TransactionResponse:
    if not result.success:
        response.status_code = status.HTTP_502_BAD_GATEWAY
    return result


def _validate_scenario_override(scenario_id: str | None, settings: Settings) -> None:
    if scenario_id is not None and not settings.allow_scenario_override:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Scenario overrides are disabled",
        )


@router.post("/eligibility", response_model=TransactionResponse)
def check_eligibility(
    request: EligibilityRequest,
    response: Response,
    service: Annotated[EligibilityService, Depends(get_eligibility_service)],
    settings: Annotated[Settings, Depends(get_settings)],
    scenario_id: Annotated[str | None, Query(pattern=r"^[A-Za-z0-9._-]{1,64}$")] = None,
) -> TransactionResponse:
    _validate_scenario_override(scenario_id, settings)
    return _with_upstream_status(service.execute(request, scenario_id=scenario_id), response)


@router.post("/claim-status", response_model=TransactionResponse)
def check_claim_status(
    request: ClaimStatusRequest,
    response: Response,
    service: Annotated[ClaimStatusService, Depends(get_claim_status_service)],
    settings: Annotated[Settings, Depends(get_settings)],
    scenario_id: Annotated[str | None, Query(pattern=r"^[A-Za-z0-9._-]{1,64}$")] = None,
) -> TransactionResponse:
    _validate_scenario_override(scenario_id, settings)
    return _with_upstream_status(service.execute(request, scenario_id=scenario_id), response)
