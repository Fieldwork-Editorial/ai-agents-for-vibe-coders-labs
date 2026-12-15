"""Offline pytest suite verifying core behavior across Chapters 1 through 11."""

import asyncio
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


# ---------------------------------------------------------------------------
# Chapter 1: Inside the Agent Loop
# ---------------------------------------------------------------------------
def test_ch01_open_and_shipped_order():
    from ch01 import relay

    relay.ORDERS[4821] = {"status": "open", "size": "M"}
    reply = relay.run_relay_agent(relay.REQUEST)
    assert reply == "All set! Updated to size L"
    assert relay.ORDERS[4821]["size"] == "L"

    relay.ORDERS[4821] = {"status": "shipped", "size": "M"}
    blocked = relay.run_relay_agent(relay.REQUEST)
    assert blocked == "This order is closed to size changes."
    assert relay.ORDERS[4821]["size"] == "M"


# ---------------------------------------------------------------------------
# Chapter 2: Tool Calling, Schemas, and Structured Outputs
# ---------------------------------------------------------------------------
def test_ch02_strict_validation_and_structured_decision():
    from ch02 import relay_contracts
    from ch02.run_demo import OfflineResponsesClient

    # Strict schema helper strips JSON Schema minimum while Pydantic enforces ge=1.
    assert "minimum" not in relay_contracts.update_order_tool["parameters"]["properties"]["order_id"]
    assert relay_contracts.update_order_tool["strict"] is True

    relay_contracts.orders[4821] = "M"

    bad = json.loads(relay_contracts.run_update_order('{"order": "#4821", "new_size": "Large"}'))
    assert bad["ok"] is False
    assert bad["error"] == "invalid_arguments"

    zero_id = json.loads(relay_contracts.run_update_order('{"order_id": 0, "size": "L"}'))
    assert zero_id["ok"] is False
    assert zero_id["error"] == "invalid_arguments"

    good_raw = relay_contracts.run_update_order('{"order_id": 4821, "size": "L"}')
    good = json.loads(good_raw)
    assert good == {"ok": True, "order_id": 4821, "size": "L"}
    assert relay_contracts.orders[4821] == "L"

    client = OfflineResponsesClient()
    decision = relay_contracts.write_order_decision(client, "offline-demo", good_raw)
    assert decision is not None
    assert decision.status == "updated"
    assert decision.action_taken == "updated_size"

    # Mismatched status/action must be rejected (returns None).
    bad_model_client = SimpleNamespace(
        responses=SimpleNamespace(
            create=lambda **_kwargs: SimpleNamespace(
                status="completed",
                output_text=json.dumps({
                    "status": "needs_follow_up",
                    "action_taken": "none",
                    "customer_reply": "Mismatch",
                }),
                output=[],
            )
        )
    )
    assert relay_contracts.write_order_decision(bad_model_client, "offline-demo", good_raw) is None


def test_ch02_live_adapter_with_fake_client():
    from ch02 import relay_contracts, relay_live

    relay_contracts.orders[4821] = "M"
    turns = iter([
        SimpleNamespace(
            status="completed",
            output_text="",
            output=[
                SimpleNamespace(
                    type="function_call",
                    name="update_order",
                    call_id="call-1",
                    arguments='{"order_id": 4821, "size": "L"}',
                )
            ],
        ),
        SimpleNamespace(
            status="completed",
            output_text="Order #4821 updated to L.",
            output=[],
        ),
    ])
    fake_client = SimpleNamespace(
        responses=SimpleNamespace(create=lambda **_kwargs: next(turns))
    )
    reply = relay_live.run_live_update(fake_client, "offline-demo")
    assert reply == "Order #4821 updated to L."
    assert relay_contracts.orders[4821] == "L"


# ---------------------------------------------------------------------------
# Chapter 3: Connecting Real Systems with MCP
# ---------------------------------------------------------------------------
def test_ch03_mcp_stdio_roundtrip():
    from ch03.relay_mcp import demo_action, relay

    reply = asyncio.run(relay(demo_action))
    assert reply == "Order #4821 jacket size: L."


# ---------------------------------------------------------------------------
# Chapter 4: Planning Before Acting
# ---------------------------------------------------------------------------
def test_ch04_dynamic_replanning():
    from ch04.relay_plan import demo_tool, run_planned_agent

    changed, declined, receipt = run_planned_agent(demo_tool)
    assert "exchange" in changed
    assert "refund" in declined
    assert receipt is not None and receipt["receipt_id"] == "RC-4821"

    def both_blocked(name, **receipt_fields):
        if name == "get_order":
            return {"status": "processing", "tent_refundable": False}
        if name == "check_inventory":
            return {"available": 0}
        raise AssertionError(f"Unexpected write tool: {name}")

    changed2, declined2, receipt2 = run_planned_agent(both_blocked)
    assert changed2 == {}
    assert set(declined2.keys()) == {"refund", "exchange"}
    assert receipt2 is None


# ---------------------------------------------------------------------------
# Chapter 5: Short-Term and Long-Term Memory
# ---------------------------------------------------------------------------
def test_ch05_working_state_and_sqlite_memory():
    from ch05.relay_memory import (
        CustomerMemoryStore,
        WorkingState,
        build_turn_context,
        confirmation_channel,
    )

    state = WorkingState(order_id=4821, plan_step="exchange", plan_status="active")
    ctx = build_turn_context(state, [{"role": "user", "content": "hi"}] * 5, limit=2)
    assert ctx["working_state"]["order_id"] == 4821
    assert len(ctx["recent_messages"]) == 2

    with sqlite3.connect(":memory:") as db:
        store = CustomerMemoryStore(db)
        now = datetime.now(timezone.utc)
        store.save_preference("cust-1", "sms_opt_out", True, verified_at=now)
        # Older timestamp must not overwrite newer value.
        store.save_preference(
            "cust-1", "sms_opt_out", False, verified_at=now - timedelta(minutes=5)
        )
        profile = store.get_profile("cust-1")
        assert profile["sms_opt_out"]["value"] is True
        assert confirmation_channel(profile, sms_allowed=True, email_allowed=True) == "email"

        with pytest.raises(ValueError):
            store.save_preference("cust-1", "unlisted_key", True, verified_at=now)


# ---------------------------------------------------------------------------
# Chapter 6: Context Engineering for Agents
# ---------------------------------------------------------------------------
def test_ch06_projection_compaction_and_budget(tmp_path):
    from ch06.relay_context import (
        audit_token_budget,
        compact_tool_observations,
        project_order_payload,
    )

    order = {
        "order_id": 4821,
        "line_item_id": "TENT-01",
        "delivered_on": "2026-03-01",
        "clearance": True,
        "return_status": "ineligible",
        "extra_noise": "x" * 500,
    }
    projected = project_order_payload(order, tmp_path)
    assert (tmp_path / projected["artifact"]).exists()
    assert "extra_noise" not in projected["facts"]

    obs = [
        {
            "turn": 1,
            "facts": projected["facts"],
            "artifact": projected["artifact"],
            "raw_payload": order,
            "pinned": False,
        },
        {
            "turn": 1,
            "facts": projected["facts"],
            "artifact": projected["artifact"],
            "raw_payload": order,
            "pinned": True,
        },
    ]
    compacted = compact_tool_observations(obs, current_turn=5)
    assert "raw_payload" not in compacted[0]
    assert "raw_payload" in compacted[1]

    audit = audit_token_budget({"a": "1234", "b": "12345678"}, lambda s: len(s), 100)
    assert audit["estimated_input"] == 12
    assert audit["remaining"] == 88


# ---------------------------------------------------------------------------
# Chapter 7: Deterministic Workflows, Chaining, and Routing
# ---------------------------------------------------------------------------
def test_ch07_tracking_chain_and_intent_router():
    from ch07.relay_workflows import dispatch_request, run_tracking_chain

    calls = []

    def tracking(msg):
        return run_tracking_chain(
            msg,
            lambda _m: "#4821",
            lambda oid: (calls.append(oid), "in transit")[1],
            lambda oid, status: f"Order {oid} is {status}.",
        )

    reply = dispatch_request(
        "Where is #4821?",
        lambda _m: {"intent": "tracking", "confidence": 0.96},
        tracking,
        lambda _m: "policy",
        lambda _m: "agent",
        lambda _m: "fallback",
    )
    assert reply == "Order #4821 is in transit."
    assert calls == ["#4821"]

    # Multiple IDs must stop at the gate before carrier lookup.
    clarify = tracking("Compare #4821 and #1910")
    assert "one order number" in clarify
    assert calls == ["#4821"]

    # Low confidence routes to fallback.
    fb = dispatch_request(
        "Maybe tracking?",
        lambda _m: {"intent": "tracking", "confidence": 0.50},
        tracking,
        lambda _m: "policy",
        lambda _m: "agent",
        lambda _m: "fallback",
    )
    assert fb == "fallback"


# ---------------------------------------------------------------------------
# Chapter 8: Multi-Agent Systems
# ---------------------------------------------------------------------------
def test_ch08_vip_escalation_and_evaluator_loop():
    from ch08.relay_multi_agent import (
        EmailDraft,
        RefundQuote,
        ReviewRequired,
        WarehouseFacts,
        WorkerReport,
        draft_with_evaluator,
        handle_vip_escalation,
    )

    facts = handle_vip_escalation(
        case_id="VIP-1",
        order_id="#4821",
        tent_id="TENT-01",
        jacket_id="JKT-L",
        warranty_line="Warranty Section 4.2 applies.",
        warehouse_worker=lambda brief: WorkerReport(
            brief=brief,
            source_ref="wh-1",
            findings=WarehouseFacts(tear_confirmed=True, exchange_status="Ships Friday"),
        ),
        billing_worker=lambda brief: WorkerReport(
            brief=brief,
            source_ref="bill-1",
            findings=RefundQuote(tent_cents=10000, shipping_cents=1500),
        ),
    )

    attempts = {"n": 0}

    def generate(warranty, refund, _prev, _feedback):
        attempts["n"] += 1
        if attempts["n"] == 1:
            return EmailDraft("Bad tone WH-BIN-1", "Wrong warranty", refund)
        return EmailDraft("We are sorry for the tear.", warranty, refund)

    email = draft_with_evaluator(
        facts,
        generate,
        lambda apology: "Remove code" if "WH-BIN" in apology else None,
    )
    assert attempts["n"] == 2
    assert "$115.00" in email
    assert "Warranty Section 4.2 applies." in email

    with pytest.raises(ReviewRequired):
        draft_with_evaluator(
            facts,
            lambda _w, _r, _p, _f: EmailDraft("Bad", "Wrong", "Wrong"),
            lambda _a: "Still bad",
            max_revisions=1,
        )


# ---------------------------------------------------------------------------
# Chapter 9: Guarding Execution, Stop Conditions, and HITL
# ---------------------------------------------------------------------------
def test_ch09_execution_budget_and_approval_gate():
    from ch09.relay_guards import ApprovalGate, ExecutionBudget

    budget = ExecutionBudget(max_steps=2, max_tokens=500, repeated_call_limit=2)
    assert budget.start_turn(200) is None
    assert budget.before_tool("get_order", {"order_id": 4821}) is None
    assert budget.before_tool("get_order", {"order_id": 4821}) is None
    stop = budget.before_tool("get_order", {"order_id": 4821})
    assert stop is not None and stop.code == "repeated_tool_call"

    with sqlite3.connect(":memory:") as db:
        gate = ApprovalGate(db)
        assert gate.propose("act-1", {"order_id": 4821, "amount_cents": 30_000}) == "pending"
        assert gate.decide("act-1", "mgr-7", approved=True) is True
        state, checkpoint, receipt = gate.resume("act-1", lambda _c, aid: f"RCPT-{aid}")
        assert state == "completed"
        assert checkpoint["amount_cents"] == 30_000
        assert receipt == "RCPT-act-1"


# ---------------------------------------------------------------------------
# Chapter 10: Beyond APIs: Browser Agents and Computer Use
# ---------------------------------------------------------------------------
def test_ch10_browser_and_computer_use_gates():
    from ch10.relay_browser_computer import (
        BrowserAction,
        ComputerAction,
        Rect,
        ScreenState,
        gate_computer_action,
        run_freight_browser_agent,
    )

    state = {"filled": False, "searched": False}

    def read_view():
        return {
            "view_id": "v1",
            "url": "https://freight.test/tracking",
            "scan": {"tracking": "FRT-4821", "status": "at hub"} if state["searched"] else None,
            "controls": [
                {"ref_id": "e1", "role": "textbox", "name": "Tracking number"},
                {"ref_id": "e2", "role": "button", "name": "Search"},
                {"ref_id": "e3", "role": "button", "name": "Delete Shipment"},
            ],
        }

    def pick_action(_controls, _review):
        return BrowserAction("fill", "e1") if not state["filled"] else BrowserAction("click", "e2")

    def apply(_vid, _node, kind, _val):
        if kind == "fill":
            state["filled"] = True
        else:
            state["searched"] = True
        return True

    outcome, scan = run_freight_browser_agent("FRT-4821", read_view, pick_action, apply)
    assert outcome == "scan_verified"
    assert scan["tracking"] == "FRT-4821"

    screen = ScreenState(
        frame_id="f1",
        familiar=True,
        app_region=Rect(0, 0, 800, 600),
        safe_clicks=(Rect(10, 10, 100, 50),),
        destructive_labels={"Delete Shipment": Rect(300, 300, 420, 340)},
        tracking_focused=True,
    )
    assert gate_computer_action(
        ComputerAction(kind="click", frame_id="f1", x=50, y=30), screen, "FRT-4821"
    )[0] == "allow"
    assert gate_computer_action(
        ComputerAction(kind="click", frame_id="f1", x=305, y=310), screen, "FRT-4821"
    ) == ("human_review", "Delete Shipment")


# ---------------------------------------------------------------------------
# Chapter 11: Seeing Inside the Machine: Agent Traces
# ---------------------------------------------------------------------------
def test_ch11_trace_capture_and_regression_fixture(tmp_path):
    from ch11.relay_traces import export_fixture, find_first_bad_span, replay

    failed, failed_id = replay(tmp_path / "failed.jsonl", 4821, 4819, fixed=False)
    bad = find_first_bad_span(failed, failed_id)
    assert bad is not None
    assert bad["name"] == "billing"

    fixture_path = tmp_path / "tuesday-refund.fixture.json"
    export_fixture(failed, failed_id, fixture_path)
    case = json.loads(fixture_path.read_text(encoding="utf-8"))
    assert case["expected"]["refund_order_ids"] == [4821]

    fixed, fixed_id = replay(
        tmp_path / "fixed.jsonl",
        case["input"]["live_order_id"],
        case["input"]["last_order_id"],
        fixed=True,
    )
    assert find_first_bad_span(fixed, fixed_id) is None
