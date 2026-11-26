# Architecture & Tech-Stack Decisions

Log of decisions that materially shape the codebase. Anything here was chosen by
the project owner, not assumed by default — see [CLAUDE.md](../CLAUDE.md) §4 for
the candidate options each decision was drawn from.

Status: **D1–D3 decided** (2026-08-20). D4 deferred, non-blocking. **M1–M10** (modelling decisions) added with simulations v2 to v4.

## D1 — Simulation engine

- **Options considered**: SUMO + `traci` (full-featured microscopic traffic
  simulator with real signal-phase control and OSM import) vs. a custom
  lightweight grid-based simulation in pure Python (simpler, faster to stand up,
  less realistic, no external simulator dependency).
- **Decision**: **Custom Python sim first, port to SUMO later.** Build and
  validate routing, ETA prediction, corridor coordination, and recovery on a
  pure-Python discrete-event grid simulation (no external system dependency).
  Once that logic is proven (Steps 1–7 in
  [BUILD-PLAN.md](BUILD-PLAN.md)), optionally port the same algorithms onto
  SUMO/traci for a more realistic final demo with a real GUI.
- **Rationale**: Fastest path to a working, debuggable scaffold; avoids
  front-loading SUMO's system-level install/setup risk before the core
  algorithms (the actual novel contribution) are even validated. SUMO is added
  later as a realism upgrade, not a blocking dependency for early milestones.
- **Status (phase 2 done)**: the SUMO port exists as `simulation/sumo_engine.py`
  (`SumoEngine`, a subclass of the shared engine; choose it with `Scenario(backend="sumo")` or
  `--backend sumo`). SUMO supplies only vehicle physics; the grid's `Signal` objects stay the single
  control hook and are written to SUMO each tick, and ETA/routing read SUMO's road occupancy back. Installed
  with pip (`eclipse-sumo`, `traci`, `sumolib`), so D3 held and Conda was not needed. Results:
  [RESULTS.md](RESULTS.md), "The same experiments on SUMO". OSM import (D2 phase 2) is still not done.
- **Consequence**: `network/generate_grid.py`, `simulation/*.py`, and `core/*.py`
  are implemented as plain Python/`networkx` first. A `traci`-based variant is a
  later, additive step — not a rewrite, since the module boundaries
  (router / eta_predictor / corridor_coordinator / recovery) stay the same
  regardless of which engine drives the simulation loop underneath.

## D2 — Road network data source

- **Options considered**: purely synthetic grid network (N×N junctions,
  generated in code) vs. a real road-network extract imported via OpenStreetMap
  (`osmnx`).
- **Decision**: **Synthetic grid first, real OSM extract later.** Default to a
  5×5 (configurable) generated grid for all development and algorithm
  validation; `network/osm_import.py` is implemented later as an optional
  addition for a "real city" demo once the algorithm works on synthetic data.
- **Rationale**: Synthetic data is fully controllable and easiest to debug
  (known junction count, known distances, reproducible). Matches D1's
  "prove-it-simple-first" sequencing.

## D3 — Python environment / dependency management

- **Options considered**: `venv` + `pip` + `requirements.txt` (simplest,
  matches the scaffolded repo structure) vs. Poetry (lockfile, stricter
  reproducibility) vs. Conda (useful if SUMO's system-level deps need it).
- **Decision**: **`venv` + `pip` + `requirements.txt`.**
- **Rationale**: Simplest option, no extra tooling ceremony, matches the
  `requirements.txt` already scaffolded in the repo root. Revisit only if/when
  the SUMO port (D1) turns out to need Conda for its system-level dependencies.

## D4 — Version control / remote hosting

- **Options considered**: local git only (already initialized in this repo) vs.
  also pushing to a hosted remote (e.g. GitHub) now.
- **Decision**: Local commits first. A GitHub remote (`origin`) is now configured; pushing is left to the project owner (at the time of writing the recent commits are local only). Non-blocking — ask if/when
  you want that set up.
- **Rationale**: Doesn't affect any implementation work; safe to defer.

## Modelling decisions (simulation v2)

Numbered M, not D, so they do not collide with the D5–D9 diagrams in
[report/Appendix-B-UML-and-DFD.md](report/Appendix-B-UML-and-DFD.md).

- **M1 — The ambulance does not add to edge congestion.** It was slowing itself by
  ~15%, which also hid any difference between modes.
- **M2 — Background delay is measured on the full vehicle population.** The run
  continues until every background vehicle finishes; vehicles still running at the tick
  limit are counted as a lower bound and reported. Previously the sample differed by mode.
- **M3 — Stop-line queues.** Vehicles leave a queue first-in-first-out, one per 2 s
  (`discharge_headway_s`), the ambulance included. Without it a late green costs nothing,
  and reactive preemption cannot be distinguished from predictive.
- **M4 — Shift hysteresis.** `best_shift_for_green` takes the nearest feasible shift to the
  junction's *current* one (`anchor`), not to zero, so an ETA that jitters does not flip a
  junction between opposite shifts.
- **M5 — Optional eased shifts (`slew_rate`).** Off by default (the brief's threshold rule).
  Exposed as a sweep parameter and a frontend control.

- **M6 — Signal safety on every shift write.** A write may not skip a yellow (green→red,
  red→yellow and yellow→green are refused); it is applied as far as is legal and finished on a
  later tick. Checked against what was displayed on the previous tick, which also catches a
  yellow that time had already used up. Applies to all modes, because a real preemption
  controller keeps its clearance interval.
- **M7 — The cross-traffic bound is a bound on waiting, not just on shift.** `max_hold` alone
  allowed a swing from −15 s to +15 s and a ~59 s wait. Corridor modes now refuse any write that
  would leave a signal non-green to one direction longer than `cycle − green + max_hold`. The
  naive reactive baseline is intentionally exempt: it is the unbounded "existing systems" case
  the corridor is compared with (CLAUDE.md 6.5).
- **M8 — Re-routing.** The ambulance's route is recomputed on entering each road and switched
  when the remainder is at least 10% faster at current speeds (CLAUDE.md 6.1). The route can
  therefore differ by mode, so the replay carries one route per mode.
- **M9 — Recovery only for junctions that were shifted,** and a run ends when signals are back on
  schedule, not after an idle recovery timer.

- **M10 — Arterial demand as an experiment, not a default.** `arterial_share` puts a fraction of the
  traffic on the ambulance's corridor; it uses its own random stream so a share of 0 reproduces the
  earlier traffic exactly. The experiment runs with re-routing off, because otherwise the ambulance
  simply leaves the congested road. Results in `docs/RESULTS.md`.
- **T1 — Black-box cases are executable and generate their own result tables.** Expected results come
  from the requirement; where the requirement gives only a rule, the case checks the rule
  (`accept` predicate). `python -m scripts.blackbox_report` writes the table the report quotes.

## Frontend

- **F1 — stdlib `http.server` + vanilla JS/SVG, no build step.** Keeps D3 (pip + venv only);
  `python -m api.export` makes a static sample so the UI also opens from disk.
- **F2 — Cobalt chosen by mock review** (Cobalt, Blueprint and Coral were built as live mocks;
  the other two are in git at `13fcc6b`). Elements taken from the ObsidianUI analytics dashboard:
  good/bad-coloured deltas, rolling figures, presets, a details panel with Esc and focus return,
  status-bar strips (as per-seed bars), CSV export, light/dark. Not taken: sparkline KPI cards
  (they add nothing the readout does not already say), sidebar pages (one screen), the assistant
  composer (needs an LLM backend), and decorative motion (RewampUI cursor gradients, marquees).

---

`requirements.txt` and the module stubs have been updated to match D1–D3.
Step 0 in [BUILD-PLAN.md](BUILD-PLAN.md) is now unblocked — Step 1 (network
foundation) can start.
