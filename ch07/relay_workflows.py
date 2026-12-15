"""Listings 7.1 and 7.2: Tracking chain with ID gate and validated intent router."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

ORDER_ID = r"#[0-9]{4}"
ORDER_IN_TEXT = rf"(?<![\w#-]){ORDER_ID}(?![\w#-])"


def run_tracking_chain(
    message: str,
    extract_order_id,
    fetch_carrier_status,
    format_update,
) -> str:
    """Use the supplied functions to turn a message into a reply."""
    try:
        order_id = extract_order_id(message)
    except TimeoutError:
        return "I couldn't check the order number. Please retry."

    mentioned_ids = set(re.findall(ORDER_IN_TEXT, message))
    if (
        not isinstance(order_id, str)
        or not re.fullmatch(ORDER_ID, order_id)
        or mentioned_ids != {order_id}
    ):
        return "Could you send one order number, like #4821?"

    try:
        # The adapter checks ownership before reading the carrier.
        status = fetch_carrier_status(order_id)
    except TimeoutError:
        status = None
    if not status:
        return "I couldn't get a tracking update for that order."

    try:
        reply = format_update(order_id, status).strip()
    except TimeoutError:
        reply = ""
    return reply or f"Carrier status for {order_id}: {status}."


class IntentRouter(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    intent: Literal["tracking", "policy_qa", "complex_ops"]
    confidence: float = Field(ge=0, le=1, allow_inf_nan=False)


MIN_CONFIDENCE = 0.80


def dispatch_request(
    message: str,
    classify,
    tracking_chain,
    return_policy_chain,
    relay_agent_loop,
    fallback,
) -> str:
    """Classify the message, then pass it to one reply handler."""
    try:
        decision = IntentRouter.model_validate(classify(message))
    except (ValidationError, TimeoutError):
        return fallback(message)

    if decision.confidence < MIN_CONFIDENCE:
        return fallback(message)

    if decision.intent == "tracking":
        return tracking_chain(message)
    if decision.intent == "policy_qa":
        return return_policy_chain(message)
    return relay_agent_loop(message)
