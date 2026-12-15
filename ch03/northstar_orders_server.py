"""Listing 3.1: Local Northstar Orders MCP server over stdio."""

from typing import Literal, TypedDict

from mcp.server.fastmcp import FastMCP
from pydantic import StrictInt

Size = Literal["S", "M", "L", "XL"]
mcp = FastMCP("Northstar Orders")


class Order(TypedDict):
    order_id: int
    status: str
    jacket_size: Size


orders: dict[int, Order] = {
    4821: {"order_id": 4821, "status": "processing",
           "jacket_size": "M"},
}


@mcp.tool()
def get_order(order_id: StrictInt) -> Order:
    """Read an order's status and jacket size."""
    if order_id not in orders:
        raise ValueError("Order not found")
    return orders[order_id].copy()


@mcp.tool()
def update_order_size(order_id: StrictInt, size: Size) -> Order:
    """Change the jacket size on a processing order."""
    order = get_order(order_id)
    if order["status"] != "processing":
        raise ValueError("Order can no longer be edited")
    orders[order_id]["jacket_size"] = size
    return get_order(order_id)


@mcp.resource("store://policies/returns")
def returns_policy() -> str:
    return "Clearance items are ineligible for refunds."


if __name__ == "__main__":
    mcp.run(transport="stdio")
