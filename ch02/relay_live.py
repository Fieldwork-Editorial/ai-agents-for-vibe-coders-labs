"""Listing 2.4: Optional live-LLM update loop using the OpenAI Responses API."""

from openai import OpenAI

try:
    from ch02.relay_contracts import run_update_order, update_order_tool
except ImportError:
    from relay_contracts import run_update_order, update_order_tool


def run_live_update(client: OpenAI, model: str) -> str:
    history = [{"role": "user", "content": "Set #4821 to L."}]
    for _ in range(3):
        response = client.responses.create(
            model=model, input=history, tools=[update_order_tool],
            parallel_tool_calls=False,
        )
        if response.status != "completed":
            return "Model response incomplete. Check the order."
        history.extend(response.output)
        calls = [item for item in response.output
                 if item.type == "function_call"]
        if not calls:
            return response.output_text or "No reply from model."
        call = calls[0]
        if call.name != "update_order":
            raise ValueError(f"Unexpected tool: {call.name}")
        history.append(dict(
            type="function_call_output", call_id=call.call_id,
            output=run_update_order(call.arguments),
        ))
    return "Step limit reached. Check the order."
