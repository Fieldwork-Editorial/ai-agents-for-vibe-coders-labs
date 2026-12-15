"""Listings 6.1 and 6.2: Payload projection, observation masking, and token audit."""

from collections.abc import Callable
import json
from pathlib import Path
from uuid import uuid4

RETURN_FIELDS = (
    "order_id",
    "line_item_id",
    "delivered_on",
    "clearance",
    "return_status",
)


def project_order_payload(
    order: dict, scratchpad: Path
) -> dict:
    facts = {key: order[key] for key in RETURN_FIELDS}
    snapshot = json.dumps(
        order, ensure_ascii=False, allow_nan=False
    )
    scratchpad.mkdir(parents=True, exist_ok=True)
    handle = f"order-{uuid4().hex}.json"
    destination = scratchpad / handle
    destination.write_text(snapshot, encoding="utf-8")
    return {"facts": facts, "artifact": handle}


def compact_tool_observations(
    observations: list[dict], current_turn: int
) -> list[dict]:
    visible = []
    for observation in observations:
        view = observation.copy()
        age = current_turn - view["turn"]
        recoverable = view.get("facts") and view.get("artifact")
        if age > 2 and recoverable and not view.get("pinned"):
            view.pop("raw_payload", None)
        visible.append(view)
    return visible


def audit_token_budget(
    sections: dict[str, str],
    count_tokens: Callable[[str], int],
    input_ceiling: int,
) -> dict:
    counts = {
        name: count_tokens(text)
        for name, text in sections.items()
    }
    total = sum(counts.values())
    return {
        "by_section": counts,
        "estimated_input": total,
        "remaining": input_ceiling - total,
    }
