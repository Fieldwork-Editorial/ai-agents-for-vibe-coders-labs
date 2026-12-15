"""Listings 10.1 and 10.2: Freight browser agent and desktop action policy gate."""

from dataclasses import dataclass
from typing import Literal

PORTAL_PAGES = frozenset({
    "https://freight.test/tracking",
    "https://freight.test/claims/review",
})


@dataclass(frozen=True)
class BrowserAction:
    kind: str
    ref_id: str


def run_freight_browser_agent(
    tracking, read_view, pick_action, apply,
    *, review_claim=False, max_steps=6,
):
    if type(max_steps) is not int or max_steps < 0:
        raise ValueError("max_steps must be a nonnegative int")
    for step in range(max_steps + 1):
        view = read_view()
        if view["url"] not in PORTAL_PAGES:
            return "url_blocked", None

        scan = view["scan"]
        if scan is not None and scan["tracking"] != tracking:
            return "shipment_mismatch", None
        if scan is not None and not review_claim:
            return "scan_verified", scan
        if step == max_steps:
            return "step_budget", scan

        controls = view["controls"][:16]
        action = pick_action(controls, review_claim)
        node = next(
            (row for row in controls
             if row["ref_id"] == action.ref_id),
            None,
        )
        if node is None:
            return "unknown_ref", scan

        target = (action.kind, node["role"], node["name"])
        if target in {
            ("click", "button", "Submit Freight Claim"),
            ("click", "button", "Delete Shipment"),
        }:
            return "human_review", scan
        if target == ("fill", "textbox", "Tracking number"):
            value = tracking
        elif target == ("click", "button", "Search"):
            value = None
        else:
            return "action_blocked", scan

        if not apply(view["view_id"], node, action.kind, value):
            return "action_unverified", scan


@dataclass(frozen=True)
class ComputerAction:
    kind: Literal["click", "type_text", "screenshot", "wait"]
    frame_id: str = ""
    x: int | None = None
    y: int | None = None
    text: str = ""
    seconds: int = 1


@dataclass(frozen=True)
class Rect:
    left: int
    top: int
    right: int
    bottom: int

    def contains(self, x, y, margin=0):
        return (
            self.left - margin <= x < self.right + margin
            and self.top - margin <= y < self.bottom + margin
        )


@dataclass(frozen=True)
class ScreenState:
    frame_id: str
    familiar: bool
    app_region: Rect
    safe_clicks: tuple[Rect, ...]
    destructive_labels: dict[str, Rect]
    tracking_focused: bool


def gate_computer_action(action, screen, approved_tracking):
    if action.kind == "screenshot":
        return "allow", "observe sandbox"
    if action.kind == "wait" and action.seconds in (1, 2):
        return "allow", "bounded wait"
    if not screen.familiar or action.frame_id != screen.frame_id:
        return "human_review", "unknown or stale screen"

    if action.kind == "click":
        x, y = action.x, action.y
        if type(x) is not int or type(y) is not int:
            return "human_review", "invalid coordinates"
        if not screen.app_region.contains(x, y):
            return "human_review", "outside application region"
        for label, bounds in screen.destructive_labels.items():
            if bounds.contains(x, y, margin=12):
                return "human_review", label
        if any(box.contains(x, y) for box in screen.safe_clicks):
            return "allow", "known desktop control"
    if action.kind == "type_text" and screen.tracking_focused:
        if action.text == approved_tracking:
            return "allow", "approved tracking value"
    return "human_review", "input outside task policy"
