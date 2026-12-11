import sqlite3
from contextlib import closing
from datetime import datetime

from availity_tx.core.cipher import Cipher
from availity_tx.enums.transaction_type import TransactionType
from availity_tx.schemas.transaction_record import TransactionRecord

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_type TEXT NOT NULL,
    created_at TEXT NOT NULL,
    run_by TEXT NOT NULL,
    http_status INTEGER,
    success INTEGER NOT NULL,
    error TEXT,
    patient_name_enc TEXT NOT NULL,
    member_id_enc TEXT NOT NULL,
    raw_response_enc TEXT NOT NULL
)
"""

_INSERT = """
INSERT INTO transactions (transaction_type, created_at, run_by, http_status, success, error,
                          patient_name_enc, member_id_enc, raw_response_enc)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""


class TransactionRepository:
    """SQLite storage. PHI columns are encrypted before they reach the disk."""

    def __init__(self, db_path: str, cipher: Cipher) -> None:
        self._db_path = db_path
        self._cipher = cipher
        with closing(self._connect()) as conn, conn:
            conn.execute(_CREATE_TABLE)

    def save(self, record: TransactionRecord) -> int:
        params = (
            record.transaction_type.value,
            record.created_at.isoformat(),
            record.run_by,
            record.http_status,
            int(record.success),
            record.error,
            self._cipher.encrypt(record.patient_name),
            self._cipher.encrypt(record.member_id),
            self._cipher.encrypt(record.raw_response),
        )
        with closing(self._connect()) as conn, conn:
            return conn.execute(_INSERT, params).lastrowid

    def get(self, record_id: int) -> TransactionRecord:
        with closing(self._connect()) as conn:
            row = conn.execute("SELECT * FROM transactions WHERE id = ?", (record_id,)).fetchone()
        if row is None:
            raise KeyError(record_id)
        return TransactionRecord(
            id=row["id"],
            transaction_type=TransactionType(row["transaction_type"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            run_by=row["run_by"],
            http_status=row["http_status"],
            success=bool(row["success"]),
            error=row["error"],
            patient_name=self._cipher.decrypt(row["patient_name_enc"]),
            member_id=self._cipher.decrypt(row["member_id_enc"]),
            raw_response=self._cipher.decrypt(row["raw_response_enc"]),
        )

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn
