"""Chapter 4 offline demo: clearance-tent replan and stockout retest."""

try:
    from ch04.relay_plan import demo_tool, run_planned_agent
except ImportError:
    from relay_plan import demo_tool, run_planned_agent


def stockout_tool(name, **receipt_fields):
    if name == "check_inventory":
        return {"available": 0}
    if name == "get_order":
        return {"status": "processing", "tent_refundable": False}
    return demo_tool(name, **receipt_fields)


def main() -> None:
    print("=== Chapter 4: Planning Before Acting ===")
    print("-- Scenario 1: Clearance tent blocked, jacket exchange proceeds --")
    changed, declined, receipt = run_planned_agent(demo_tool)
    print("Changed:", changed)
    print("Declined:", declined)
    print("Receipt:", receipt)

    print("-- Scenario 2: Clearance tent + size L stockout (no writes) --")
    changed2, declined2, receipt2 = run_planned_agent(stockout_tool)
    print("Changed:", changed2)
    print("Declined:", declined2)
    print("Receipt:", receipt2)


if __name__ == "__main__":
    main()
