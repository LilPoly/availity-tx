import json

from availity_tx.enums.transaction_type import TransactionType
from availity_tx.schemas.api_response import ApiResponse
from availity_tx.schemas.eligibility_request import EligibilityRequest
from availity_tx.schemas.eligibility_summary import EligibilitySummary
from availity_tx.schemas.endpoint import Endpoint
from availity_tx.services.base_transaction_service import BaseTransactionService
from availity_tx.utils.dict_lookup import first_item


class EligibilityService(BaseTransactionService[EligibilityRequest, EligibilitySummary]):
    transaction_type = TransactionType.ELIGIBILITY

    def _send(self, request: EligibilityRequest, endpoint: Endpoint) -> ApiResponse:
        response = super()._send(request, endpoint)
        if response.status_code not in {200, 202}:
            return response

        try:
            body = json.loads(response.body)
        except ValueError:
            return response
        if not isinstance(body, dict):
            return response

        coverage = first_item(body, "coverages") or body
        coverage_id = coverage.get("id") or body.get("id")
        status_code = coverage.get("statusCode")
        if status_code is None:
            status_code = body.get("statusCode")
        is_pending = status_code is not None and str(status_code) in {"0", "R1"}
        has_plans = bool(coverage.get("plansArray") or coverage.get("plans"))
        if not coverage_id or (has_plans and not is_pending):
            return response

        return self._poll(str(coverage_id), scenario_id=endpoint.scenario_id)

    def _build_payload(self, request: EligibilityRequest) -> dict[str, str]:
        member = request.member
        data = {
            "payerId": member.payer_id,
            "providerNpi": member.provider_npi,
            "memberId": member.member_id,
            "patientFirstName": member.first_name,
            "patientLastName": member.last_name,
            "patientBirthDate": member.birth_date.isoformat(),
            "subscriberRelationship": request.subscriber_relationship_code,
            "serviceType[]": request.service_type,
            "asOfDate": request.as_of_date.isoformat(),
        }
        optional = {
            "providerLastName": member.provider_last_name,
            "providerUserId": member.provider_user_id,
            "patientGender": member.patient_gender,
            "patientState": member.patient_state,
            "submitterId": request.submitter_id,
            "requestedPatientSearchOption": request.requested_patient_search_option,
        }
        data.update({key: value for key, value in optional.items() if value})
        return data
