"""Four agents, one per job in the JD: quote, dispatch, track, notify.
Each takes the shipment plus earlier results and returns a result dict, or raises.
The decision logic here is rule-based; an LLM can replace the body of any agent without
touching the orchestrator, because the engine only sees (input -> result | error)."""
from .errors import PermanentError
from .sim import CARRIERS

async def quote(ctx):
    await ctx.world.call(ctx.sid, "quote", ctx.attempt, "rate lookup")
    return {"price": round(150 + ctx.shipment["miles"] * 1.9, 2)}

async def dispatch(ctx):
    # Hand-off inside one agent: try the next carrier when one declines.
    rng = ctx.world.rng(ctx.sid, "dispatch-decline", ctx.attempt)
    for carrier in CARRIERS:
        await ctx.world.call(ctx.sid, "dispatch-" + carrier, ctx.attempt, f"call {carrier}")
        if rng.random() >= ctx.world.p_decline:
            return {"carrier": carrier}
        ctx.log(f"{carrier} declined, trying next")
    raise PermanentError("every carrier declined")

async def track(ctx):
    await ctx.world.call(ctx.sid, "track", ctx.attempt, "location ping")
    return {"status": "delivered", "carrier": ctx.results["dispatch"]["carrier"]}

async def notify(ctx):
    await ctx.world.call(ctx.sid, "notify", ctx.attempt, "customer message")
    return {"sent": True, "price": ctx.results["quote"]["price"]}

STEPS = [("quote", quote), ("dispatch", dispatch), ("track", track), ("notify", notify)]
