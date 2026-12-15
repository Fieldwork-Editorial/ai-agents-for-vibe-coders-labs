"""Listings 4.1 and 4.2: Typed execution plan and dynamic replanning loop."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PlanStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step_id: str
    goal: str
    tool_name: Literal[
        "get_order", "check_inventory",
        "update_order_size", "issue_refund",
    ]
    depends_on: list[str] = Field(default_factory=list)
    requires_read_first: bool


class ExecutionPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    steps: list[PlanStep]


READ_IDS = {"order", "stock"}
WRITE_TOOLS = {"update_order_size", "issue_refund"}


def make_plan():
    return ExecutionPlan(steps=[
        PlanStep(
            step_id="order", goal="Check order and tent",
            tool_name="get_order", requires_read_first=False,
        ),
        PlanStep(
            step_id="stock", goal="Check rain jacket size L",
            tool_name="check_inventory",
            requires_read_first=False,
        ),
        PlanStep(
            step_id="exchange", goal="Set jacket to size L",
            tool_name="update_order_size",
            depends_on=["order", "stock"],
            requires_read_first=True,
        ),
        PlanStep(
            step_id="refund", goal="Refund tent line",
            tool_name="issue_refund",
            depends_on=["order", "stock"],
            requires_read_first=True,
        ),
    ])


def find_blocks(observed):
    blocked = {}
    if "order" in observed:
        order = observed["order"]
        if not order["tent_refundable"]:
            blocked["refund"] = "Clearance tent is final sale"
        if order["status"] != "processing":
            blocked["exchange"] = "Order can no longer be edited"
    stock = observed.get("stock")
    if stock is not None and stock["available"] == 0:
        blocked.setdefault("exchange", "Size L is out of stock")
    return blocked


def replan(pending, blocked):
    return ExecutionPlan(steps=[
        step for step in pending if step.step_id not in blocked
    ])


def run_planned_agent(call_tool):
    pending = make_plan().steps.copy()
    observed, changed, declined = {}, {}, {}
    while pending:
        step = pending.pop(0)
        is_write = step.tool_name in WRITE_TOOLS
        if step.requires_read_first != is_write:
            raise ValueError("Tool and read requirement disagree")
        if not set(step.depends_on) <= observed.keys():
            raise ValueError("A required observation is missing")
        if is_write and not READ_IDS <= observed.keys():
            raise ValueError("Writes require both reads")

        result = call_tool(step.tool_name)
        observed[step.step_id] = result
        if is_write:
            changed[step.step_id] = result
            continue

        reasons = find_blocks(observed)
        blocked = {
            item.step_id: reasons[item.step_id]
            for item in pending if item.step_id in reasons
        }
        if blocked:
            revised = replan(pending, blocked)
            if len(revised.steps) >= len(pending):
                raise RuntimeError("Replan did not remove work")
            pending = revised.steps
            declined.update(blocked)

    receipt = None
    if changed:
        receipt = call_tool(
            "send_receipt", changed=changed, declined=declined
        )
    return changed, declined, receipt


def demo_tool(name, **receipt_fields):
    print(name)
    if name == "send_receipt":
        print(receipt_fields)
        return {"receipt_id": "RC-4821", "status": "queued"}
    replies = {
        "get_order": {
            "status": "processing", "tent_refundable": False,
        },
        "check_inventory": {"available": 6},
        "update_order_size": {"jacket_size": "L"},
        "issue_refund": {
            "refund_id": "RF-DEMO", "status": "posted",
        },
    }
    return replies[name]


if __name__ == "__main__":
    print(run_planned_agent(demo_tool))
