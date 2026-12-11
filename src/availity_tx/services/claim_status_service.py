import json

from availity_tx.enums.transaction_type import TransactionType
from availity_tx.schemas.api_response import ApiResponse
from availity_tx.schemas.claim_status_request import ClaimStatusRequest
from availity_tx.schemas.claim_status_summary import ClaimStatusSummary
from availity_tx.schemas.endpoint import Endpoint
from availity_tx.services.base_transaction_service import BaseTransactionService


class ClaimStatusService(BaseTransactionService[ClaimStatusRequest, ClaimStatusSummary]):
    transaction_type = TransactionType.CLAIM_STATUS

    def _send(self, request: ClaimStatusRequest, endpoint: Endpoint) -> ApiResponse:
        response = super()._send(request, endpoint)
        if response.status_code not in {200, 202}:
            return response

        try:
            body = json.loads(response.body)
        except ValueError:
            return response
        if not isinstance(body, dict):
            return response

        claims = body.get("claimStatuses")
        claim = next(
            (item for item in claims if isinstance(item, dict)),
            None,
        ) if isinstance(claims, list) else None
        if not claim:
            return response

        claim_id = claim.get("id")
        status_code = claim.get("statusCode")
        if status_code is None:
            status_code = body.get("statusCode")
        is_pending = status_code is not None and str(status_code) in {"0", "R1"}
        if not claim_id or (claim.get("statusDetails") and not is_pending):
            return response

        return self._poll(str(claim_id), scenario_id=endpoint.scenario_id)

    def _build_payload(self, request: ClaimStatusRequest) -> dict[str, str]:
        member = request.member
        data = {
            "payer.id": member.payer_id,
            "providers.npi": member.provider_npi,
            "subscriber.memberId": member.member_id,
            "subscriber.firstName": member.first_name,
            "subscriber.lastName": member.last_name,
            "patient.firstName": member.first_name,
            "patient.lastName": member.last_name,
            "patient.birthDate": member.birth_date.isoformat(),
            "claimAmount": str(request.claim_amount),
            "fromDate": request.service_start_date.isoformat(),
            "toDate": request.service_end_date.isoformat(),
        }
        if member.provider_last_name:
            data["providers.lastName"] = member.provider_last_name
        optional = {
            "claimNumber": request.claim_number,
            "submitter.id": request.submitter_id,
            "submitter.lastName": request.submitter_last_name,
            "patient.genderCode": request.patient_gender_code,
            "patient.subscriberRelationshipCode": request.patient_subscriber_relationship_code,
            "facilityTypeCode": request.facility_type_code,
            "frequencyTypeCode": request.frequency_type_code,
        }
        data.update({key: value for key, value in optional.items() if value})
        return data
