# Chapter 12 – Conclusion

## 12.1 Problem Addressed

Emergency Vehicle Preemption today is reactive: a signal learns of the ambulance when it is a few hundred metres away, flips green at once, and snaps back to its cycle when the vehicle has passed (Chapter 1). The project asked whether a system that **predicts** the ambulance's arrival at every junction ahead, **coordinates** a green corridor with a bound on the harm to cross traffic, and **eases** signals back afterwards does better than that.

**The short answer, after testing it on two traffic models, is: not on speed, but yes on safety and on tuning.** Any preemption helps the ambulance by about a quarter of its trip. A well-tuned reactive controller is as fast as the predictive corridor, and the corridor does not beat it in any setup we tried. Graceful recovery made no measurable difference. What the corridor does provide, and the reactive controller does not, is a **guaranteed, configurable limit on how long cross traffic waits**, and behaviour that stays sensible when the signal plan changes without anyone re-tuning a detection distance. Section 12.5 gives the evidence; 12.6 states what that means for the objectives set in Chapter 1.

## 12.2 Software Developed

A simulation system in Python: a signalised grid with stop-line queues and background traffic; a shortest-time router that re-routes; a per-junction arrival predictor; a corridor coordinator; a recovery manager; and one engine that runs four control modes (no preemption, naive reactive, corridor without recovery, corridor with recovery) on identical scenarios. Vehicle movement can come from either of two interchangeable back-ends: the built-in simplified model (fast, used for the interface and most tests) or **SUMO**, the standard open-source traffic simulator, driven through its `traci` interface (Chapter 8.3). Both back-ends are controlled by the same single hook, so the algorithms under test are the same code on either. Around the engine: multi-seed statistics with paired differences, parameter sweeps, charts, a local HTTP service, and a browser interface that replays runs, compares modes and inspects junctions (Chapters 6 and 8).

## 12.3 SDLC Model Used

Iterative and incremental development with an evaluation at the end of each iteration (Chapter 3). Five iterations were completed; four evaluations (a readiness audit, a code review, an experiment on the model, and an experiment on SUMO) each found defects or untrue claims that a single-pass plan would have shipped. The last one is the most instructive: it found that the project's central hypothesis was largely not supported, and the report was rewritten to say so rather than to defend it.

## 12.4 Testing Performed

**144 automated tests** (33 unit, 33 integration, 19 SUMO, 22 system, 37 specification-derived black-box cases) and a **19-check browser script**, all passing, with **97.1% statement and 94.3% branch coverage** (Chapters 9 and 10). Twenty-three defects were found and fixed, four of them while porting to SUMO, among them three critical ones that mattered to the result: a cross-traffic guarantee that did not hold, signal changes that skipped yellow, and a measurement that compared different sets of vehicles in different modes. SUMO's own checks are independent evidence too: the signal state SUMO displays equals the state the algorithms hold on every tick, and with no background traffic the two back-ends give the ambulance the same trip to within 3%.

## 12.5 Major Results

### The main comparison

SUMO back-end, 5 × 5 grid, 80 background vehicles, ambulance leaving into traffic that is already running, **96 seeds**, mean ± 95% interval (`docs/RESULTS.md`; data in `docs/report/generated/`).

| Mode | Transit (s) | Background delay (s) | Longest non-green wait in a run, mean (s) |
| --- | --- | --- | --- |
| No preemption | 332.2 ± 3.1 | 54.7 ± 0.7 | 26 |
| Naive reactive | 246.6 ± 2.1 | 54.7 ± 0.6 | 38 (not bounded) |
| Corridor, no recovery | 249.1 ± 2.2 | 55.1 ± 0.7 | 39 (bounded) |
| Corridor + recovery | 249.3 ± 2.1 | 55.2 ± 0.7 | 38 (bounded) |

![Corridor against naive reactive, paired by seed, in every setup tested](figures/sumo-paired-vs-naive.png)

1. **Preemption works.** Any preemption saves the ambulance 83 to 86 s of 332 s (about 25%) in this setting, 54 s (18%) with an empty start, and 39 to 162 s across every grid, load, lane and signal setting tried. This matches the 14–50% range reported for deployed systems (Chapter 1.3).
2. **The corridor is not faster than a tuned reactive controller.** Paired by seed, corridor + recovery is **+2.7 ± 2.1 s slower** than naive reactive and adds **+0.5 ± 0.3 s** of average background delay. Across eleven further setups with cycles up to 56 s (one or two lanes, 40 to 200 vehicles, 4 × 4 to 7 × 7 grids, 250 to 600 m blocks, green 12 to 25 s) it was between 0.8 and 5.0 s slower in every one (the 200-vehicle interval is too wide to say). It won on speed only where the reactive controller was mis-tuned (below).
3. **Recovery has no measurable effect** at any setting from zero to four cycles, on either back-end (249.1 s without, 249.3 s with). The literature's figure in Chapter 1.3 (recovery responsible for about 21 points of a 43% delay reduction) was **not reproduced**, and neither was the 43% itself.
4. **Arrival prediction works, and is not the bottleneck.** On SUMO the mean error of the per-junction arrival estimate is 1.2 s in the last 10 s and 3.8 s at 45 to 60 s out (built-in model 0.6 s and 3.5 s), with bias inside ±1 s up to 90 s ahead. The corridor's 60 s horizon sits in the accurate range, so a better predictor has little to gain.
5. **Queue handling is not the bottleneck either.** The ambulance is fully stopped for 3.7 s and queued behind a stopped vehicle for 6.9 s per run, which is the ceiling on what smarter queue handling could recover. A queue-aware early-green rule was implemented and tested; it gave no measurable gain (+1.9 to +3.6 s against +2.7 s) and was removed.

### What the corridor does provide: a guaranteed bound on cross-traffic waiting

The corridor will not hold any direction non-green for longer than the fixed cycle's own stretch plus a configured maximum hold (decision M7). That is a property of the design, enforced in one place and tested, so it can be checked as a promise, not just an average.

![Ambulance transit time and the longest wait at any signal, against signal cycle length](figures/sumo-cycle-length.png)

The longest wait in any single run of 96, for each signal plan, against the stated cap:

| Signal plan | Corridor, worst run (s) | Corridor cap (s) | Naive reactive, worst run (s) |
| --- | --- | --- | --- |
| green 12 s (cycle 30 s) | 33 | 33 | 34 |
| green 20 s (46 s, default) | 41 | 41 | 42 |
| green 25 s (56 s) | 46 | 46 | 84 |
| green 35 s (76 s) | 56 | 56 | 114 |
| green 50 s (106 s) | 71 | 71 | 159 |
| green 35 s, naive trigger 400 m | 56 | 56 | 72 |
| green 50 s, naive trigger 600 m | 71 | 71 | 95 |

The corridor's worst run equals its cap in every row and never exceeds it. Naive reactive preemption has no cap, and exceeds the corridor's by up to 2.2 times at long cycles, and by about 1.3 times even when its detection distance is tuned for the cycle. The bound is also **configurable**: the maximum hold is the one parameter that trades ambulance time for cross-traffic protection, and the trade is smooth: at a 76 s cycle a hold of 15 s costs 15.1 ± 3.1 s against a tuned reactive controller, 25 s costs 0.7 ± 2.0 s, and 35 s or more ties (worst waits 56, 61, 61, 61 s against 62 s for reactive).

### What the corridor does provide: no per-junction tuning

A reactive controller must be told how far away to start reacting. That distance is a property of the signal plan, and it matters:

| Signal plan | Naive reactive, 200 m trigger (s) | Corridor (s) | Corridor − naive | Naive, trigger scaled to the cycle (s) | Corridor − naive (scaled) |
| --- | --- | --- | --- | --- | --- |
| green 20 s (46 s cycle) | 246.6 | 249.3 | +2.7 ± 2.1 | n/a (default is tuned) | n/a |
| green 35 s (76 s cycle) | 308.6 | 265.2 | **−43.3 ± 8.0** | 251.6 (400 m) | +13.7 ± 2.8 |
| green 50 s (106 s cycle) | 357.8 | 293.4 | **−64.4 ± 9.1** | 248.7 (600 m) | +44.7 ± 5.7 |

With the same 200 m trigger that works at a 46 s cycle, the reactive controller loses 43 to 64 s at longer cycles, because a detection distance of about 14 s of driving cannot move a long-cycle signal in time. The corridor, which asks for each junction's green at the ambulance's predicted arrival and so adapts to whatever the cycle is, loses almost nothing. A reactive controller re-tuned for each cycle beats the corridor at its default 15 s hold. So the finding is not "corridor faster", it is **"corridor does not need re-tuning, reactive does"**; the cost of re-tuning is paid by an engineer for every junction with a different plan.

### Under heavy congestion the reactive controller is the one that gets worse

With the ambulance confined to a corridor that carries half of 200 vehicles (re-routing off, so it must drive through the queues), naive reactive preemption on SUMO was **worse than no preemption**: 512.8 s against 422.2 s for the ambulance and about +16 s average delay for background traffic, with waits up to 60 s. The corridor stayed within the noise of no preemption (429.2 s), with its wait capped at 41 s (24 seeds). The built-in model, with less realistic queue discharge, could show only the wait difference. This is the clearest case for the design, and also the one tested with the fewest seeds, so it should be repeated at 96 before it is quoted as a number.

## 12.6 Assessment against the Objectives

The objectives are those written in Chapter 1.4 before any result was known; they were not altered afterwards.

| Objective (Chapter 1.4) | Result |
| --- | --- |
| 1. Reduce ambulance transit time against no preemption | **Met**: −82.9 ± 3.9 s of 332 s on SUMO (about 25%); −42.8 ± 8.8 s on the built-in model |
| 2. Not dramatically worse than no preemption for background traffic, **and measurably better than naive reactive** | **First half met**: +0.5 ± 0.3 s on an average delay of 55 s, small but not zero. **Second half not met**: against naive reactive the corridor is neutral to slightly worse on SUMO (+0.5 ± 0.3 s), and better only where the reactive controller is mis-tuned or the roads are congested |
| 3. Prediction error shrinks over time | **Met** on both back-ends: 8.6 s beyond 120 s ahead down to 1.2 s (SUMO) or 0.6 s (built-in) in the last 10 s |
| 4. Bound the worst-case disruption | **Met**, enforced and tested: the worst of 96 runs equals the cap and never exceeds it, for five signal plans; the reactive baseline exceeds it |
| 5. Automated, reproducible reporting | **Met**: every number and figure regenerates from a command (`python -m scripts.sumo_experiments`, Chapter 11) |

The two **contributions** claimed in Chapter 1.2 fare differently. **Predictive multi-junction coordination** is real and works as designed (accurate arrival estimates, a corridor timed to them), but its measurable value is the bound and the tuning-free behaviour, not speed. **Graceful recovery** shows no measurable benefit in this model at any setting; this is a negative result and is reported as one.

## 12.7 Limitations

- **A simplified world, twice.** The built-in model has no car-following or lane changing. SUMO adds both, but on **single-lane roads** for the main results (a two-lane run agreed with them), so the ambulance cannot overtake or use blue-light yielding, which is where predictive timing might gain most. Background traffic is synthetic and not calibrated to any real city.
- **One kind of network.** Every result comes from signalised square grids of identical junctions. Importing a real road network (OpenStreetMap) was **not done**: it would need a general signal and approach model, not a data import (`docs/DECISIONS.md`, D2). Grid size, block length and signal timing were varied instead.
- **The reactive baseline is our own reading** of how existing systems behave (a trigger distance and an instant reset), not a measurement of a deployed product. That the corridor ties a reactive controller *that we tuned* is a statement about our baseline.
- **The central hypothesis was not confirmed.** The literature figure of a 43% reduction in background delay was not reproduced, nor was the 21 points attributed to recovery. Possible reasons are a traffic model too different from the one in that research, background traffic that does not queue enough behind the corridor, or the effect not existing in this setting; we did not distinguish between them.
- **Statistical limits.** The congested-corridor result rests on 24 seeds. Seeds are repeatable but the SUMO driving noise is seeded, so runs are not independent of the control mode. Several of the setups in 12.5 have intervals that include zero.
- **Testing limits.** The SUMO back-end's graphical mode (`--gui`) has not been tested; the interface was driven only with Chrome; performance was measured on one machine; no dependency vulnerability scan was run; test code was reviewed by the same people who wrote the program. Coverage of the SUMO engine is 90.8% (the uncovered lines are start-up retries, the GUI option and clean-up error paths).
- **Process limits.** The team's task allocation is not recorded in the repository (Chapter 7.4).

## 12.8 Future Scope

Ordered by how much they would change the conclusion:

1. **Multi-lane roads with an overtaking ambulance and blue-light yielding on SUMO.** This is the setting most likely to give prediction something to do, and the one the present model leaves out.
2. **Repeat the congested-corridor experiment at 96 seeds** and with several background-traffic densities, because it is the strongest evidence for the corridor and the least well powered.
3. **Calibrate to a real network and real signal plans**, which needs the general junction and approach model described under D2 before OpenStreetMap data can be used.
4. **Revisit recovery** with a model that lets queued vehicles discharge in a way that depends on the phase they were held in, since this model gives recovery nothing to improve.
5. Run the tests and the experiment script in continuous integration (Chapter 11.5), and verify the SUMO graphical mode.
