"""The same engine, driven on SUMO (DECISIONS.md D1, phase 2).

`SumoEngine` is a `SimulationEngine` whose vehicles are SUMO's. Everything that
is *this project's contribution* is inherited untouched: the shortest-time
router, the per-tick ETA predictor, the corridor coordinator with its
cross-traffic bound, recovery, the naive-reactive baseline, and the guarded
`_set_shift` writer that enforces signal safety. What changes is below that line:

* **Vehicles.** Background cars and the ambulance are SUMO vehicles (Krauss
  car-following, acceleration limits, queue discharge, junction conflicts) on a
  SUMO network generated from the same grid. Their routes and departure times
  are the ones `spawn_background_traffic` draws for the built-in simulator, so
  both back-ends see the same demand.
* **Signals.** The grid's `Signal` objects remain the single source of truth.
  Each tick the shifted phase of every signal is written to SUMO with
  `setRedYellowGreenState`; SUMO's own signal programs are never consulted.
* **Feedback.** After each step the ambulance's position and every road's
  vehicle count are read back into the grid model, so ETA prediction and
  re-routing see real SUMO congestion.

Background delay is SUMO's own `timeLoss` (time lost against driving at the
limit) plus any insertion delay, read from its trip-info output.

Use `python -m simulation.run_corridor --backend sumo`, add `--gui` to watch it.
"""

import contextlib
import io
import os
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import sumolib
import traci
from traci import constants as tc

from network.generate_grid import SignalState
from network.sumo_net import edge_id, write_sumo_network
from simulation.engine import SimulationEngine

AMBULANCE_ID = "ambulance"
_VEHICLE_TYPES = """<additional>
  <vType id="car" accel="2.6" decel="4.5" sigma="{sigma}" length="5" maxSpeed="13.9"/>
  <vType id="ambulance" vClass="emergency" guiShape="emergency" color="1,0,0"
         accel="3.0" decel="5.0" sigma="0" length="6" maxSpeed="13.9"/>
</additional>
"""
_LIGHT = {SignalState.GREEN: "G", SignalState.YELLOW: "y", SignalState.RED: "r"}


class SumoEngine(SimulationEngine):
    """Needs the `eclipse-sumo`, `traci` and `sumolib` packages (requirements.txt).
    Call `run()` once; it closes SUMO and removes its temporary files when done."""

    def __init__(
        self, *args, gui: bool = False, gui_delay_ms: int = 100, time_to_teleport_s: int = 300,
        driver_sigma: float = 0.5, lanes: int = 1, **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self._sigma, self._lanes = driver_sigma, lanes
        self._conn = None
        self._proc = None
        self._tmp = tempfile.TemporaryDirectory(prefix="pgcs-sumo-")
        try:
            self._start_sumo(kwargs.get("seed", 42), gui, gui_delay_ms, time_to_teleport_s)
            self._links = self._link_axes()
            self._shown: dict[str, str] = {}
            self._edge_counts: dict[str, int] = {}
            self._add_vehicles()
        except BaseException:
            self.close()
            raise

    # -------------------------------------------------------------- start-up

    def _start_sumo(self, seed: int, gui: bool, gui_delay_ms: int, time_to_teleport_s: int) -> None:
        tmp = Path(self._tmp.name)
        net_file = write_sumo_network(self.network, tmp, self._lanes)
        (tmp / "types.add.xml").write_text(_VEHICLE_TYPES.replace("{sigma}", str(self._sigma)))
        self._tripinfo = tmp / "tripinfo.xml"
        command = [
            sumolib.checkBinary("sumo-gui" if gui else "sumo"),
            "-n", str(net_file),
            "-a", str(tmp / "types.add.xml"),
            "--step-length", str(self.dt),
            "--seed", str(seed),
            "--tripinfo-output", str(self._tripinfo),
            "--time-to-teleport", str(time_to_teleport_s),
            "--no-step-log", "--no-warnings", "--duration-log.disable",
        ]
        if gui:
            command += ["--delay", str(gui_delay_ms), "--quit-on-end", "--start"]
        self._conn = self._launch(command)
        self._amb_edge = ""
        for u, v in self.network.edges:
            self._conn.edge.subscribe(edge_id(u, v), [tc.LAST_STEP_VEHICLE_NUMBER])

    def _launch(self, command: list[str]):
        """Start SUMO and connect to it. `traci.start` would do this, but waits a fixed
        second between connection attempts, which is most of a short run's wall time."""
        label = f"pgcs-{os.getpid()}-{id(self)}"
        for attempt in range(3):  # another process can claim the free port we picked
            port = sumolib.miscutils.getFreeSocketPort()
            self._proc = subprocess.Popen(command + ["--remote-port", str(port)], stdout=subprocess.DEVNULL)
            try:
                with contextlib.redirect_stdout(io.StringIO()):  # traci prints each failed attempt
                    return traci.connect(port, numRetries=400, proc=self._proc, waitBetweenRetries=0.05, label=label)
            except (traci.TraCIException, traci.FatalTraCIError):
                self._proc.kill()
                self._proc.wait()
                if attempt == 2:
                    raise

    def _link_axes(self) -> dict[str, list[tuple[str, bool]]]:
        """For each signal, one (axis, is_straight) per controlled link, in SUMO's
        link order — what turns "NS is green" into a state string. Turns and
        U-turns get a lower-case `g` (yield to straight traffic), as a real
        controller without a protected turn phase would."""
        by_edge = {edge_id(u, v): (u, e) for (u, v), e in self.network.edges.items()}
        links: dict[str, list[tuple[str, bool]]] = {}
        for jid in self.network.junctions:
            controlled = self._conn.trafficlight.getControlledLinks(jid)
            row = []
            for group in controlled:
                in_lane, out_lane, _via = group[0]
                from_junction, edge = by_edge[in_lane.rsplit("_", 1)[0]]
                out_edge = by_edge[out_lane.rsplit("_", 1)[0]]
                went_back = out_edge[1].v == from_junction
                row.append((edge.axis, edge.axis == out_edge[1].axis and not went_back))
            links[jid] = row
        return links

    def _add_vehicles(self) -> None:
        c = self._conn
        c.route.add("r-ambulance", self._edge_ids(self.ambulance.route))
        c.vehicle.add(AMBULANCE_ID, "r-ambulance", typeID="ambulance", depart=str(self.ambulance_depart_s), departLane="best", departSpeed="0")
        for v in self.background_vehicles:
            c.route.add(f"r-{v.id}", self._edge_ids(v.route))
            c.vehicle.add(v.id, f"r-{v.id}", typeID="car", depart=str(v.spawn_tick), departLane="best", departSpeed="max")

    @staticmethod
    def _edge_ids(junction_route: list[str]) -> list[str]:
        return [edge_id(u, v) for u, v in zip(junction_route[:-1], junction_route[1:])]

    # ------------------------------------------------------------ the seam

    def run(self):
        try:
            return super().run()
        finally:
            self.close()

    def _advance_traffic(self, t: float) -> str | None:
        self._show_signals(t)
        c = self._conn
        c.simulationStep()
        now = c.simulation.getTime()
        self.log.teleports += c.simulation.getStartingTeleportNumber()

        by_id = {v.id: v for v in self.background_vehicles}
        for vid in c.simulation.getDepartedIDList():
            if vid in by_id:
                by_id[vid].started = True
        for vid in c.simulation.getArrivedIDList():
            if vid in by_id:
                by_id[vid].finished_tick = now
        cleared = self._sync_ambulance(now, AMBULANCE_ID in c.simulation.getArrivedIDList())
        self._sync_edge_counts()
        return cleared

    def _show_signals(self, t: float) -> None:
        """Write each signal's shifted phase for time t to SUMO (only when it changed)."""
        for jid, junction in self.network.junctions.items():
            lights = {axis: _LIGHT[junction.signal.state_for_axis(axis, t)] for axis in ("NS", "EW")}
            state = "".join(lights[axis] if lights[axis] != "G" or straight else "g" for axis, straight in self._links[jid])
            if self._shown.get(jid) != state:
                self._conn.trafficlight.setRedYellowGreenState(jid, state)
                self._shown[jid] = state

    def _sync_ambulance(self, now: float, arrived: bool) -> str | None:
        """Copy the ambulance's SUMO position into the grid model. Returns the
        junction it just crossed, as `advance_vehicle` does."""
        amb, c = self.ambulance, self._conn
        if arrived:
            amb.edge_index = len(amb.route) - 1
            amb.distance_into_edge_m = 0.0
            amb.finished_tick = now
            return None
        if AMBULANCE_ID not in c.vehicle.getIDList():
            return None  # not inserted yet
        index = c.vehicle.getRouteIndex(AMBULANCE_ID)
        road = c.vehicle.getRoadID(AMBULANCE_ID)
        edge = self.network.edge(amb.route[index], amb.route[index + 1])
        if road.startswith(":"):  # inside the junction it is about to leave the road for
            amb.distance_into_edge_m = edge.length_m
        else:
            # SUMO's lane is shorter than the grid's road (junctions take their share), so
            # scale: 0 at the road's start, the full length at the stop line.
            lane_length = c.lane.getLength(f"{road}_0")
            amb.distance_into_edge_m = edge.length_m * min(1.0, c.vehicle.getLanePosition(AMBULANCE_ID) / lane_length)
        self._amb_edge = road
        cleared = amb.route[index] if index > amb.edge_index else None
        amb.edge_index = index
        amb.speed_mps = c.vehicle.getSpeed(AMBULANCE_ID)
        return cleared

    def _sync_edge_counts(self) -> None:
        """Road occupancy (ambulance excluded, as in the built-in model) from SUMO,
        so the ETA predictor and the re-router see the congestion SUMO produced."""
        counts = self._conn.edge.getAllSubscriptionResults()
        for (u, v), edge in self.network.edges.items():
            eid = edge_id(u, v)
            edge.vehicle_count = max(0, counts.get(eid, {}).get(tc.LAST_STEP_VEHICLE_NUMBER, 0) - (eid == self._amb_edge))

    def _maybe_reroute(self) -> None:
        before = list(self.ambulance.route)
        super()._maybe_reroute()
        if self.ambulance.route != before:
            # SUMO keeps the edges already driven when a route is replaced, so its route
            # index stays equal to the grid route's and no re-basing is needed.
            index = self.ambulance.edge_index
            self._conn.vehicle.setRoute(AMBULANCE_ID, self._edge_ids(self.ambulance.route[index:]))

    # ------------------------------------------------------------- recording

    def _frame(self, t: float):
        from simulation.engine import Frame  # local: Frame is defined beside the base class

        c, net = self._conn, self.network
        live = set(c.vehicle.getIDList())

        def where(vid: str, fallback_junction: str) -> tuple[float, float]:
            if vid not in live:
                return net.xy(fallback_junction)
            x, y = c.vehicle.getPosition(vid)
            return (x, -y)

        background = [
            (*where(v.id, v.route[-1]), 1 if c.vehicle.getSpeed(v.id) > 0.1 else 0)
            for v in self.background_vehicles
            if v.id in live
        ]
        frame = super()._frame(t)  # signal strings and shifts are identical to the built-in engine's
        return Frame(
            t=t,
            ambulance=where(AMBULANCE_ID, self.route.junction_ids[-1] if self.ambulance.finished else self.route.junction_ids[0]),
            background=background,
            ns=frame.ns,
            ew=frame.ew,
            shifts=frame.shifts,
        )

    def _finalize(self) -> None:
        c = self._conn
        in_network = {vid: c.vehicle.getTimeLoss(vid) for vid in c.vehicle.getIDList()}
        self._disconnect()  # trip-info is only complete once SUMO has shut down
        finished: dict[str, float] = {}
        if self._tripinfo.exists():
            for trip in ET.parse(self._tripinfo).getroot().iter("tripinfo"):
                finished[trip.get("id")] = float(trip.get("timeLoss")) + max(0.0, float(trip.get("departDelay")))
        self.log.end_time_s = self.time
        for vehicle in self.background_vehicles:
            if vehicle.id in finished:
                delay = finished[vehicle.id]
            else:
                # Still en route (or never inserted) when the run stopped: its delay so far is a
                # lower bound, counted rather than silently dropped, as in the built-in engine.
                self.log.background_unfinished += 1
                delay = in_network.get(vehicle.id, max(0.0, self.time - vehicle.spawn_tick))
            self.log.background_delays_s.append(max(0.0, delay))

    def _disconnect(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None
        if self._proc is not None:
            try:
                self._proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self._proc.kill()
                self._proc.wait()
            self._proc = None

    def close(self) -> None:
        """Shut SUMO down and delete its temporary files. Safe to call twice."""
        self._disconnect()
        if self._tmp is not None:
            self._tmp.cleanup()
            self._tmp = None
