"""Chapter 1 offline demo: open-order update and shipped-order block."""

try:
    from ch01.relay import ORDERS, REQUEST, run_relay_agent
except ImportError:
    from relay import ORDERS, REQUEST, run_relay_agent


def main() -> None:
    print("=== Chapter 1: Inside the Agent Loop ===")

    ORDERS[4821] = {"status": "open", "size": "M"}
    reply = run_relay_agent(REQUEST)
    print("Open order reply:", reply)
    print("Stored size:", ORDERS[4821]["size"])

    ORDERS[4821] = {"status": "shipped", "size": "M"}
    blocked_reply = run_relay_agent(REQUEST)
    print("Shipped order reply:", blocked_reply)
    print("Stored size after shipped retest:", ORDERS[4821]["size"])


if __name__ == "__main__":
    main()
