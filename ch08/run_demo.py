"""Chapter 8 offline demo: VIP escalation fan-out/join and evaluator-optimizer loop."""

try:
    from ch08.relay_multi_agent import (
        EmailDraft,
        RefundQuote,
        WarehouseFacts,
        WorkerBrief,
        WorkerReport,
        draft_with_evaluator,
        handle_vip_escalation,
    )
except ImportError:
    from relay_multi_agent import (
        EmailDraft,
        RefundQuote,
        WarehouseFacts,
        WorkerBrief,
        WorkerReport,
        draft_with_evaluator,
        handle_vip_escalation,
    )


def warehouse_worker(brief: WorkerBrief) -> WorkerReport:
    return WorkerReport(
        brief=brief,
        source_ref="warehouse-log#901",
        findings=WarehouseFacts(
            tear_confirmed=True,
            exchange_status="Size L replacement ships tomorrow via priority air",
        ),
    )


def billing_worker(brief: WorkerBrief) -> WorkerReport:
    return WorkerReport(
        brief=brief,
        source_ref="billing-quote#412",
        findings=RefundQuote(tent_cents=12000, shipping_cents=1500),
    )


def demo_generate(expected_warranty, expected_refund, previous_draft, feedback):
    if previous_draft is None:
        return EmailDraft(
            apology="Sorry about the torn SKU-TENT-01 in WH-BIN-4.",
            warranty="Covered under standard warranty.",
            refund=expected_refund,
        )
    return EmailDraft(
        apology="We are sincerely sorry your expedition tent arrived damaged.",
        warranty=expected_warranty,
        refund=expected_refund,
    )


def demo_review_tone(apology: str) -> str | None:
    if "WH-BIN" in apology or "SKU-" in apology:
        return "Remove internal warehouse codes from the apology."
    return None


def main() -> None:
    print("=== Chapter 8: Multi-Agent Systems ===")
    facts = handle_vip_escalation(
        case_id="VIP-77",
        order_id="#4821",
        tent_id="TENT-01",
        jacket_id="JKT-L",
        warranty_line=(
            "Warranty Section 4.2: Factory seam tears qualify for partial refund."
        ),
        warehouse_worker=warehouse_worker,
        billing_worker=billing_worker,
    )
    email = draft_with_evaluator(facts, demo_generate, demo_review_tone)
    print("Approved escalation email:\n")
    print(email)


if __name__ == "__main__":
    main()
