"""Chapter 3 offline demo: run Relay against the local MCP Orders server."""

import asyncio

try:
    from ch03.relay_mcp import demo_action, relay
except ImportError:
    from relay_mcp import demo_action, relay


def main() -> None:
    print("=== Chapter 3: Connecting Real Systems with MCP ===")
    reply = asyncio.run(relay(demo_action))
    print("MCP Relay reply:", reply)


if __name__ == "__main__":
    main()
