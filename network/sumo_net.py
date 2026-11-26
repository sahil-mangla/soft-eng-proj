"""Turns the synthetic grid (network/generate_grid.py) into a SUMO network.

DECISIONS.md D1, phase 2: SUMO replaces only the *vehicle physics*. The grid
the algorithms reason about (`RoadNetwork`) stays the single source of truth;
this module writes the identical topology out as SUMO node/edge files and runs
`netconvert` on them, so junction ids, road lengths and speeds line up one to
one and a route computed on the grid is a valid SUMO route.

SUMO's own signal programs are never used: the engine overwrites every signal's
state each tick from the grid's `Signal` (so `phase_offset_shift` is still the
one control hook). All this module does for signals is mark each node as a
traffic light so SUMO creates the controlled links.
"""

import subprocess
from pathlib import Path

import sumolib

from network.generate_grid import RoadNetwork


def edge_id(u: str, v: str) -> str:
    """SUMO edge id for the directed road u -> v."""
    return f"{u}_to_{v}"


def write_sumo_network(network: RoadNetwork, out_dir: Path, lanes: int = 1) -> Path:
    """Write `grid.net.xml` for `network` into `out_dir` and return its path."""
    out_dir.mkdir(parents=True, exist_ok=True)
    nodes = ["<nodes>"]
    for jid in network.junctions:
        x, y_south = network.xy(jid)
        # SUMO's y axis points north; the grid's points south (screen convention).
        nodes.append(f'  <node id="{jid}" x="{x}" y="{-y_south}" type="traffic_light" tlType="static"/>')
    nodes.append("</nodes>")

    edges = ["<edges>"]
    for (u, v), edge in network.edges.items():
        edges.append(
            f'  <edge id="{edge_id(u, v)}" from="{u}" to="{v}" numLanes="{lanes}" speed="{edge.free_flow_speed_mps}"/>'
        )
    edges.append("</edges>")

    node_file, edge_file, net_file = out_dir / "grid.nod.xml", out_dir / "grid.edg.xml", out_dir / "grid.net.xml"
    node_file.write_text("\n".join(nodes))
    edge_file.write_text("\n".join(edges))
    result = subprocess.run(
        [sumolib.checkBinary("netconvert"), "-n", str(node_file), "-e", str(edge_file), "-o", str(net_file), "--no-warnings",
         # The built-in model lets a vehicle turn back at any junction, corners included
         # (a random-walk route can), so the SUMO network must allow it too.
         "--no-turnarounds.fringe", "false", "--no-turnarounds.geometry", "false",
         # Keep the grid's own coordinates (netconvert would shift the net to the origin), so
         # SUMO positions map straight back onto the grid for drawing.
         "--offset.disable-normalization", "true"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"netconvert failed: {result.stderr.strip() or result.stdout.strip()}")
    return net_file
