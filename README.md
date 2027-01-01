# Companion Code Repository: AI Agents for Vibe Coders

Official [companion code](https://github.com/Fieldwork-Editorial/ai-agents-for-vibe-coders-labs) for *AI Agents for Vibe Coders: Build, Control, and Debug Real AI Agent Systems* by Nathan Tran.

Every chapter example runs locally and offline with deterministic fixtures, so you can run all 11 chapters and the full test suite immediately without an API key. Chapter 2 also includes the optional live OpenAI adapter (`ch02/relay_live.py`) if you want to test against a hosted model.

## Quickstart

Requires **Python 3.11 or newer**.

1. Create and activate a virtual environment:

   **Windows (PowerShell):**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   **macOS / Linux:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. Install the dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

3. Run any chapter demo from the `companion-repo/` folder:

   ```bash
   python ch01/run_demo.py
   ```

4. Run the full offline test suite across all 11 chapters:

   ```bash
   python -m pytest
   ```

## Chapter Guide

| Chapter | Folder | Run Command | What It Demonstrates |
| :--- | :--- | :--- | :--- |
| 1 | `ch01/` | `python ch01/run_demo.py` | Bounded ReAct loop with order lookup, size update, and closed-order block |
| 2 | `ch02/` | `python ch02/run_demo.py` | Strict Pydantic v2 tool contracts, validation feedback, structured output check, and optional live-LLM adapter |
| 3 | `ch03/` | `python ch03/run_demo.py` | Real local MCP server (`FastMCP`) and `ClientSession` discovery and tool dispatch over stdio |
| 4 | `ch04/` | `python ch04/run_demo.py` | Typed `ExecutionPlan`, read-before-write enforcement, and dynamic replanning on clearance/stockout |
| 5 | `ch05/` | `python ch05/run_demo.py` | Pinned `WorkingState` context and SQLite `CustomerMemoryStore` with allowlists, TTL, and channel routing |
| 6 | `ch06/` | `python ch06/run_demo.py` | Order payload projection to scratchpad, age-based observation masking, and token budget audit |
| 7 | `ch07/` | `python ch07/run_demo.py` | Deterministic tracking chain with strict ID gate and confidence-threshold `IntentRouter` |
| 8 | `ch08/` | `python ch08/run_demo.py` | Multi-agent VIP escalation fan-out/join and bounded evaluator-optimizer email drafting |
| 9 | `ch09/` | `python ch09/run_demo.py` | `ExecutionBudget` stop conditions and SQLite `ApprovalGate` human-in-the-loop pause/resume |
| 10 | `ch10/` | `python ch10/run_demo.py` | Compact-reference freight browser agent and desktop computer-use coordinate/region policy gate |
| 11 | `ch11/` | `python ch11/run_demo.py` | Local JSONL `TraceRecorder` with redaction, first-bad-span finder, and regression fixture replay |

## Optional Live Model Setup (Chapter 2)

If you want to run `ch02/relay_live.py` against the OpenAI Responses API:

1. Copy `.env.example` to `.env` (or export `OPENAI_API_KEY` in your shell).
2. Add your key to `OPENAI_API_KEY`.
3. Run:
   ```bash
   python ch02/run_demo.py --live
   ```
