# Results (simulation v3 plus the arterial experiment)

Reproduce: `python -m metrics.sweep --seeds 24` (writes `outputs/sweep_results.json`).
Scenario: 5×5 grid, 400 m edges, 20 s green / 3 s yellow, 80 background vehicles,
ambulance J0_0 → J4_4, 24 seeds; every mode runs the identical traffic per seed.
Values are means ± 95% CI. "Longest non-green" is the longest stretch any signal showed
red or yellow to one direction (mean over seeds, then the worst single run).

## Main comparison

| Mode | Transit (s) | Avg bg delay (s) | Longest non-green (s), mean / worst |
| --- | --- | --- | --- |
| No preemption | 300.4 ± 7.1 | 68.3 ± 1.6 | 26.0 / 26 |
| Naive reactive | 260.7 ± 7.4 | 68.1 ± 1.6 | 36.5 / 39 |
| Corridor, no recovery | 257.8 ± 5.3 | 68.5 ± 1.7 | 38.9 / 41 |
| Corridor + recovery | 257.6 ± 5.4 | 68.7 ± 1.7 | 36.2 / 41 |

Paired by seed: corridor + recovery against naive reactive is **−3.0 ± 4.9 s** on transit
(not distinguishable) and **+0.6 ± 0.3 s** on average background delay (borderline worse).
Recovery against no recovery: −0.1 ± 0.9 s transit, +0.2 ± 0.2 s delay.

## Findings

1. **Preemption works**: −40 to −43 s (about 14%) for the ambulance in any mode.
2. **The predictive corridor does not beat the naive reactive baseline here.** Transit is
   statistically tied at every load tested (20–200 vehicles) and the corridor adds about
   0.6 s of average background delay. The reactive trigger distance matters little
   (100 m: 272 s, 200–400 m: 261–263 s).
3. **The cross-traffic bound now holds.** The corridor refuses any shift that would let a
   signal show a non-green to one direction longer than the fixed cycle's own stretch plus
   `max_hold`. The worst single run in the sweep equals that cap and never exceeds it:
   31, 36, 41, 46 s for holds of 5, 10, 15, 20 s (cap = 26 + hold). The naive baseline is
   deliberately unbounded and reaches 39 s at a 200 m trigger and 49 s at 400 m.
4. **`max_hold` is the one parameter that visibly matters**: 5 s → 277.6 s transit,
   10 s → 263.5 s, 15 s → 257.6 s, and nothing further past 15 s.
5. **Recovery shows no benefit** on delay or transit at any setting (0 to 4 cycles). The
   brief's literature claim (recovery recovers ~21% of delay) is not reproduced; this model
   is probably too insensitive to show it.
6. **Eased shifts trade ambulance time for fairness**: a rate of 0.25 s per s gives 263.2 s
   transit with a 35 s worst wait; 0.1 s per s gives no benefit (299.6 s).
7. **The advantage shrinks with load**: −67 s at 20 vehicles to −23 s at 140–200.
8. **ETA prediction works**: mean absolute error 0.5 s at arrival, 1.0 s at 10–20 s out,
   3.5 s at 30–45 s, 6.9 s at 60–90 s (corridor mode, seed 42).

## Arterial-demand experiment (is the tie caused by the model?)

Random-walk background traffic never queues on the ambulance's path, so an early green has little to clear. `Scenario.arterial_share` makes that fraction of the traffic drive the ambulance's own corridor (in its direction, spawning over 120 s) and the experiment turns **re-routing off**, so the ambulance has to go through the queues it meets. 24 seeds each.

200 background vehicles:

| Arterial share | No preemption (s) | Naive (s) | Corridor + recovery (s) | Corridor − naive, transit | Corridor − naive, delay | Worst wait, naive / corridor |
| --- | --- | --- | --- | --- | --- | --- |
| 0% | 329.9 | 305.0 | 305.5 | +0.5 ± 2.3 | +0.16 ± 0.22 | 44 / 41 |
| 25% | 487.4 | 475.5 | 469.4 | −6.1 ± 7.8 | −0.10 ± 0.47 | 49 / 41 |
| 50% | 622.1 | 604.0 | 597.5 | **−6.5 ± 4.0** | **−0.56 ± 0.30** | 50 / 41 |
| 80% | 778.0 | 763.2 | 760.7 | −2.5 ± 4.3 | −0.61 ± 0.54 | 56 / 41 |

80 background vehicles:

| Arterial share | No preemption (s) | Naive (s) | Corridor + recovery (s) | Corridor − naive, transit | Corridor − naive, delay | Worst wait, naive / corridor |
| --- | --- | --- | --- | --- | --- | --- |
| 0% | 307.9 | 260.8 | 260.6 | −0.2 ± 2.6 | +0.55 ± 0.38 | 39 / 41 |
| 25% | 350.7 | 332.2 | 333.0 | +0.8 ± 6.3 | +0.31 ± 0.69 | 40 / 41 |
| 50% | 399.7 | 391.6 | 390.8 | −0.8 ± 1.7 | −0.20 ± 0.71 | 47 / 41 |
| 80% | 473.2 | 463.1 | 460.2 | −2.9 ± 7.3 | −0.98 ± 1.21 | 50 / 41 |

**Reading it.** In one cell of eight (200 vehicles, half on the corridor) the corridor is faster than naive reactive by 6.5 ± 4.0 s (about 1%) and also delays background traffic 0.56 ± 0.30 s less; both intervals exclude zero. The sign favours the corridor in six of eight transit comparisons but the other intervals include zero, and with eight comparisons one nominally significant cell is modest evidence. The unambiguous result is the wait: naive's worst wait climbs from 44 s to 56 s as arterial demand grows, while the corridor's stays at its cap of 41 s. Under heavy demand the ambulance is stuck in the same queues (it cannot overtake in this model), so preemption of any kind helps little; with re-routing on, it drives around the congestion and the modes tie again. SUMO, with realistic car-following, is the next test; its results are in the section below.

## The same experiments on SUMO (D1 phase 2)

Reproduce: `python -m metrics.sweep --seeds 24 --backend sumo` (about 9 minutes; writes
`outputs/sweep_results_sumo.json`). Same scenario, demand, seeds and controllers; only the vehicle
physics differ (SUMO 1.28: Krauss car-following, acceleration limits, junction conflicts, real queue
discharge). 0 teleports and 0 unfinished vehicles in every run checked. Background delay here is SUMO's
own `timeLoss` plus insertion delay, so its absolute level is not comparable with the built-in model's; the
comparison between modes is.

| Mode | Transit (s) | Avg bg delay (s) | Longest non-green (s), mean |
| --- | --- | --- | --- |
| No preemption | 301.5 ± 5.9 | 57.1 ± 1.4 | 26.0 |
| Naive reactive | 245.9 ± 3.9 | 56.9 ± 1.4 | 37.6 |
| Corridor, no recovery | 247.5 ± 5.0 | 57.4 ± 1.4 | 39.2 |
| Corridor + recovery | 248.8 ± 5.7 | 57.4 ± 1.5 | 36.5 |

Paired against no preemption: naive −55.6 ± 7.6 s, corridor + recovery −52.8 ± 8.8 s on transit; background
delay −0.2 ± 0.4 s and +0.3 ± 0.6 s (both indistinguishable from zero).

**What carries over from the built-in model.** (1) Any preemption helps the ambulance, more so here: about
18% against 14%. (2) The predictive corridor is not better than naive reactive on transit; it is about 3 s
slower (paired, 96 seeds: next section). (3) Recovery has no
measurable effect at 0 to 4 cycles (247.5 to 248.9 s). (4) The cross-traffic bound holds: the corridor never
exceeds 26 + hold seconds. (5) `max_hold` is the parameter that matters: 5 s → 282.8 s, 10 s → 252.5 s,
15 s → 248.8 s, flat beyond 20 s.

**What is new.** With the ambulance confined to the corridor (arterial demand, 200 vehicles, re-routing off)
and heavy queues (50% and 80% of traffic on the corridor), naive reactive preemption is *worse than doing
nothing* for the ambulance (512.8 vs 422.2 s at 50%; 585.1 vs 530.1 s at 80%) and for background traffic
(+16 s and +23 s average delay), with waits up to 60 s. The bounded corridor stays within the noise of no
preemption (429.2 s; 537.8 s) with its wait capped at 41 s. So the corridor's case on SUMO rests on safety
under congestion, not on speed: the built-in model could only show the wait difference. At 25% corridor
share the corridor is nominally ahead of both (337.1 ± 16.3 against 355.8 ± 10.9 and 352.4 ± 32.6) but the
intervals overlap. The literature figure of a 43% delay reduction from proactive preemption is not reproduced.

**Validity checks.** With no background traffic the two back-ends give the ambulance the same trip to within
3% (230 vs 235 s for the corridor, 304 vs 307 s without preemption; `tests/test_sumo.py`). SUMO displays
exactly the signal state the grid model holds on every tick, and no collisions or emergency braking occurred
in the runs inspected. **Caveats:** single-lane roads, so the ambulance cannot overtake or use blue-light
yielding; SUMO's random driving imperfection (sigma 0.5) is seeded, so runs are repeatable but not
independent of the mode; one network; no calibration against real traffic.

## SUMO, higher power and sensitivity

The 24-seed SUMO result above could not separate the corridor from naive reactive (95% intervals of about
±5 s on a gap of a few seconds). The experiments below add power (96 seeds), pair every mode against naive
reactive as well as against no preemption (`transit_vs_naive` in `metrics/sweep.py`), and vary the setup.
Reproduce with `python -m scripts.sumo_experiments {headline|robustness|cycle|hold|eta}` (1 to 5 minutes
each on ten cores), then `... figures`. The cells below are scripted runs of `compare_modes` over the
`Scenario` knobs named in each heading. Raw numbers are tracked in `docs/report/generated/`
(`sumo-headline.json`, `sumo-robustness.json`, `sumo-cycle.json`, `sumo-hold.json`, `sumo-eta.json`) and the
figures in `docs/report/figures/sumo-*.png`.

### Measurement fixes

- **More seeds** is what worked. 24 → 96 seeds roughly halved the intervals.
- **Driver imperfection off** (`sumo_sigma=0`) did **not** help: the paired corridor-vs-naive interval at 24 seeds
  went from ±3.2 s to ±3.8 s. The noise is the traffic draw and signal interactions, not SUMO's random numbers.
  The default stays 0.5.
- **Warm-up** (`ambulance_depart_s=60`, `spawn_window_s=120`: demand spread over two minutes, ambulance leaves
  into traffic already running) is a more realistic and harder setting. No preemption gets slower (332 vs 300 s)
  because the ambulance meets standing queues, so preemption saves more (−83 s, 25%, against −54 s).

96 seeds, paired by seed (negative = faster than the comparison mode):

| Setup | No preemption (s) | Naive reactive (s) | Corridor + recovery (s) | Corridor vs naive, transit | Corridor vs naive, avg bg delay |
| --- | --- | --- | --- | --- | --- |
| Cold start | 300.3 ± 2.8 | 246.2 ± 1.7 | 249.1 ± 2.2 | **+2.9 ± 1.6 s** | +0.8 ± 0.3 s |
| Warm-up | 332.2 ± 3.1 | 246.6 ± 2.1 | 249.3 ± 2.1 | +2.7 ± 2.1 s | +0.5 ± 0.3 s |

With enough seeds the corridor is **slightly slower than naive reactive** and slightly worse for background
traffic (both intervals exclude zero in the cold start). Recovery still shows nothing: 249.2 s without,
249.1 s with.

### Is the ETA prediction the problem? No.

ETA error on SUMO (12 seeds, warm-up, corridor + recovery) is close to the built-in model's and nearly
unbiased: mean absolute error 1.2 s at 0 to 10 s lead, 3.8 s at 45 to 60 s, 4.5 s at 60 to 90 s, 8.6 s beyond
120 s (built-in: 0.6, 3.5, 4.7, 8.6 s); bias within ±1 s inside 90 s. The corridor's 60 s horizon sits in the
accurate range, so a better predictor has little to gain.

### Is queue blocking the problem? Not enough to matter.

Per run the ambulance is fully stopped for 3.7 s and queued behind a stopped vehicle for 6.9 s in total, so
that is the ceiling on what queue handling can recover. A queue-aware lead (turn the signal green early by
the discharge time of the vehicles queued at the stop line) was implemented and tested at 1, 2 and 3 s per
queued vehicle: corridor vs naive +2.1 ± 2.0, +1.9 ± 2.1, +3.6 ± 2.4 s against +2.7 ± 2.1 s without it. No
measurable gain, so it was **removed**, not kept as an option.

### Does the picture hold across setups? (48 seeds, warm-up; corridor + recovery against naive reactive)

| Setup | Naive vs none (s) | Corridor vs naive, transit (s) | Corridor vs naive, bg delay (s) |
| --- | --- | --- | --- |
| Baseline (1 lane, 80 vehicles) | −80.4 ± 6.0 | +1.9 ± 3.4 | +0.8 ± 0.4 |
| 2 lanes per road | −91.4 ± 4.6 | +2.4 ± 1.8 | +1.2 ± 0.3 |
| 40 vehicles | −97.9 ± 2.1 | +1.9 ± 1.3 | +0.6 ± 0.5 |
| 140 vehicles | −74.8 ± 7.3 | +4.0 ± 3.8 | +0.5 ± 0.4 |
| 200 vehicles | −62.1 ± 13.9 | +0.8 ± 12.6 | +0.2 ± 1.4 |
| 4×4 grid | −53.9 ± 4.2 | +4.6 ± 3.6 | +0.9 ± 0.6 |
| 7×7 grid | −161.9 ± 4.7 | +2.5 ± 1.4 | +0.2 ± 0.2 |
| 250 m blocks | −63.0 ± 5.7 | +3.5 ± 2.4 | −2.0 ± 0.5 |
| 600 m blocks | −61.1 ± 7.8 | +2.3 ± 2.0 | −0.1 ± 0.3 |
| Green 12 s (cycle 30 s) | −38.7 ± 5.3 | +3.1 ± 2.3 | +0.4 ± 0.2 |

In every one of these ten setups the corridor is 1 to 5 s behind naive reactive (the 200-vehicle interval is too
wide to say). Preemption itself helps the ambulance by 39 to 162 s in all of them.

### The one place the corridor wins: long signal cycles

96 seeds, warm-up. "Naive" is the reactive baseline at its default 200 m trigger unless stated.

| Green / cycle | None (s) | Naive (s) | Corridor (s) | Corridor vs naive (s) | Worst wait: none / naive / corridor (s) |
| --- | --- | --- | --- | --- | --- |
| 12 s / 30 s | 285.0 | 248.3 | 251.4 | +3.1 ± 1.9 | 18 / 25 / 29 |
| 20 s / 46 s (default) | 332.2 | 246.6 | 249.3 | +2.7 ± 2.1 | 26 / 38 / 38 |
| 25 s / 56 s | 344.1 | 250.2 | 255.3 | +5.0 ± 3.1 | 31 / 49 / 44 |
| 35 s / 76 s | 329.2 | 308.6 | 265.2 | **−43.3 ± 8.0** | 41 / 81 / 56 |
| 50 s / 106 s | 376.2 | 357.8 | 293.4 | **−64.4 ± 9.1** | 56 / 149 / 70 |
| 35 s, naive trigger 400 m | 329.2 | 251.6 | 265.2 | +13.7 ± 2.8 | 41 / 62 / 56 |
| 50 s, naive trigger 600 m | 376.2 | 248.7 | 293.4 | +44.7 ± 5.7 | 56 / 78 / 70 |

At long cycles a reactive controller with a 200 m trigger (about 14 s of warning) cannot move the signal far
enough in time, and it is also the less safe one (149 s worst wait at a 106 s cycle). That is the predictive
corridor's genuine advantage over *that* baseline. But a reactive controller whose trigger is scaled to the
cycle (400 m, 600 m) beats the 15 s-capped corridor, at only a slightly longer worst wait. Raising the corridor's
cap closes it (green 35 s, 90 s horizon, naive at 400 m, corridor vs naive): hold 15 s **+15.1 ± 3.1**, 25 s
+0.7 ± 2.0, 35 s −0.6 ± 2.3, 50 s −1.5 ± 1.6, with worst waits of 56, 61, 61, 61 s against naive's 62 s.

### What this adds up to

1. **Preemption is clearly worth doing**: 39 to 162 s saved depending on setup, 25% in the main one.
2. **Predictive coordination does not beat a well-tuned reactive controller on ambulance time** in any setup
   tested; it ties it when its hold cap is set to match, and trails it by about 3 s at the default settings.
   The 43% literature figure for proactive preemption is not reproduced.
3. **What the corridor does deliver**: a hard, configurable bound on cross-traffic waiting, a controller that
   needs no per-intersection tuning of a detection distance (reactive needs the trigger scaled to the cycle),
   and robustness where reactive is mis-tuned. Under heavy arterial queues (earlier section) naive is the one that
   becomes worse than no preemption.
4. **Recovery has no measurable effect** on either backend, at any setting. This is a negative result for
   the project's second contribution as modelled here.

Not done: real OSM networks. The model assumes a grid with a two-axis signal at each junction, so a real network
needs a general signal and approach model (a redesign, not a drop-in import); grid size, block length and
signal timing were varied instead. ETA error was measured with the ambulance mostly un-delayed; the 60 s
horizon is untested beyond what the table shows. Single seed families per cell; SUMO calibration to real traffic
was not attempted.

## Model rules that shape these numbers

- The ambulance does not count itself as congestion (M1); delay is measured on every
  vehicle until the run ends (M2); stop-line queues drain at 2 s per vehicle (M3).
- Shifts are anchored to the junction's current shift so a jittering ETA cannot flip it (M4).
- **Every shift write is guarded (M6):** a signal may only go green → yellow → red → green.
  A change that would skip a yellow is applied as far as is legal and finished once it is.
- **Corridor modes are starvation-bounded (M7);** naive reactive is not, by design.
- **The route is recomputed (M8)** each time the ambulance enters a road, and switched when
  the remainder is at least 10% faster at current speeds.

## Limitations

- No all-red interval or minimum green; yellow is enforced but nothing else of a controller.
- Vehicles interact only through queue order and a density-based speed.
- Background vehicles random-walk; there is no arterial demand.
- One network. Re-routing exists but is only checked at junctions.
- The thesis (predictive beats reactive on ambulance time) is supported only weakly on the built-in model (one
  heavy-demand setting of eight) and not at all on SUMO, where naive reactive is as fast or faster. What the
  corridor reliably adds on both is the bounded cross-traffic wait, which matters under queueing (SUMO section).
- SUMO runs use single-lane roads and one network; see the SUMO section for caveats.
