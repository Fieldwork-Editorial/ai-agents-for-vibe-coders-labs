"""Chapter 11 offline demo: trace capture, bad-span triage, and regression replay."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

try:
    from ch11.relay_traces import export_fixture, find_first_bad_span, replay
except ImportError:
    from relay_traces import export_fixture, find_first_bad_span, replay


def main() -> None:
    print("=== Chapter 11: Seeing Inside the Machine - Agent Traces ===")
    with TemporaryDirectory() as folder:
        local = Path(folder)
        fixture_path = local / "tuesday-refund.fixture.json"

        failed, failed_id = replay(
            local / "failed.jsonl", 4821, 4819, fixed=False
        )
        bad = find_first_bad_span(failed, failed_id)
        print("First bad span before fix:", bad["name"] if bad else None)

        export_fixture(failed, failed_id, fixture_path)
        case = json.loads(fixture_path.read_text(encoding="utf-8"))
        print("Exported regression case:", case["case_id"])

        inputs = case["input"]
        fixed, fixed_id = replay(
            local / "fixed.jsonl",
            inputs["live_order_id"],
            inputs["last_order_id"],
            fixed=True,
        )
        assert find_first_bad_span(fixed, fixed_id) is None
        actual = [
            s["input_summary"]["order_id"]
            for s in fixed
            if s["name"] == "refund_order"
        ]
        assert actual == case["expected"]["refund_order_ids"]
        print("Verified refund order IDs after fix:", actual)


if __name__ == "__main__":
    main()
