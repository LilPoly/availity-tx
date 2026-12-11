from typing import Any

from availity_tx.core.exceptions import ResponseFormatError
from availity_tx.parsers.base_parser import BaseResponseParser
from availity_tx.schemas.claim_status_summary import ClaimStatusSummary
from availity_tx.utils.dict_lookup import first_item, first_value


class ClaimStatusParser(BaseResponseParser[ClaimStatusSummary]):
    def _to_summary(self, body: dict[str, Any]) -> ClaimStatusSummary:
        claim = first_item(body, "claimStatuses")
        detail = first_item(claim, "statusDetails")
        status = first_value((detail,), "status")
        top_status = first_value((body, claim), "status")
        top_status_code = first_value((body, claim), "statusCode")
        top_status_text = str(top_status or "")
        top_status_code_text = str(top_status_code or "")

        if (
            top_status_code_text in {"0", "R1"}
            or top_status_text.lower() in {"in progress", "retrying"}
            or (body.get("claimStatuses") == [] and not top_status_text)
        ):
            state = "in_progress"
        else:
            state = "complete"

        if not status and not top_status_text and state != "in_progress":
            raise ResponseFormatError("Claim status is missing in the response")

        return ClaimStatusSummary(
            status=str(status) if status is not None else None,
            top_status=top_status_text or None,
            top_status_code=top_status_code_text or None,
            state=state,
            status_code=str(detail.get("statusCode")) if detail.get("statusCode") is not None else None,
            category=str(detail.get("category")) if detail.get("category") is not None else None,
            category_code=str(detail.get("categoryCode")) if detail.get("categoryCode") is not None else None,
            claim_amount=str(detail.get("claimAmount")) if detail.get("claimAmount") is not None else None,
            payment_amount=str(detail.get("paymentAmount")) if detail.get("paymentAmount") is not None else None,
        )
