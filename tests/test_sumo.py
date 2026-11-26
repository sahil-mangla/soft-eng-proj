"""The SUMO back-end (simulation/sumo_engine.py). Skipped when `eclipse-sumo`,
`traci` and `sumolib` are not installed — the built-in model needs none of them."""

import os
import shutil

import pytest

pytest.importorskip("traci")
sumolib = pytest.importorskip("sumolib")
_binary = sumolib.checkBinary("sumo")
if not (os.path.isfile(_binary) or shutil.which(_binary)):
    pytest.skip("SUMO binary not found", allow_module_level=True)

from network.generate_grid import generate_grid  # noqa: E402
from network.sumo_net import edge_id  # noqa: E402
from simulation.engine import RunMode  # noqa: E402
from simulation.scenario import Scenario, build_engine, run_scenario  # noqa: E402

SC = Scenario(background_vehicles=40, seed=3, backend="sumo")
CYCLE_NONGREEN_CAP_S = 46.0 - 20.0 + 15.0  # cycle - green + corridor_max_hold_s


@pytest.mark.parametrize("mode", list(RunMode))
def test_every_mode_finishes_with_full_background_population(mode):
    engine, log = run_scenario(SC, mode)
    assert log.ambulance_transit_time_s is not None
    assert len(log.background_delays_s) == len(engine.background_vehicles)
    assert log.background_unfinished == 0
    assert log.teleports == 0  # a teleport means gridlock, which would void the delay numbers
    assert all(d >= 0 for d in log.background_delays_s)


def test_runs_are_deterministic():
    a = run_scenario(SC, RunMode.CORRIDOR_RECOVERY)[1]
    b = run_scenario(SC, RunMode.CORRIDOR_RECOVERY)[1]
    assert a.ambulance_transit_time_s == b.ambulance_transit_time_s
    assert a.background_delays_s == b.background_delays_s


def test_preemption_beats_no_preemption_for_the_ambulance():
    base = run_scenario(SC, RunMode.NO_PREEMPTION)[1].ambulance_transit_time_s
    for mode in (RunMode.NAIVE_REACTIVE, RunMode.CORRIDOR_RECOVERY):
        assert run_scenario(SC, mode)[1].ambulance_transit_time_s < base - 20


def test_no_preemption_never_shifts_a_signal():
    _, log = run_scenario(SC, RunMode.NO_PREEMPTION)
    assert all(all(s == 0.0 for s in t.junction_shifts.values()) for t in log.ticks)
    assert log.max_nongreen_s == 26.0


@pytest.mark.parametrize("mode", [RunMode.CORRIDOR_NO_RECOVERY, RunMode.CORRIDOR_RECOVERY])
def test_corridor_keeps_its_cross_traffic_bound_under_sumo(mode):
    _, log = run_scenario(SC, mode)
    assert log.max_nongreen_s <= CYCLE_NONGREEN_CAP_S


def test_signals_return_to_schedule_after_run():
    engine, _ = run_scenario(SC, RunMode.CORRIDOR_RECOVERY)
    assert all(abs(j.signal.phase_offset_shift) < 1e-6 for j in engine.network.junctions.values())


def test_sumo_displays_exactly_the_signal_state_the_grid_model_holds():
    engine = build_engine(SC, RunMode.CORRIDOR_RECOVERY)
    conn, advance, mismatches = engine._conn, engine._advance_traffic, []

    def checked(t):
        result = advance(t)
        mismatches.extend(j for j in engine.network.junctions if conn.trafficlight.getRedYellowGreenState(j) != engine._shown[j])
        return result

    engine._advance_traffic = checked
    engine.run()
    assert not mismatches


def test_sumo_network_matches_the_grid():
    engine = build_engine(SC, RunMode.NO_PREEMPTION)
    try:
        conn = engine._conn
        assert set(conn.edge.getIDList()) >= {edge_id(u, v) for u, v in engine.network.edges}
        assert set(engine.network.junctions) <= set(conn.trafficlight.getIDList())
        # every road can be turned back from, corners included (the demand contains such reversals)
        conn.route.add("uturn", [edge_id("J0_1", "J0_0"), edge_id("J0_0", "J0_1")])
    finally:
        engine.close()


def test_agrees_with_the_built_in_model_when_there_is_no_traffic():
    """Independent cross-check: with nothing but signals in the way, two different vehicle models
    should give the ambulance nearly the same trip."""
    for mode in (RunMode.NO_PREEMPTION, RunMode.CORRIDOR_RECOVERY):
        built_in = run_scenario(Scenario(background_vehicles=0, backend="python"), mode)[1].ambulance_transit_time_s
        sumo = run_scenario(Scenario(background_vehicles=0, backend="sumo"), mode)[1].ambulance_transit_time_s
        assert sumo == pytest.approx(built_in, rel=0.05)


def test_frames_follow_the_ambulance_across_the_grid():
    engine, log = run_scenario(SC, RunMode.CORRIDOR_RECOVERY, record_frames=True)
    assert len(log.frames) == len(log.ticks)
    xs = [f.ambulance[0] for f in log.frames]
    ys = [f.ambulance[1] for f in log.frames]
    assert xs[0] == pytest.approx(0, abs=15) and ys[0] == pytest.approx(0, abs=15)
    assert xs[-1] == pytest.approx(1600, abs=15) and ys[-1] == pytest.approx(1600, abs=15)
    assert all(-15 <= v <= 1615 for v in xs + ys)


def test_close_releases_sumo_and_its_files():
    engine, _ = run_scenario(SC, RunMode.NO_PREEMPTION)
    assert engine._conn is None and engine._tmp is None
    engine.close()  # safe to repeat


def test_grid_model_is_unchanged_by_choosing_a_backend():
    # the shadow network the algorithms read has the same shape on both back-ends
    sumo_engine = build_engine(SC, RunMode.NO_PREEMPTION)
    try:
        assert set(sumo_engine.network.edges) == set(generate_grid(n=5).edges)
    finally:
        sumo_engine.close()


def test_warm_up_on_sumo_keeps_the_trip_and_idles_the_controllers_until_departure():
    sc = Scenario(background_vehicles=0, backend="sumo")
    now = run_scenario(sc, RunMode.CORRIDOR_RECOVERY)[1]
    later = run_scenario(sc.with_(ambulance_depart_s=46.0), RunMode.CORRIDOR_RECOVERY)[1]
    assert later.ambulance_transit_time_s == pytest.approx(now.ambulance_transit_time_s, abs=3)
    assert all(all(s == 0.0 for s in t.junction_shifts.values()) for t in later.ticks if t.t < 46.0)


def test_two_lane_roads_run_and_finish():
    engine, log = run_scenario(SC.with_(sumo_lanes=2), RunMode.CORRIDOR_RECOVERY)
    assert log.ambulance_transit_time_s is not None and log.teleports == 0 and log.background_unfinished == 0


def test_ambulance_rerouted_mid_trip_still_arrives_by_the_new_route():
    # Heavy arterial demand makes the router change course once the trip is under way (BUG-21 lived here).
    sc = Scenario(background_vehicles=200, seed=0, arterial_share=0.5, backend="sumo")
    engine = build_engine(sc, RunMode.CORRIDOR_RECOVERY)
    calls, original = [], engine._conn.vehicle.setRoute
    engine._conn.vehicle.setRoute = lambda *a, **k: (calls.append(a), original(*a, **k))[1]
    log = engine.run()
    assert calls, "this scenario is meant to force a re-route"
    assert log.ambulance_transit_time_s is not None and engine.ambulance.finished
