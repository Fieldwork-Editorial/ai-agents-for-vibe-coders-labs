"""Chapter 5 offline demo: pinned working state and scoped SQLite preferences."""

from datetime import datetime, timezone
import sqlite3

try:
    from ch05.relay_memory import (
        CustomerMemoryStore,
        WorkingState,
        build_turn_context,
        confirmation_channel,
    )
except ImportError:
    from relay_memory import (
        CustomerMemoryStore,
        WorkingState,
        build_turn_context,
        confirmation_channel,
    )


def main() -> None:
    print("=== Chapter 5: Short-Term and Long-Term Memory ===")

    state = WorkingState(
        order_id=4821, plan_step="exchange", plan_status="in_progress"
    )
    transcript = [
        {"role": "user", "content": f"Message {i}"} for i in range(1, 7)
    ]
    ctx = build_turn_context(state, transcript, limit=2)
    print("Pinned working state:", ctx["working_state"])
    print("Recent messages kept:", len(ctx["recent_messages"]))

    with sqlite3.connect(":memory:") as db:
        store = CustomerMemoryStore(db)
        now = datetime.now(timezone.utc)
        store.save_preference("cust-42", "sms_opt_out", True, verified_at=now)
        store.save_preference("cust-42", "brief_updates", True, verified_at=now)
        profile = store.get_profile("cust-42")
        channel = confirmation_channel(
            profile, sms_allowed=True, email_allowed=True
        )
        print("Loaded profile keys:", sorted(profile.keys()))
        print("Selected confirmation channel:", channel)


if __name__ == "__main__":
    main()
