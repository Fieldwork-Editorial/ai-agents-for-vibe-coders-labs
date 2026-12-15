"""Chapter 2 demo: strict tool validation, structured decision, and optional live mode."""

import json
import os
import sys
from types import SimpleNamespace

try:
    from ch02.relay_contracts import (
        orders,
        run_update_order,
        update_order_tool,
        write_order_decision,
    )
    from ch02.relay_live import run_live_update
except ImportError:
    from relay_contracts import (
        orders,
        run_update_order,
        update_order_tool,
        write_order_decision,
    )
    from relay_live import run_live_update


class OfflineResponsesClient:
    """Deterministic fake OpenAI client for offline structured-output demos."""

    def __init__(self) -> None:
        self.responses = self

    def create(self, *, model: str, instructions: str, input: str, text: dict):
        receipt = json.loads(input)
        if receipt.get("ok") is True:
            payload = {
                "status": "updated",
                "action_taken": "updated_size",
                "customer_reply": (
                    f"Order #{receipt['order_id']} is updated to size "
                    f"{receipt['size']}."
                ),
            }
        else:
            payload = {
                "status": "needs_follow_up",
                "action_taken": "none",
                "customer_reply": (
                    "I could not update that order yet. Please verify "
                    "the order number and size."
                ),
            }
        return SimpleNamespace(
            status="completed",
            output_text=json.dumps(payload),
            output=[
                SimpleNamespace(
                    type="message",
                    content=[SimpleNamespace(type="output_text")],
                )
            ],
        )


def main() -> None:
    print("=== Chapter 2: Tool Calling, Schemas, and Structured Outputs ===")
    print("Tool schema strict flag:", update_order_tool["strict"])
    print("Schema properties:", list(update_order_tool["parameters"]["properties"]))

    orders[4821] = "M"

    bad_payload = '{"order": "#4821", "new_size": "Large"}'
    bad_result = run_update_order(bad_payload)
    print("Invalid args result:", bad_result)

    good_payload = '{"order_id": 4821, "size": "L"}'
    good_result = run_update_order(good_payload)
    print("Valid args result:", good_result)

    client = OfflineResponsesClient()
    decision = write_order_decision(client, "offline-demo", good_result)
    print("Structured decision:", decision.model_dump() if decision else None)

    if "--live" in sys.argv:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            print("Set OPENAI_API_KEY in your environment to run --live.")
            return
        from openai import OpenAI

        orders[4821] = "M"
        live_client = OpenAI(api_key=api_key)
        model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
        print("Live reply:", run_live_update(live_client, model))


if __name__ == "__main__":
    main()
