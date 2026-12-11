import re


MOCK_SCENARIO_HEADER = "X-Api-Mock-Scenario-ID"
MOCK_RESPONSE_HEADER = "X-Api-Mock-Response"
ACTIVE_STATUS_CODE = "1"  # X12 EB01: active coverage
STDLIB_LOGGERS = ("uvicorn", "uvicorn.error", "uvicorn.access")
REDACTED = "[REDACTED]"
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b")
