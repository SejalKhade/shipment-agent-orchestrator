# Shipment Agent Orchestrator

**Keeps many AI agents reliable while they move freight in parallel: when a carrier doesn't answer, a step times out or the process crashes, shipments recover on their own or reach a human.**

> **Simulation.** Carriers, rates and failures are simulated and seeded, so results are reproducible. The four agents use plain rules, not an LLM. The orchestration layer is the product here: an LLM-backed agent can replace any agent body without touching the engine.

## Result

200 simulated shipments, 25% of agent calls fail, 10% of carriers decline a load:

| | Delivered | Sent to a human | Retries |
|---|---|---|---|
| No retries | 66 / 200 (**33%**) | 134 | 134 |
| Retries + backoff + jitter | 198 / 200 (**99%**) | 2 | 263 |

Run it yourself: `python run_eval.py`. 7 tests: `python -m pytest -q`.

## What it demonstrates

| Production concern | How it's handled | Where |
|---|---|---|
| Many shipments at once | `asyncio` with a concurrency cap; shipments share no state (tested with 50 in parallel) | `engine.py` |
| Agent fails and retrying helps | Retry with exponential backoff and jitter, then escalate | `engine.py` |
| Agent fails and retrying can't help | "Every carrier declined" skips retries and goes straight to a human | `agents.py`, `engine.py` |
| Process dies mid-shipment | Each finished step is saved to SQLite first; a restart never repeats finished work (tested) | `store.py` |
| Hand-offs between agents | Later steps read earlier results; dispatch fails over to the next carrier | `agents.py` |
| "What did the agent do and why?" | `store.trace(shipment_id)` lists every retry, decline and decision in order | `store.py` |
| Human-in-the-loop | Stuck shipments end as `NEEDS_HUMAN` with a reason; `store.escalations()` is the queue | `store.py` |

## Flow

```
quote -> dispatch carrier -> track -> notify customer
  each step: run -> (fail?) retry with backoff -> (still failing / permanent?) human queue
  each finished step: saved to SQLite before the next one starts
```

## Run

```
pip install pytest
python -m pytest -q
python run_eval.py
```

Python 3.10+. No API keys or network needed.

## Honest limits
- No real LLM, carriers, calls or payments.
- SQLite and a single process. A real system needs a shared queue and database, plus idempotency keys on every outbound call.
- No per-carrier circuit breaker for a carrier that is down for everyone.
- The 25% and 10% failure rates are assumptions, not measured freight data.

*Built by [Sejal Khade](https://github.com/SejalKhade). Companion projects: [AgentGuard](https://github.com/SejalKhade/AgentGuard) (human-approval gate for agent actions) and [Tier Deep](https://github.com/SejalKhade/tier-deep) (multi-agent pipeline with a step trace).*
