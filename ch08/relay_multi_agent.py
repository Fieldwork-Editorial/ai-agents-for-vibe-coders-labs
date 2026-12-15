"""Listings 8.1 and 8.2: VIP escalation fan-out/join and evaluator-optimizer loop."""

from collections.abc import Callable
from dataclasses import dataclass


class ReviewRequired(Exception):
    pass


@dataclass(frozen=True)
class WorkerBrief:
    case_id: str
    order_id: str
    item_ids: tuple[str, ...]
    task: str


@dataclass(frozen=True)
class WarehouseFacts:
    tear_confirmed: bool
    exchange_status: str | None


@dataclass(frozen=True)
class RefundQuote:
    tent_cents: int
    shipping_cents: int


@dataclass(frozen=True)
class WorkerReport:
    brief: WorkerBrief
    source_ref: str
    findings: WarehouseFacts | RefundQuote


@dataclass(frozen=True)
class EscalationFacts:
    warehouse: WorkerReport
    billing: WorkerReport
    exchange_status: str
    quote: RefundQuote
    warranty_line: str


Worker = Callable[[WorkerBrief], WorkerReport]


def run_subagent(
    worker: Worker, brief: WorkerBrief
) -> WorkerReport:
    # The adapter opens a fresh context from this brief.
    report = worker(brief)
    if report.brief != brief or not report.source_ref.strip():
        raise ReviewRequired("Unmatched or unsourced report")
    return report


def handle_vip_escalation(
    case_id: str,
    order_id: str,
    tent_id: str,
    jacket_id: str,
    warranty_line: str,
    warehouse_worker: Worker,
    billing_worker: Worker,
) -> EscalationFacts:
    warehouse = run_subagent(warehouse_worker, WorkerBrief(
        case_id, order_id, (tent_id, jacket_id),
        "Verify the tear and check the jacket exchange.",
    ))
    stock = warehouse.findings
    if not isinstance(stock, WarehouseFacts):
        raise ReviewRequired("Missing warehouse findings")
    status = (stock.exchange_status or "").strip()
    if not stock.tear_confirmed or not status:
        raise ReviewRequired("Unresolved damage or exchange")

    billing = run_subagent(billing_worker, WorkerBrief(
        case_id, order_id, (tent_id,),
        "Quote the confirmed tear. Itemize the USD adjustments.",
    ))
    quote = billing.findings
    if not isinstance(quote, RefundQuote):
        raise ReviewRequired("Missing billing quote")
    if min(quote.tent_cents, quote.shipping_cents) < 0:
        raise ReviewRequired("Invalid refund components")
    if not warranty_line.strip():
        raise ReviewRequired("Missing verified warranty clause")
    return EscalationFacts(
        warehouse, billing, status, quote, warranty_line,
    )


@dataclass(frozen=True)
class EmailDraft:
    apology: str
    warranty: str
    refund: str


def usd(cents: int) -> str:
    dollars, remainder = divmod(cents, 100)
    return f"${dollars:,}.{remainder:02d}"


def refund_line(quote: RefundQuote) -> str:
    tent = usd(quote.tent_cents)
    shipping = usd(quote.shipping_cents)
    total = usd(quote.tent_cents + quote.shipping_cents)
    return (
        f"Proposed partial refund: {total} "
        f"({tent} for the tent and {shipping} for shipping)."
    )


def draft_with_evaluator(
    facts: EscalationFacts,
    generate,
    review_tone,
    max_revisions: int = 2,
) -> str:
    """Revise a draft and return the email once it passes review."""
    if not 0 <= max_revisions <= 2:
        raise ValueError("Allow zero, one, or two revisions")

    expected_warranty = facts.warranty_line.strip()
    expected_refund = refund_line(facts.quote)
    draft = None
    feedback: tuple[str, ...] = ()

    for _ in range(max_revisions + 1):
        draft = generate(
            expected_warranty, expected_refund, draft, feedback
        )
        issues = []
        if draft.warranty.strip() != expected_warranty:
            issues.append("Use the approved warranty line.")
        if draft.refund.strip() != expected_refund:
            issues.append("Use the verified refund breakdown.")
        tone_issue = review_tone(draft.apology)
        if tone_issue is not None:
            issues.append(tone_issue)
        if not issues:
            return "\n\n".join((
                draft.apology.strip(),
                f"Jacket exchange: {facts.exchange_status}.",
                draft.warranty.strip(),
                draft.refund.strip(),
            ))
        feedback = tuple(issues)

    raise ReviewRequired("Draft failed the rubric", feedback)
