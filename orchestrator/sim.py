"""Simulated carriers. Deterministic per (seed, shipment, step, attempt), so runs are reproducible
even though shipments run concurrently. This is a SIMULATION: no real carriers or phone calls."""
import asyncio, random
from dataclasses import dataclass
from .errors import TransientError

CARRIERS = ["Carrier A", "Carrier B", "Carrier C"]

@dataclass
class World:
    seed: int = 7
    p_transient: float = 0.25   # chance any single call fails and is worth retrying
    p_decline: float = 0.10     # chance a carrier says no to a load

    def rng(self, sid, step, attempt):
        return random.Random(f"{self.seed}-{sid}-{step}-{attempt}")

    async def call(self, sid, step, attempt, what):
        await asyncio.sleep(0.001)  # stand-in for network latency
        if self.rng(sid, step, attempt).random() < self.p_transient:
            raise TransientError(f"{what}: no answer / timeout")
