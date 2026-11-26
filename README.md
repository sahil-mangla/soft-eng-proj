# Predictive Green Corridor System

A simulation-first system that predicts an ambulance's route and per-junction
arrival time, coordinates a "green corridor" of traffic signals ahead of it, and
eases signals back to normal timing after it passes — instead of the abrupt
detect-and-snap-back behavior of existing reactive Emergency Vehicle Preemption
(EVP) systems.

This is a simulation (not a hardware integration): it compares four control
modes on the same scenario — no preemption, naive reactive, corridor without
recovery, corridor with recovery — and reports ambulance transit time,
background-traffic delay and cross-traffic wait.

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

.venv/bin/python demo.py                     # four-mode comparison table + charts in outputs/
.venv/bin/python -m metrics.sweep --seeds 24 # multi-seed means, 95% CIs, parameter sweeps
.venv/bin/python -m pytest                   # 144 tests
.venv/bin/python demo.py --backend sumo      # the same comparison on SUMO (outputs/sumo/)
.venv/bin/python -m api.export               # writes frontend/data/sample.js (see below)
.venv/bin/python -m api.server               # http://127.0.0.1:8000: the frontend + JSON API
```

Individual runs: `python -m simulation.run_baseline [--mode naive]`,
`python -m simulation.run_corridor [--no-recovery]`. Run everything from the repo root.

**SUMO.** Every entry point takes `--backend sumo` (default `python`). SUMO is installed by
`requirements.txt` as a pip wheel, so no separate install is needed. Add `--gui` to a single run to watch it
in `sumo-gui` (on macOS the GUI may need XQuartz; not verified here). The routing, ETA, corridor and recovery
code is the same on both back-ends; SUMO replaces only the vehicle physics.

## What the numbers say (24 seeds, 80 background vehicles)

| Mode | Transit (s) | Against no preemption | Worst wait at any signal (s) |
| --- | --- | --- | --- |
| No preemption | 300.4 ± 7.1 | reference | 26 |
| Naive reactive | 260.7 ± 7.4 | −39.7 ± 7.9 | 39 (unbounded by design) |
| Corridor, no recovery | 257.8 ± 5.3 | −42.6 ± 8.6 | 41 (bounded: 26 + max hold) |
| Corridor + recovery | 257.6 ± 5.4 | −42.8 ± 8.8 | 41 (bounded) |

Any preemption saves the ambulance about 14%. In this simulator the predictive corridor is
**not** distinguishable from the naive reactive baseline on transit time (paired difference
−3.0 ± 4.9 s), it adds about 0.6 s of average background delay, and recovery shows no
measurable benefit. What the corridor does guarantee, and naive does not, is the cross-traffic
bound. See [docs/RESULTS.md](docs/RESULTS.md) for the sweeps and why.

On SUMO (96 seeds, ambulance leaving into running traffic) any preemption saves about 25%. The predictive
corridor is about 3 s *slower* than a well-tuned reactive controller and ties it when its hold cap is matched;
it wins only against a reactive controller left mistuned for long signal cycles, and under heavy queues it stays
bounded where naive preemption turns worse than none. Recovery shows no measurable effect. See the SUMO sections
of [docs/RESULTS.md](docs/RESULTS.md).

## Layout

```text
├── network/      # synthetic grid, signals, stop-line queues, SUMO network export
├── simulation/   # engine (one tick loop, four RunModes), Scenario, background traffic, SUMO engine
├── core/         # router, ETA predictor, corridor coordinator, recovery
├── metrics/      # per-run metrics, CIs, multi-seed sweeps, ETA accuracy
├── viz/          # matplotlib charts (comparison, red/green Gantt, ETA, sweeps)
├── api/          # replay exporter + stdlib JSON/static server
├── frontend/     # replay UI: index.html + app.js, Cobalt theme, light/dark (see its README)
├── tests/        # pytest suite
└── docs/         # build plan, decisions, results, report chapters, report status
```

## Start here

- [CLAUDE.md](CLAUDE.md) — project brief. [docs/BUILD-PLAN.md](docs/BUILD-PLAN.md) — steps and status.
- [docs/DECISIONS.md](docs/DECISIONS.md) — architecture and modelling decisions.
- [docs/report/](docs/report/README.md) — the project report (Chapters 1 to 12), and [docs/REPORT-STATUS.md](docs/REPORT-STATUS.md) — what is left.
- [docs/report/](docs/report/) — report chapters. [docs/MENTOR-PREP.md](docs/MENTOR-PREP.md) — mentor brief.
