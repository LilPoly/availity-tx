import sqlite3
from datetime import UTC, datetime

from availity_tx.enums.transaction_type import TransactionType
from availity_tx.schemas.transaction_record import TransactionRecord


def test_phi_is_encrypted_at_rest_and_roundtrips(repository, db_path):
    record = TransactionRecord(
        transaction_type=TransactionType.ELIGIBILITY,
        created_at=datetime.now(UTC),
        run_by="tester",
        http_status=200,
        success=True,
        patient_name="Jane Testperson",
        member_id="MEM123456",
        raw_response='{"subscriber": "Jane Testperson"}',
    )
    record_id = repository.save(record)

    row = sqlite3.connect(db_path).execute("SELECT * FROM transactions").fetchone()
    stored = " ".join(str(value) for value in row)
    assert "Jane" not in stored and "MEM123456" not in stored
    assert "tester" in stored

    loaded = repository.get(record_id)
    assert (loaded.patient_name, loaded.member_id) == ("Jane Testperson", "MEM123456")
    assert loaded.raw_response == record.raw_response
