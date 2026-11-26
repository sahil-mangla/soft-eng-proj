"""The SUMO experiments quoted in the report (docs/RESULTS.md, Chapters 8 and 12), as one reproducible script.

    python -m scripts.sumo_experiments headline     # 96 seeds, cold start and warm-up
    python -m scripts.sumo_experiments robustness   # 11 setups, 48 seeds each
    python -m scripts.sumo_experiments cycle        # signal cycle length, 96 seeds
    python -m scripts.sumo_experiments hold         # long cycle, corridor hold cap, 96 seeds
    python -m scripts.sumo_experiments eta          # ETA error by lead time, 12 seeds
    python -m scripts.sumo_experiments figures      # report figures from the JSON above (no simulation)

Results are written to docs/report/generated/sumo-<name>.json, which is tracked, so the figures and
tables regenerate without re-running SUMO. Every run is deterministic for a given seed. 'headline' takes
about 1.5 minutes on a 10-core laptop, 'robustness' 3, 'cycle' 4.5, 'hold' 1.
"""

import json
import os
import sys
from collections import defaultdict

from metrics.eta_accuracy import eta_error_by_lead
from metrics.serialize import to_jsonable
from metrics.sweep import compare_modes
from simulation.engine import RunMode as M
from simulation.scenario import Scenario, run_scenario

GENERATED = os.path.join("docs", "report", "generated")
FIGURES = os.path.join("docs", "report", "figures")
WARM = dict(ambulance_depart_s=60.0, spawn_window_s=120)  # ambulance leaves into traffic that is already running
THREE = (M.NO_PREEMPTION, M.NAIVE_REACTIVE, M.CORRIDOR_RECOVERY)


def _save(name: str, data) -> None:
    os.makedirs(GENERATED, exist_ok=True)
    with open(os.path.join(GENERATED, f"sumo-{name}.json"), "w") as f:
        json.dump(to_jsonable(data), f, indent=1, allow_nan=False)


def _load(name: str):
    with open(os.path.join(GENERATED, f"sumo-{name}.json")) as f:
        return json.load(f)


def headline() -> None:
    out = {}
    for name, extra in (("cold_start", {}), ("warm_up", WARM)):
        out[name] = compare_modes(Scenario(backend="sumo", **extra), list(range(96)))
    _save("headline", out)


def robustness() -> None:
    cells = {
        "baseline (1 lane, 80 veh)": {},
        "2 lanes": dict(sumo_lanes=2),
        "40 vehicles": dict(background_vehicles=40),
        "140 vehicles": dict(background_vehicles=140),
        "200 vehicles": dict(background_vehicles=200),
        "4x4 grid": dict(grid_size=4),
        "7x7 grid": dict(grid_size=7),
        "short blocks 250 m": dict(edge_length_m=250.0),
        "long blocks 600 m": dict(edge_length_m=600.0),
        "green 12 s": dict(green_duration_s=12.0),
        "green 35 s": dict(green_duration_s=35.0),
    }
    _save("robustness", {n: compare_modes(Scenario(backend="sumo", **WARM, **kw), list(range(48)), THREE) for n, kw in cells.items()})


def cycle() -> None:
    cells = [
        ("green 12 s", dict(green_duration_s=12.0)),
        ("green 20 s (default)", {}),
        ("green 25 s", dict(green_duration_s=25.0)),
        ("green 35 s", dict(green_duration_s=35.0)),
        ("green 50 s", dict(green_duration_s=50.0)),
        ("green 35 s, naive trigger 400 m", dict(green_duration_s=35.0, reactive_trigger_m=400.0)),
        ("green 50 s, naive trigger 600 m", dict(green_duration_s=50.0, reactive_trigger_m=600.0)),
    ]
    _save("cycle", {n: compare_modes(Scenario(backend="sumo", **WARM, **kw), list(range(96)), THREE) for n, kw in cells})


def hold() -> None:
    base = dict(backend="sumo", green_duration_s=35.0, reactive_trigger_m=400.0, corridor_horizon_s=90.0, **WARM)
    _save("hold", {str(h): compare_modes(Scenario(**base, corridor_max_hold_s=h), list(range(96)), (M.NAIVE_REACTIVE, M.CORRIDOR_RECOVERY)) for h in (15.0, 25.0, 35.0, 50.0)})


def eta() -> None:
    out = {}
    for backend in ("python", "sumo"):
        acc = defaultdict(list)
        for seed in range(12):
            _, log = run_scenario(Scenario(backend=backend, seed=seed, **WARM), M.CORRIDOR_RECOVERY)
            for b in eta_error_by_lead(log):
                if b.n:
                    acc[f"{b.lead_lo_s:g}-{b.lead_hi_s:g}"].append((b.n, b.mae_s, b.bias_s))
        out[backend] = {
            k: {"n": sum(x[0] for x in v), "mae_s": sum(x[0] * x[1] for x in v) / sum(x[0] for x in v), "bias_s": sum(x[0] * x[2] for x in v) / sum(x[0] for x in v)}
            for k, v in acc.items()
        }
    _save("eta", out)


def figures() -> None:
    import matplotlib.pyplot as plt

    os.makedirs(FIGURES, exist_ok=True)
    colors = {"no_preemption": "#7a7f87", "naive_reactive": "#b8741a", "corridor_recovery": "#1f7a4c"}
    names = {"no_preemption": "No preemption", "naive_reactive": "Naive reactive (200 m)", "corridor_recovery": "Corridor + recovery"}

    # 1. Signal cycle length: ambulance time and longest wait for the three modes.
    data = _load("cycle")
    cells = ["green 12 s", "green 20 s (default)", "green 25 s", "green 35 s", "green 50 s"]
    cycles = [2 * (g + 3) for g in (12, 20, 25, 35, 50)]
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4))
    for mode in names:
        a.errorbar(cycles, [data[c][mode]["transit"]["mean"] for c in cells], [data[c][mode]["transit"]["ci95"] for c in cells], marker="o", capsize=3, color=colors[mode], label=names[mode])
        b.plot(cycles, [data[c][mode]["max_nongreen"]["mean"] for c in cells], marker="o", color=colors[mode], label=names[mode])
    b.plot(cycles, [(2 * (g + 3)) - g + 15 for g in (12, 20, 25, 35, 50)], ls="--", color="#1f7a4c", alpha=0.6, label="Corridor guarantee (cycle - green + 15 s)")
    a.set(title="Ambulance transit time", xlabel="Signal cycle length (s)", ylabel="seconds (mean, 95% CI, 96 seeds)")
    b.set(title="Longest non-green wait at any signal", xlabel="Signal cycle length (s)", ylabel="seconds (mean over seeds of each run's longest)")
    a.legend(fontsize=8)
    b.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGURES, "sumo-cycle-length.png"), dpi=150)
    plt.close(fig)

    # 2. Corridor against naive reactive, paired by seed, across every setup tested.
    rob, head = _load("robustness"), _load("headline")
    rows = [("cold start, 96 seeds", head["cold_start"]["corridor_recovery"]["transit_vs_naive"]), ("warm-up, 96 seeds", head["warm_up"]["corridor_recovery"]["transit_vs_naive"])]
    rows += [(f"{n} (48)", v["corridor_recovery"]["transit_vs_naive"]) for n, v in rob.items() if not n.startswith("green 35")]
    for c in ("green 25 s", "green 35 s", "green 50 s", "green 35 s, naive trigger 400 m", "green 50 s, naive trigger 600 m"):
        rows.append((f"{c} (96)", _load("cycle")[c]["corridor_recovery"]["transit_vs_naive"]))
    fig, ax = plt.subplots(figsize=(8.5, 6.5))
    ys = list(range(len(rows)))[::-1]
    ax.errorbar([r[1]["mean"] for r in rows], ys, xerr=[r[1]["ci95"] for r in rows], fmt="o", color="#1f7a4c", capsize=3)
    ax.axvline(0, color="#555", lw=1)
    ax.set_yticks(ys, [r[0] for r in rows], fontsize=8)
    ax.set(xlabel="Corridor minus naive reactive, ambulance transit (s); right of zero = corridor slower", title="Corridor vs naive reactive, paired by seed (mean, 95% CI)")
    fig.tight_layout()
    fig.savefig(os.path.join(FIGURES, "sumo-paired-vs-naive.png"), dpi=150)
    plt.close(fig)

    # 3. The worst single run in every cell against the corridor's stated cap.
    worst = []
    for cell, modes in _load("cycle").items():
        green = float(cell.split("green ")[1].split(" s")[0])
        worst.append((cell, max(modes["corridor_recovery"]["max_nongreen_samples"]), 2 * (green + 3) - green + 15, max(modes["naive_reactive"]["max_nongreen_samples"])))
    with open(os.path.join(GENERATED, "sumo-wait-bound.md"), "w") as f:
        f.write("Longest non-green wait in any single run (96 seeds), against the corridor's cap (cycle - green + 15 s hold).\n\n")
        f.write("| Setup | Corridor, worst run (s) | Corridor cap (s) | Naive reactive, worst run (s) |\n| --- | --- | --- | --- |\n")
        for cell, c, cap, n in worst:
            f.write(f"| {cell} | {c:.0f} | {cap:.0f} | {n:.0f} |\n")
    print(open(os.path.join(GENERATED, "sumo-wait-bound.md")).read())


COMMANDS = {"headline": headline, "robustness": robustness, "cycle": cycle, "hold": hold, "eta": eta, "figures": figures}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        raise SystemExit(f"usage: python -m scripts.sumo_experiments {{{'|'.join(COMMANDS)}}}")
    COMMANDS[sys.argv[1]]()
