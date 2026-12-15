"""Chapter 10 offline demo: freight browser agent and desktop action policy gate."""

try:
    from ch10.relay_browser_computer import (
        BrowserAction,
        ComputerAction,
        Rect,
        ScreenState,
        gate_computer_action,
        run_freight_browser_agent,
    )
except ImportError:
    from relay_browser_computer import (
        BrowserAction,
        ComputerAction,
        Rect,
        ScreenState,
        gate_computer_action,
        run_freight_browser_agent,
    )


def main() -> None:
    print("=== Chapter 10: Beyond APIs - Browser Agents and Computer Use ===")

    state = {"filled": False, "searched": False}

    def read_view():
        scan = (
            {"tracking": "FRT-4821", "status": "held at depot"}
            if state["searched"]
            else None
        )
        return {
            "view_id": "v1" if not state["filled"] else "v2",
            "url": "https://freight.test/tracking",
            "scan": scan,
            "controls": [
                {"ref_id": "e1", "role": "textbox", "name": "Tracking number"},
                {"ref_id": "e2", "role": "button", "name": "Search"},
                {"ref_id": "e3", "role": "button", "name": "Submit Freight Claim"},
            ],
        }

    def pick_action(_controls, _review_claim):
        if not state["filled"]:
            return BrowserAction(kind="fill", ref_id="e1")
        return BrowserAction(kind="click", ref_id="e2")

    def apply(_view_id, _node, kind, value):
        if kind == "fill" and value == "FRT-4821":
            state["filled"] = True
            return True
        if kind == "click":
            state["searched"] = True
            return True
        return False

    outcome, scan = run_freight_browser_agent(
        "FRT-4821", read_view, pick_action, apply
    )
    print("Browser outcome:", outcome, "| Scan:", scan)

    screen = ScreenState(
        frame_id="frame-10",
        familiar=True,
        app_region=Rect(0, 0, 800, 600),
        safe_clicks=(Rect(100, 100, 220, 140),),
        destructive_labels={"Delete Shipment": Rect(400, 300, 540, 340)},
        tracking_focused=True,
    )
    safe_decision = gate_computer_action(
        ComputerAction(kind="click", frame_id="frame-10", x=150, y=120),
        screen,
        "FRT-4821",
    )
    destructive_decision = gate_computer_action(
        ComputerAction(kind="click", frame_id="frame-10", x=405, y=310),
        screen,
        "FRT-4821",
    )
    print("Safe desktop click:", safe_decision)
    print("Destructive desktop click:", destructive_decision)


if __name__ == "__main__":
    main()
