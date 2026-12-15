"""Chapter 9 offline demo: ExecutionBudget stop conditions and HITL ApprovalGate."""

import sqlite3

try:
    from ch09.relay_guards import ApprovalGate, ExecutionBudget
except ImportError:
    from relay_guards import ApprovalGate, ExecutionBudget


def main() -> None:
    print("=== Chapter 9: Guarding Execution, Stop Conditions, and HITL ===")

    budget = ExecutionBudget(max_steps=5, max_tokens=2000, repeated_call_limit=2)
    assert budget.start_turn(400) is None
    budget.record_usage(350)
    print("First identical tool call:", budget.before_tool("get_order", {"order_id": 4821}))
    print("Second identical tool call:", budget.before_tool("get_order", {"order_id": 4821}))
    stop = budget.before_tool("get_order", {"order_id": 4821})
    print("Third identical tool call stopped:", stop)

    with sqlite3.connect(":memory:") as db:
        gate = ApprovalGate(db)
        checkpoint = {"order_id": 4821, "amount_cents": 32_000}
        state = gate.propose("refund-4821-a", checkpoint)
        print("High-value refund proposed state:", state)

        decided = gate.decide("refund-4821-a", manager_id="mgr-09", approved=True)
        print("Manager approval recorded:", decided)

        final_state, loaded, receipt = gate.resume(
            "refund-4821-a",
            lambda data, action_id: f"RCPT-{data['order_id']}-{action_id}",
        )
        print("Resumed state:", final_state, "| Receipt:", receipt)


if __name__ == "__main__":
    main()
