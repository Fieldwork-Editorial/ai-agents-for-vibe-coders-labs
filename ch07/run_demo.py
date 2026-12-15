"""Chapter 7 offline demo: tracking chain ID gate and confidence-threshold router."""

import re

try:
    from ch07.relay_workflows import dispatch_request, run_tracking_chain
except ImportError:
    from relay_workflows import dispatch_request, run_tracking_chain


def fake_extract(message: str) -> str | None:
    match = re.search(r"#[0-9]{4}", message)
    return match.group(0) if match else None


def fake_carrier(order_id: str) -> str | None:
    return {"#4821": "in transit"}.get(order_id)


def fake_format(order_id: str, status: str) -> str:
    return f"Order {order_id} is currently {status}."


def main() -> None:
    print("=== Chapter 7: Deterministic Workflows, Chaining, and Routing ===")

    tracking_handler = lambda msg: run_tracking_chain(
        msg, fake_extract, fake_carrier, fake_format
    )
    policy_handler = lambda msg: "Policy: Clearance items are final sale."
    agent_handler = lambda msg: f"Escalated to Relay agent loop: {msg}"
    fallback_handler = lambda msg: (
        "Do you want a tracking update, the return rules, or help with something else?"
    )

    msg1 = "Where is my package for #4821?"
    reply1 = dispatch_request(
        msg1,
        lambda _m: {"intent": "tracking", "confidence": 0.96},
        tracking_handler,
        policy_handler,
        agent_handler,
        fallback_handler,
    )
    print("Tracking route:", reply1)

    msg2 = "Check #4821 and #1910 please."
    reply2 = tracking_handler(msg2)
    print("Multiple IDs gate:", reply2)

    msg3 = "Can I return it if tracking says delivered?"
    reply3 = dispatch_request(
        msg3,
        lambda _m: {"intent": "tracking", "confidence": 0.62},
        tracking_handler,
        policy_handler,
        agent_handler,
        fallback_handler,
    )
    print("Low-confidence fallback:", reply3)


if __name__ == "__main__":
    main()
