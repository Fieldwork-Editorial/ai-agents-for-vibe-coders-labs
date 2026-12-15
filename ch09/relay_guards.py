"""Listings 9.1 and 9.2: ExecutionBudget stop conditions and SQLite ApprovalGate."""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
import json
import sqlite3
from time import monotonic


@dataclass(frozen=True)
class StopReason:
    code: str
    steps: int
    tokens_used: int


@dataclass
class ExecutionBudget:
    max_steps: int = 8
    max_tokens: int = 6000
    max_seconds: float = 10.0
    repeated_call_limit: int = 2
    steps: int = field(init=False, default=0)
    tokens_used: int = field(init=False, default=0)
    started_at: float = field(
        init=False, default_factory=monotonic
    )
    calls: Counter = field(init=False, default_factory=Counter)

    def remaining_seconds(self) -> float:
        elapsed = monotonic() - self.started_at
        return max(0.0, self.max_seconds - elapsed)

    def stop(self, code: str) -> StopReason:
        return StopReason(code, self.steps, self.tokens_used)

    def start_turn(
        self, reserved_tokens: int
    ) -> StopReason | None:
        if reserved_tokens <= 0:
            raise ValueError("Reserve a positive token allowance")
        if self.remaining_seconds() == 0:
            return self.stop("wall_clock_limit")
        if self.steps >= self.max_steps:
            return self.stop("step_limit")
        if self.tokens_used + reserved_tokens > self.max_tokens:
            return self.stop("token_limit")
        self.steps += 1
        return None

    def record_usage(self, actual_tokens: int) -> None:
        self.tokens_used += actual_tokens

    def before_tool(
        self, name: str, arguments: dict
    ) -> StopReason | None:
        if self.remaining_seconds() == 0:
            return self.stop("wall_clock_limit")
        if self.tokens_used >= self.max_tokens:
            return self.stop("token_limit")
        payload = json.dumps(arguments, sort_keys=True)
        call_key = (name, payload)
        if self.calls[call_key] >= self.repeated_call_limit:
            return self.stop("repeated_tool_call")
        self.calls[call_key] += 1
        return None


class ApprovalGate:
    REFUND_LIMIT_CENTS = 25_000

    def __init__(self, db: sqlite3.Connection):
        self.db = db
        with self.db:
            self.db.execute("""
                CREATE TABLE IF NOT EXISTS refund_checkpoints (
                    action_id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    state TEXT NOT NULL,
                    manager_id TEXT,
                    receipt TEXT
                )
            """)

    def propose(self, action_id: str, checkpoint: dict) -> str:
        cents = checkpoint["amount_cents"]
        if type(cents) is not int or cents <= 0:
            raise ValueError("Use a positive integer USD amount")
        state = "ready"
        if cents > self.REFUND_LIMIT_CENTS:
            state = "pending"
        payload = json.dumps(checkpoint, sort_keys=True)
        with self.db:
            self.db.execute("""
                INSERT INTO refund_checkpoints
                    (action_id, payload, state) VALUES (?, ?, ?)
                ON CONFLICT(action_id) DO NOTHING
            """, (action_id, payload, state))
        saved, state, _ = self.load(action_id)
        if saved != payload:
            raise ValueError("Changed proposal needs a new ID")
        return state

    def decide(
        self, action_id: str, manager_id: str, approved: bool
    ) -> bool:
        # Call from the authenticated manager endpoint.
        if type(approved) is not bool or not manager_id:
            raise ValueError("Expected manager ID and decision")
        state = "approved" if approved else "rejected"
        with self.db:
            changed = self.db.execute("""
                UPDATE refund_checkpoints
                SET state=?, manager_id=?
                WHERE action_id=? AND state='pending'
            """, (state, manager_id, action_id))
        return changed.rowcount == 1

    def load(self, action_id: str) -> tuple[str, str, str | None]:
        row = self.db.execute("""
            SELECT payload, state, receipt FROM refund_checkpoints
            WHERE action_id=?
        """, (action_id,)).fetchone()
        if row is None:
            raise KeyError(action_id)
        return row

    def resume(
        self, action_id: str,
        issue_once: Callable[[dict, str], str],
    ) -> tuple[str, dict, str | None]:
        payload, state, receipt = self.load(action_id)
        checkpoint = json.loads(payload)
        if state in {"ready", "approved"}:
            receipt = issue_once(checkpoint, action_id)
            if not receipt:
                raise ValueError("Expected a confirmed receipt")
            with self.db:
                self.db.execute("""
                    UPDATE refund_checkpoints
                    SET state='completed', receipt=?
                    WHERE action_id=?
                """, (receipt, action_id))
            state = "completed"
        return state, checkpoint, receipt
