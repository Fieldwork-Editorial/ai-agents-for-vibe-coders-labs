"""Chapter 6 offline demo: payload projection, observation masking, and budget audit."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

try:
    from ch06.relay_context import (
        audit_token_budget,
        compact_tool_observations,
        project_order_payload,
    )
except ImportError:
    from relay_context import (
        audit_token_budget,
        compact_tool_observations,
        project_order_payload,
    )


def main() -> None:
    print("=== Chapter 6: Context Engineering for Agents ===")

    raw_order = {
        "order_id": 4821,
        "line_item_id": "TENT-01",
        "delivered_on": "2026-03-01",
        "clearance": True,
        "return_status": "ineligible",
        "warehouse_events": ["scan-" + str(i) for i in range(50)],
    }

    with TemporaryDirectory() as tmp:
        projected = project_order_payload(raw_order, Path(tmp))
        print("Projected facts:", projected["facts"])
        print("Scratchpad artifact:", projected["artifact"])

        observations = [
            {
                "turn": 1,
                "facts": projected["facts"],
                "artifact": projected["artifact"],
                "raw_payload": raw_order,
                "pinned": False,
            },
            {
                "turn": 4,
                "facts": {"available": 6},
                "artifact": "stock-latest.json",
                "raw_payload": {"sku": "JKT-L", "available": 6},
                "pinned": False,
            },
        ]
        compacted = compact_tool_observations(observations, current_turn=5)
        print("Turn-1 raw_payload masked:", "raw_payload" not in compacted[0])
        print("Turn-4 raw_payload kept:", "raw_payload" in compacted[1])

        sections = {
            "system": "You are Relay, Northstar's order support assistant.",
            "observations": json.dumps(compacted),
        }
        budget = audit_token_budget(
            sections, lambda text: max(1, len(text) // 4), input_ceiling=4000
        )
        print("Token budget audit:", budget)


if __name__ == "__main__":
    main()
