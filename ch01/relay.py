"""Listings 1.1 and 1.2: The order store, tools, and bounded ReAct loop."""

ORDERS = {4821: {"status": "open", "size": "M"}}


def get_order(order_id):
    order = ORDERS.get(order_id)
    if order is None:
        return {"ok": False, "error": "order_not_found"}
    return {
        "ok": True,
        "order_id": order_id,
        "status": order["status"],
        "size": order["size"],
    }


def update_order(order_id, size):
    order = ORDERS.get(order_id)
    if order is None:
        return {"ok": False, "error": "order_not_found"}
    if order["status"] != "open":
        return {"ok": False, "error": "order_closed"}
    order["size"] = size
    return {"ok": True, "order_id": order_id, "size": order["size"]}


REQUEST = "Check order #4821 and swap my rain jacket to size L."


def demo_model(messages):
    last = messages[-1]
    if last["role"] == "user":
        if last["content"] != REQUEST:
            return {"reply": "This demo uses one sample request."}
        return {"tool": "get_order", "args": {"order_id": 4821}}

    observed = last["result"]
    fallback = {"reply": "I couldn't confirm a jacket size change."}
    if not observed["ok"]:
        return fallback
    if last["name"] == "update_order":
        if observed["order_id"] == 4821 and observed["size"] == "L":
            return {"reply": "All set! Updated to size L"}
        return fallback
    if observed["status"] != "open":
        return {"reply": "This order is closed to size changes."}
    if observed["size"] == "L":
        return {"reply": "Your jacket is already size L."}
    return {
        "tool": "update_order",
        "args": {"order_id": observed["order_id"], "size": "L"},
    }


def run_relay_agent(request, model=demo_model, max_steps=3):
    messages = [{"role": "user", "content": request}]
    tools = {"get_order": get_order, "update_order": update_order}

    for _ in range(max_steps):
        decision = model(messages)
        if "reply" in decision:
            reply = decision["reply"]
            messages.append({"role": "assistant", "content": reply})
            return reply

        name = decision["tool"]
        args = decision["args"]
        messages.append({
            "role": "assistant", "tool": name, "args": args,
        })
        if name not in tools:
            return "I couldn't continue with the available tools."
        result = tools[name](**args)
        messages.append({
            "role": "tool", "name": name, "result": result,
        })

    return "I ran out of steps before I could report the result."


if __name__ == "__main__":
    print(run_relay_agent(REQUEST))
    print("Stored size:", ORDERS[4821]["size"])
