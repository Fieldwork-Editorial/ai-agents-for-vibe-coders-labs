"""Listings 11.1 and 11.2: Local JSONL trace recorder, bad-span finder, and regression fixture."""

from contextlib import contextmanager
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from uuid import uuid4

ORDER_FIELDS = (
    "live_order_id", "last_order_id",
    "order_id", "before_order_id",
)


def redact(summary):
    safe = {}
    for field in ORDER_FIELDS:
        value = summary.get(field)
        if type(value) is int and value > 0:
            safe[field] = value
    source = summary.get("source")
    if source in ("ticket", "memory"):
        safe["source"] = source
    return safe


class TraceRecorder:
    def __init__(self, path):
        self.path = Path(path)
        self.path.touch(exist_ok=False)
        self.trace_id = uuid4().hex
        self.started_ns = perf_counter_ns()

    def elapsed_ms(self):
        return (perf_counter_ns() - self.started_ns) / 1_000_000

    @contextmanager
    def span(self, kind, name, inputs, *, parent=None):
        row = {
            "trace_id": self.trace_id,
            "span_id": uuid4().hex[:16],
            "parent_span_id": parent,
            "kind": kind,
            "name": name,
            "start_ms": self.elapsed_ms(),
            "tokens": None,
            "input_summary": redact(inputs),
            "output_summary": {},
            "events": [],
            "status": "ok",
        }
        try:
            yield row
        except BaseException:
            row["status"] = "error"
            raise
        finally:
            row["duration_ms"] = (
                self.elapsed_ms() - row["start_ms"]
            )
            row["output_summary"] = redact(row["output_summary"])
            with self.path.open("a", encoding="utf-8") as log:
                log.write(json.dumps(row) + "\n")

    def order_selected(self, span, before, selected, source):
        span["events"].append({
            "name": "order_selected",
            "at_ms": self.elapsed_ms(),
            "state_diff": redact({
                "before_order_id": before,
                "order_id": selected,
                "source": source,
            }),
        })


def find_first_bad_span(spans, trace_id):
    rows = [s for s in spans if s["trace_id"] == trace_id]
    root = next(s for s in rows if s["parent_span_id"] is None)
    live = root["input_summary"]["live_order_id"]
    checks = []
    for span in rows:
        for event in span["events"]:
            if event["name"] == "order_selected":
                selected = event["state_diff"]["order_id"]
                checks.append((event["at_ms"], selected, span))
        if span["name"] == "refund_order":
            target = span["input_summary"]["order_id"]
            checks.append((span["start_ms"], target, span))
    if not checks:
        raise ValueError("Trace has no order selection or refund")
    checks.sort(key=lambda check: check[0])
    for _, order_id, span in checks:
        if order_id != live:
            return span
    return None


def export_fixture(spans, trace_id, path):
    bad = find_first_bad_span(spans, trace_id)
    if bad is None:
        raise ValueError("Expected an order mismatch")
    rows = [s for s in spans if s["trace_id"] == trace_id]
    root = next(s for s in rows if s["parent_span_id"] is None)
    memory = next(s for s in rows if s["name"] == "order_memory")
    live = root["input_summary"]["live_order_id"]
    cached = memory["output_summary"]["last_order_id"]
    attempts = sorted(rows, key=lambda s: s["start_ms"])
    fixture = {
        "case_id": "refund_prefers_live_ticket",
        "input": {"live_order_id": live, "last_order_id": cached},
        "expected": {"refund_order_ids": [live]},
        "observed_before_fix": {
            "first_bad_span": bad["name"],
            "refund_order_ids": [
                s["input_summary"]["order_id"] for s in attempts
                if s["name"] == "refund_order"
            ],
        },
    }
    with Path(path).open("x", encoding="utf-8") as file:
        json.dump(fixture, file, indent=2)
        file.write("\n")


def replay(path, live, cached, *, fixed):
    recorder = TraceRecorder(path)
    ticket = {"live_order_id": live}
    with recorder.span("agent", "relay", ticket) as root:
        parent = root["span_id"]
        with recorder.span(
            "memory", "order_memory", {}, parent=parent
        ) as memory:
            memory["output_summary"] = {"last_order_id": cached}
        with recorder.span(
            "subagent", "billing", ticket, parent=parent
        ) as billing:
            selected = live if fixed else cached
            source = "ticket" if fixed else "memory"
            recorder.order_selected(
                billing, live, selected, source
            )
            payload = {"order_id": selected}
            if fixed and payload["order_id"] != live:
                raise ValueError("Refund order mismatch")
            with recorder.span(
                "tool", "refund_order", payload,
                parent=billing["span_id"],
            ) as refund:
                refund["output_summary"] = payload
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines], recorder.trace_id


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        local = Path(folder)
        fixture_path = Path("tuesday-refund.fixture.json")
        failed, failed_id = replay(
            local / "failed.jsonl", 4821, 4819, fixed=False
        )
        export_fixture(failed, failed_id, fixture_path)
        case = json.loads(
            fixture_path.read_text(encoding="utf-8")
        )
        inputs = case["input"]
        fixed, fixed_id = replay(
            local / "fixed.jsonl",
            inputs["live_order_id"], inputs["last_order_id"],
            fixed=True,
        )
        assert find_first_bad_span(fixed, fixed_id) is None
        actual = [
            s["input_summary"]["order_id"] for s in fixed
            if s["name"] == "refund_order"
        ]
        assert actual == case["expected"]["refund_order_ids"]
        print("Tuesday case passed with one simulated refund.")
