"""Listing 3.3: Discover and dispatch Northstar Orders tools over MCP stdio."""

import asyncio
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def relay(choose_action):
    server_path = Path(__file__).with_name(
        "northstar_orders_server.py"
    )
    server = StdioServerParameters(
        command=sys.executable, args=[str(server_path)]
    )
    allowed = {"get_order", "update_order_size"}
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            page = await session.list_tools()
            tools = {t.name: t for t in page.tools
                     if t.name in allowed}
            observations = []
            for _ in range(3):
                action = await choose_action(tools, observations)
                if isinstance(action, str):
                    return action
                name, arguments = action
                if name not in tools:
                    raise ValueError(f"Tool unavailable: {name}")
                result = await session.call_tool(name, arguments)
                if (
                    result.isError
                    or result.structuredContent is None
                ):
                    raise RuntimeError(f"Order tool failed: {name}")
                observations.append(result.structuredContent)
            raise RuntimeError("Relay reached its step limit")


async def demo_action(_tools, observations):
    if not observations:
        return "get_order", {"order_id": 4821}
    order = observations[-1]
    size = order["jacket_size"]
    if order["status"] != "processing":
        return "This order can no longer be edited."
    if len(observations) == 1 and size != "L":
        return "update_order_size", {"order_id": 4821, "size": "L"}
    return f"Order #4821 jacket size: {size}."


if __name__ == "__main__":
    print(asyncio.run(relay(demo_action)))
