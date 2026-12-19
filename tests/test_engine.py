import asyncio, pytest
from orchestrator.engine import Engine
from orchestrator.errors import Crash
from orchestrator.sim import World
from orchestrator.store import Store

SH = lambda i: {"id": f"T{i}", "miles": 300}

def run(coro): return asyncio.run(coro)

def test_happy_path_no_failures():
    s = Store(); e = Engine(s, World(p_transient=0, p_decline=0))
    assert run(e.run_shipment(SH(1))) == "DELIVERED"
    assert [k for _, k, _ in s.trace("T1")].count("done") == 4

def test_retries_recover_transient_failures():
    n = 100
    ships = [SH(i) for i in range(n)]
    none = run(Engine(Store(), World(), max_retries=0).run_all(ships)).count("DELIVERED")
    some = run(Engine(Store(), World(), max_retries=3).run_all(ships)).count("DELIVERED")
    assert some > none + 30

def test_everyone_declines_goes_to_human_not_retried_forever():
    s = Store(); e = Engine(s, World(p_transient=0, p_decline=1.0))
    assert run(e.run_shipment(SH(2))) == "NEEDS_HUMAN"
    assert s.escalations() == [("T2", "dispatch: every carrier declined")]
    assert e.calls["dispatch"] == 1   # a permanent error is not retried

def test_gives_up_after_max_retries():
    s = Store(); e = Engine(s, World(p_transient=1.0), max_retries=2)
    assert run(e.run_shipment(SH(3))) == "NEEDS_HUMAN"
    assert e.calls["quote"] == 3

def test_crash_then_resume_does_not_repeat_finished_steps(tmp_path):
    db = str(tmp_path / "state.db")
    w = World(p_transient=0, p_decline=0)
    e1 = Engine(Store(db), w, crash_after=("T4", "dispatch"))
    with pytest.raises(Crash):
        run(e1.run_shipment(SH(4)))
    e2 = Engine(Store(db), w)                       # a fresh process on the same database
    assert run(e2.run_shipment(SH(4))) == "DELIVERED"
    assert "quote" not in e2.calls and "dispatch" not in e2.calls   # not repeated
    assert e2.calls == {"track": 1, "notify": 1}

def test_trace_explains_what_happened():
    s = Store(); e = Engine(s, World(p_transient=1.0), max_retries=1)
    run(e.run_shipment(SH(5)))
    kinds = [k for _, k, _ in s.trace("T5")]
    assert kinds == ["retry", "retry", "escalated"]

def test_parallel_shipments_do_not_share_state():
    s = Store(); e = Engine(s, World(p_transient=0, p_decline=0), concurrency=10)
    out = run(e.run_all([SH(i) for i in range(50)]))
    assert out.count("DELIVERED") == 50
    assert all(len(s.done_steps(f"T{i}")) == 4 for i in range(50))
