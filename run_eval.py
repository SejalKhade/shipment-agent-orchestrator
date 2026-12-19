"""Eval: same 200 simulated shipments, same failure rates, with and without retries."""
import asyncio, time, sys
from orchestrator.engine import Engine
from orchestrator.sim import World
from orchestrator.store import Store

def shipments(n):
    return [{"id": f"S{i:04d}", "miles": 120 + (i * 37) % 900} for i in range(n)]

async def trial(max_retries, n=200, seed=7):
    store, eng = Store(), None
    eng = Engine(store, World(seed=seed), max_retries=max_retries, concurrency=50)
    t = time.perf_counter()
    out = await eng.run_all(shipments(n))
    secs = time.perf_counter() - t
    retries = store.db.execute("SELECT COUNT(*) FROM events WHERE kind='retry'").fetchone()[0]
    return out.count("DELIVERED"), out.count("NEEDS_HUMAN"), retries, secs

async def main():
    n = 200
    print(f"{n} simulated shipments, 25% of agent calls fail transiently, 10% of carriers decline\n")
    for r in (0, 3):
        ok, esc, retries, secs = await trial(r, n)
        print(f"max_retries={r}: delivered {ok}/{n} ({ok/n:.1%}), sent to human {esc}, retries used {retries}, {secs:.2f}s wall")

asyncio.run(main())
