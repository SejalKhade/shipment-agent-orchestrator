import asyncio, random
from types import SimpleNamespace
from .agents import STEPS
from .errors import TransientError, PermanentError

class Engine:
    def __init__(self, store, world, max_retries=3, timeout=1.0, backoff=0.002,
                 concurrency=50, crash_after=None):
        self.store, self.world = store, world
        self.max_retries, self.timeout, self.backoff = max_retries, timeout, backoff
        self.sem = asyncio.Semaphore(concurrency)   # cap on shipments in flight at once
        self.crash_after = crash_after              # test hook: (shipment_id, step) -> simulate a crash
        self.calls = {}                             # how many times each step actually ran

    async def run_shipment(self, shipment):
        sid = shipment["id"]
        async with self.sem:
            results = self.store.done_steps(sid)    # resume: finished steps are never repeated
            for name, agent in STEPS:
                if name in results:
                    continue
                outcome = await self._run_step(sid, shipment, name, agent, results)
                if outcome is not None:             # escalated
                    return outcome
                if self.crash_after == (sid, name):
                    from .errors import Crash
                    raise Crash()
            self.store.set_state(sid, "DELIVERED")
            return "DELIVERED"

    async def _run_step(self, sid, shipment, name, agent, results):
        for attempt in range(self.max_retries + 1):
            ctx = SimpleNamespace(sid=sid, shipment=shipment, results=results, world=self.world,
                                  attempt=attempt, log=lambda m, n=name: self.store.log(sid, n, "note", m))
            self.calls[name] = self.calls.get(name, 0) + 1
            try:
                res = await asyncio.wait_for(agent(ctx), self.timeout)
            except (TransientError, asyncio.TimeoutError) as e:
                self.store.log(sid, name, "retry", f"attempt {attempt + 1} failed: {e}")
                if attempt < self.max_retries:
                    delay = self.backoff * 2 ** attempt * (1 + random.random())   # exponential + jitter
                    await asyncio.sleep(delay)
                    continue
                return self._escalate(sid, f"{name}: gave up after {attempt + 1} tries")
            except PermanentError as e:
                return self._escalate(sid, f"{name}: {e}")
            results[name] = res
            self.store.mark_done(sid, name, res, attempt + 1)
            self.store.log(sid, name, "done", str(res))
            return None

    def _escalate(self, sid, reason):
        self.store.set_state(sid, "NEEDS_HUMAN", reason)
        self.store.log(sid, "-", "escalated", reason)
        return "NEEDS_HUMAN"

    async def run_all(self, shipments):
        return await asyncio.gather(*(self.run_shipment(s) for s in shipments))
