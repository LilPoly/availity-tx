# availity-tx

## Overview

`availity-tx` is a FastAPI demo that sends Availity sandbox eligibility inquiries (270/271) and claim-status inquiries (276/277). It stores each transaction handled by a service in a local SQLite database. Fernet encrypts the saved patient name, member ID, and raw upstream response. The API response contains a transaction result and parsed summary, not the raw response or patient identity.

Project layout:

- [`src/availity_tx/api`](src/availity_tx/api): FastAPI routes and dependency construction.
- [`src/availity_tx/clients`](src/availity_tx/clients): Availity HTTP client and OAuth token provider.
- [`src/availity_tx/services`](src/availity_tx/services): transaction submission, bounded polling, and persistence flow.
- [`src/availity_tx/parsers`](src/availity_tx/parsers): mapping Availity responses to summaries.
- [`src/availity_tx/repositories`](src/availity_tx/repositories): SQLite transaction storage.
- [`src/availity_tx/core`](src/availity_tx/core): settings, encryption, exceptions, and logging.
- [`tests`](tests): unit tests using fake clients and synthetic values; tests do not call Availity.

This is a sandbox demonstration, not a HIPAA-compliant production system.

## Install and run

Python 3.11 or newer is required. Dependencies and development tools are declared in [`pyproject.toml`](pyproject.toml).

```shell
python -m venv .venv
```

Activate the environment in PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

On macOS or Linux:

```shell
source .venv/bin/activate
```

Install the project and its test/lint tools, then copy the example environment file:

```shell
python -m pip install -e ".[dev]"
```

```powershell
Copy-Item .env.example .env
```

```shell
cp .env.example .env
```

Generate a Fernet key and put the output in `.env` as `ENCRYPTION_KEY`:

```shell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Set the Availity app credentials in `.env`, then run:

```shell
uvicorn availity_tx.main:create_app --factory
```

The API documentation is available at <http://127.0.0.1:8000/docs>.

Run tests and lint the application and test packages:

```shell
pytest
ruff check src tests
```

The variables present in [`.env.example`](.env.example) are:

| Variable | Required | Description |
|---|---:|---|
| `AVAILITY_CLIENT_ID` | Yes | Availity app client ID. |
| `AVAILITY_CLIENT_SECRET` | Yes | Availity app client secret. |
| `ENCRYPTION_KEY` | Yes | Fernet key used to encrypt selected database fields. Generate with the command above. |
| `RUN_BY` | No | Audit identity saved with a transaction; defaults to the current OS username if omitted. |
| `ELIGIBILITY_SCENARIO_ID` | No | Default Coverages mock scenario ID; empty means no scenario header by default. |
| `CLAIM_STATUS_SCENARIO_ID` | No | Default Claim Status mock scenario ID; empty means no scenario header by default. |
| `ALLOW_SCENARIO_OVERRIDE` | No | Allows the per-request `scenario_id` query parameter; defaults to `true`. |
| `POLL_ATTEMPTS` | No | Maximum number of GET-by-ID calls per resource; defaults to `5` and must be at least `1`. |
| `POLL_DELAY_SECONDS` | No | Delay between pending GET attempts; defaults to `2` seconds. |

Other settings, including the Availity base URL, SQLite path, request timeout, token path, and OAuth scope, have defaults in `src/availity_tx/core/config.py`. The default OAuth scope is `hipaa`.

## Usage

The free-tier sandbox expects the documented sample request, so use these values unchanged, including the 2015 dates.

### Eligibility (270/271)

```shell
curl --request POST 'http://127.0.0.1:8000/eligibility?scenario_id=Coverages-Complete-i' \
  --header 'Content-Type: application/json' \
  --data-raw '{
    "member": {
      "first_name": "PATIENTFIRSTNAME",
      "last_name": "PATIENTLASTNAME",
      "member_id": "ABC123456789",
      "birth_date": "1999-09-09",
      "payer_id": "BCBSF",
      "provider_npi": "1234567893",
      "provider_last_name": "PROVIDERLASTNAME"
    },
    "service_type": "30",
    "subscriber_relationship_code": "18"
  }'
```

### Claim Status (276/277)

```shell
curl --request POST 'http://127.0.0.1:8000/claim-status' \
  --header 'Content-Type: application/json' \
  --data-raw '{
    "member": {
      "first_name": "PATIENTFIRSTNAME",
      "last_name": "PATIENTLASTNAME",
      "member_id": "ABC123456789",
      "birth_date": "1999-09-09",
      "payer_id": "BCBSF",
      "provider_npi": "1234567893",
      "provider_last_name": "PROVIDERLASTNAME"
    },
    "claim_amount": "12345678.90",
    "service_start_date": "2015-05-15",
    "service_end_date": "2015-05-19",
    "claim_number": "CL4IM2TATUSNUM8ER",
    "submitter_id": "SUBMITTERID",
    "submitter_last_name": "SUBMITTERLASTNAME",
    "patient_gender_code": "M",
    "patient_subscriber_relationship_code": "01",
    "facility_type_code": "12",
    "frequency_type_code": "1"
  }'
```

An example response shape (illustrative, with no patient information):

```json
{
  "record_id": 1,
  "transaction_type": "eligibility_270_271",
  "success": true,
  "http_status": 200,
  "error": null,
  "summary": {
    "payer": "Example payer",
    "active": true,
    "state": "complete",
    "plan_begin": null,
    "plan_end": null
  }
}
```

Both routes accept an optional `?scenario_id=<id>`. A provided value overrides the configured scenario for that request only; otherwise the matching environment default is used. Query overrides must contain 1–64 letters, digits, dots, underscores, or hyphens. When `ALLOW_SCENARIO_OVERRIDE=false`, a supplied override returns 403. This is sandbox-only functionality and must be disabled in production. The effective scenario ID is sent with the initial POST and follow-up GET requests.

For a valid transaction request that reaches the service, the record is saved whether processing succeeds or fails. The local API returns 502 when the saved transaction has `success=false`; validation failures (422) and disabled overrides (403) happen before transaction execution and are not saved. If polling occurs, the response field `http_status` is from the response ultimately parsed (often the last GET), while the logs record each POST and GET status.

## How it works

1. A shared `TokenProvider` obtains an OAuth2 client-credentials token. It caches the token in memory and refreshes it when it is within 30 seconds of expiry. The implementation is in [`clients/token_provider.py`](src/availity_tx/clients/token_provider.py); [`test_token_is_reused_until_expiry`](tests/test_token_provider.py) covers reuse and refresh after expiry.
2. The service submits the inquiry. Eligibility fields are form-encoded; Claim Status is sent as a POST with `X-HTTP-Method-Override: GET` and its request fields in the URL query string.
3. If the POST response has a resource ID and is missing details or is pending, the service fetches the resource by ID. While the response is HTTP 200/202 and its status code is `0` or `R1`, polling repeats up to `POLL_ATTEMPTS` total GET calls, with `POLL_DELAY_SECONDS` between pending attempts.
4. The parser builds a summary and the repository saves the result. A still-pending result after the final GET is retained as `state="in_progress"` and `success=true`; polling does not continue indefinitely.

## Sandbox scenarios used

Tested live against the Availity sandbox on 2026-12-10 with the documented sample request. Unit tests use fakes and do not call Availity. “Availity HTTP” is the upstream response; the local endpoint returns HTTP 502 for a failed transaction.

Unit tests cover eligibility payer-error parsing, persistence of an HTTP 400 failure, pending response parsing, and bounded polling that completes or remains pending.

| Coverages scenario | Availity HTTP | Local endpoint HTTP | Transaction result |
|---|---:|---:|---|
| `Coverages-Complete-i` | 200 | 200 | `success=true`, `state=complete`, active coverage and payer name returned; this response had no plan dates. |
| `Coverages-PayerError1-i` | 200 | 502 | Payer error; `state=error`, `success=false`; payer name is included as returned. Saved as a failed transaction. |
| `Coverages-PayerError2-i` | 200 | 502 | Payer error; `state=error`, `success=false`; payer name is included as returned. Saved as a failed transaction. |
| `Coverages-InProgress-i` | 202 | 200 | Remained pending through all 5 GET attempts; `state=in_progress`, `success=true`. |
| `Coverages-Retrying-i` | 200 | 200 | Response remained pending through all 5 GET attempts; `state=in_progress`, `success=true`. |
| `Coverages-RequestError1-i` | 400 | 502 | Saved as failed with `success=false`. |
| `Coverages-RequestError2-i` | 400 | 502 | Saved as failed with `success=false`. |

The polling loop repeats only when a GET returns HTTP 200/202 and its resource (or root response) has `statusCode` `0` or `R1`. Free-text such as `"status": "In Progress"` without one of those status codes does not keep polling. The five-attempt `Retrying` result therefore requires a pending status code in the polled responses.

Claim Status was tested live with the default scenario only. The upstream response was HTTP 200 with top-level status code `4` (`Complete`); the payer's claim status was `Business Application Currently Not Available`. The transaction is technically successful (`success=true`, `state=complete`), but that payer status is not an approval. No alternate Claim Status scenarios were found in the documentation reviewed, and none were tried.

## Understanding results

- `success` is the transaction's technical outcome, not a guarantee of payer approval. A parsed eligibility payer error (`state=error`) is saved with `success=false`. HTTP, parsing, and unexpected service failures are also saved as failed.
- Pending results are not treated as technical failures. After polling is exhausted, a parsed pending result is saved with `success=true` and `state=in_progress`.
- A result still pending after the last polling attempt is not a technical failure; the payer has not answered yet. `success` therefore remains true, and callers must check `summary.state`: `in_progress` means the result is not final.
- `summary.status` is the Claim Status payer's status detail. For example, `Business Application Currently Not Available` can be returned with top-level status `Complete`; that means processing completed, not that the claim was approved. Eligibility summaries instead contain `payer`, `active`, and plan-date fields.
- `state` is `complete`, `in_progress`, or, for mapped eligibility payer errors, `error`. Claim Status parsing maps pending responses to `in_progress`; it does not map that payer phrase to `error`.
- Eligibility plan dates are populated only when the response contains date fields. The Complete scenario returned none; some other responses returned only a start date. Date strings are passed through as supplied by the API, without conversion.

## HIPAA notes: implemented safeguards

- Fernet encrypts the member's full name, member ID, and complete raw upstream response before they are stored in SQLite. The key is supplied through `ENCRYPTION_KEY`.
- Loguru messages pass through `PhiMasker`, which masks the request member's first name, last name, member ID, and date-like strings. The configured sink uses `diagnose=False` to avoid traceback variable values. The `httpx` and `httpcore` loggers are set to WARNING; routine lower-level URL logging is suppressed, but warning/error logs are not disabled.
- Claim Status request fields, including patient data, are placed in the URL query string as required by the API. Review reverse-proxy and gateway configuration so those URLs are not recorded with PHI.
- The 422 handler drops the submitted `input` field and returns validation `loc`, `type`, and `msg` fields. Tests for invalid-date and invalid-scenario requests check that sample patient values are not echoed. Handled upstream and unexpected send/parse failures use messages that omit exception text and patient values.
- Credentials and the encryption key are read from the environment; `.env.example` contains placeholders, and [`.gitignore`](.gitignore) excludes `.env` and `*.db`.
- Every saved transaction, including failed ones, has `run_by` and a UTC `created_at` value. This is a write audit record, not an audit of who later reads PHI.

The safeguards above do not make this application HIPAA compliant. A production system would need signed BAAs with Availity and hosting providers; a KMS/HSM with key rotation instead of an environment-stored key; an encrypted, access-controlled managed database with protected backups; TLS, API authentication/authorization and role-based access; and tamper-evident audit logging for reads as well as writes. It would also need minimum-necessary access, retention/deletion rules, monitoring and incident response, staff training, risk assessment, and scenario overrides disabled.

## Not finished / limitations

- The live scenario outcomes above were tested on 2026-12-10. Unit tests use fakes and do not call Availity. Timeout and HTTP 5xx failures are covered by unit tests but were not triggered live.
- Polling is bounded to 5 GET attempts by default. A result still pending is saved as `success=true` and `state=in_progress`; there is no background job or indefinite polling.
- The Claim Status scenarios other than the default were not tried. Claim Status PHI travels in the URL query string.
- Storage is one local SQLite `transactions` table created with `CREATE TABLE IF NOT EXISTS`; there are no schema migrations. The HTTP API has no endpoint to read saved records, though repository access is available to local Python code.
- The API has no authentication, authorization, or rate limiting. Token refresh is automatic, but a failed token request is not retried within that request.
