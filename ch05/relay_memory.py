"""Listings 5.1 and 5.2: Pinned working state and scoped SQLite customer memory."""

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import sqlite3


@dataclass
class WorkingState:
    order_id: int | None = None
    plan_step: str | None = None
    plan_status: str = "new"


def build_turn_context(
    state: WorkingState,
    messages: list[dict[str, str]],
    limit: int = 4,
) -> dict:
    if limit < 1:
        raise ValueError("Keep at least one recent message.")
    return {
        "working_state": asdict(state),
        "recent_messages": messages[-limit:],
    }


PREFERENCE_TTL = {
    "sms_opt_out": None,
    "brief_updates": timedelta(days=30),
}


class CustomerMemoryStore:
    def __init__(self, db: sqlite3.Connection):
        self.db = db
        with self.db:
            self.db.execute("""
                CREATE TABLE IF NOT EXISTS preferences (
                    customer_id TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value INTEGER NOT NULL,
                    updated_at TEXT NOT NULL,
                    expires_at TEXT,
                    PRIMARY KEY (customer_id, key),
                    CHECK (value IN (0, 1))
                )
            """)

    def save_preference(
        self, customer_id: str, key: str, value: bool,
        *, verified_at: datetime,
    ) -> None:
        if not customer_id or key not in PREFERENCE_TTL:
            raise ValueError("Customer and allowed key required.")
        if type(value) is not bool:
            raise ValueError("Preference must be a Boolean.")
        if verified_at.utcoffset() is None:
            raise ValueError("Verification time needs a timezone")

        verified_at = verified_at.astimezone(timezone.utc)
        updated_at = verified_at.isoformat(
            timespec="microseconds"
        )
        ttl = PREFERENCE_TTL[key]
        expires_at = None
        if ttl is not None:
            expires_at = (verified_at + ttl).isoformat(
                timespec="microseconds"
            )
        record = (customer_id, key, value, updated_at, expires_at)
        with self.db:
            self.db.execute("""
                INSERT INTO preferences (
                    customer_id, key, value, updated_at,
                    expires_at
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (customer_id, key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at,
                    expires_at = excluded.expires_at
                WHERE excluded.updated_at > preferences.updated_at
            """, record)

    def get_profile(self, customer_id: str) -> dict:
        if not customer_id:
            raise ValueError("Customer required.")
        now = datetime.now(timezone.utc).isoformat(
            timespec="microseconds"
        )
        rows = self.db.execute("""
            SELECT key, value, updated_at FROM preferences
            WHERE customer_id = ?
              AND (expires_at IS NULL OR expires_at > ?)
        """, (customer_id, now))
        return {
            key: {"value": bool(value), "updated_at": updated_at}
            for key, value, updated_at in rows
            if key in PREFERENCE_TTL
        }


def confirmation_channel(
    profile: dict, *, sms_allowed: bool, email_allowed: bool,
) -> str:
    sms_opt_out = profile.get("sms_opt_out", {}).get("value")
    if sms_opt_out is False and sms_allowed is True:
        return "sms"
    return "email" if email_allowed is True else "chat"
