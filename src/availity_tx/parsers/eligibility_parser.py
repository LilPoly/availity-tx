from typing import Any

from availity_tx.parsers.base_parser import BaseResponseParser
from availity_tx.schemas.eligibility_summary import EligibilitySummary
from availity_tx.utils.dict_lookup import first_item, first_value
from availity_tx.core.constants import ACTIVE_STATUS_CODE


class EligibilityParser(BaseResponseParser[EligibilitySummary]):
    def _to_summary(self, body: dict[str, Any]) -> EligibilitySummary:
        coverage = first_item(body, "coverages") or body
        plan = (
            first_item(coverage, "plansArray")
            or first_item(coverage, "plans")
            or first_item(body, "plansArray")
            or first_item(body, "plans")
        )
        dated_sources = (plan, coverage.get("planInformation") or {}, coverage, body)
        plan_payer = plan.get("payer") or {}
        coverage_payer = coverage.get("payer") or {}
        payer = first_value((plan_payer, coverage_payer, body.get("payer") or {}), "name")
        status = str(plan.get("status") or "")
        top_status_code = str(body.get("statusCode") or "")

        if top_status_code in {"6", "7", "13", "14", "15", "18", "19"}:
            state = "error"
        elif top_status_code in {"0", "R1"} or (body.get("statusCode") is None and not plan):
            state = "in_progress"
        else:
            state = "complete"

        active: bool | None
        if not plan or (plan.get("statusCode") is None and not status):
            active = None
        else:
            active = str(plan.get("statusCode")) == ACTIVE_STATUS_CODE or status.lower().startswith("active")

        return EligibilitySummary(
            payer=payer or "unknown",
            active=active,
            state=state,
            plan_begin=first_value(
                dated_sources,
                "eligibilityStartDate",
                "planStartDate",
                "coverageStartDate",
                "planBeginDate",
            ),
            plan_end=first_value(
                dated_sources,
                "eligibilityEndDate",
                "planEndDate",
                "coverageEndDate",
            ),
        )
