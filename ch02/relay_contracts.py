"""Listings 2.1, 2.2, and 2.3: Strict tool contracts and structured outputs."""

import json
from typing import Literal

from openai import OpenAI
from pydantic import BaseModel, ConfigDict, Field, ValidationError


class UpdateOrderInput(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    order_id: int = Field(
        ge=1,
        description="Positive order ID, e.g. 4821.",
    )
    size: Literal["XS", "S", "M", "L", "XL"] = Field(
        description="Target jacket size code, e.g. L for large.",
    )


schema = UpdateOrderInput.model_json_schema()
# Keep range validation in Pydantic for model compatibility.
schema["properties"]["order_id"].pop("minimum", None)

update_order_tool = {
    "type": "function",
    "name": "update_order",
    "description": "Change jacket size on an existing order.",
    "strict": True,
    "parameters": schema,
}


orders = {4821: "M"}


def update_order(order_id: int, size: str) -> dict:
    if order_id not in orders:
        return {"ok": False, "error": "order_not_found"}
    orders[order_id] = size
    return {"ok": True, "order_id": order_id, "size": size}


def run_update_order(raw_arguments: str) -> str:
    try:
        args = UpdateOrderInput.model_validate_json(raw_arguments)
    except ValidationError as exc:
        problems = []
        for issue in exc.errors(include_input=False):
            path = ".".join(map(str, issue["loc"]))
            path = path or "arguments"
            problems.append(f"{path}: {issue['msg']}")
        return json.dumps({
            "ok": False,
            "error": "invalid_arguments",
            "details": problems,
            "hint": "Use a positive integer ID and a size code.",
        })

    result = update_order(order_id=args.order_id, size=args.size)
    return json.dumps(result)


class OrderSupportDecision(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    status: Literal["updated", "needs_follow_up"]
    action_taken: Literal["updated_size", "none"]
    customer_reply: str


def write_order_decision(
    client: OpenAI, model: str, tool_result: str
) -> OrderSupportDecision | None:
    try:
        receipt = json.loads(tool_result)
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(receipt, dict):
        return None
    ok = receipt.get("ok")
    if not isinstance(ok, bool):
        return None
    expected = ("needs_follow_up", "none")
    if ok:
        if type(receipt.get("order_id")) is not int:
            return None
        if not isinstance(receipt.get("size"), str):
            return None
        expected = ("updated", "updated_size")

    response = client.responses.create(
        model=model,
        instructions=(
            "Write a short customer reply from the receipt. "
            "If ok is true, use updated and updated_size, with "
            "the receipt's order ID and size in the reply. "
            "Otherwise use needs_follow_up and none. "
            "Keep diagnostics internal."
        ),
        input=tool_result,
        text={"format": {
            "type": "json_schema",
            "name": "order_support_decision",
            "strict": True,
            "schema": OrderSupportDecision.model_json_schema(),
        }},
    )
    if response.status != "completed" or not response.output_text:
        return None
    for item in response.output:
        if item.type == "message":
            has_refusal = any(
                part.type == "refusal" for part in item.content
            )
            if has_refusal:
                return None

    try:
        decision = OrderSupportDecision.model_validate_json(
            response.output_text
        )
    except ValidationError:
        return None
    if (decision.status, decision.action_taken) != expected:
        return None
    return decision
