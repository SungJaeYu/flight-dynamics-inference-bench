# Experiment protocol

[Overview](../README.md) · [Report](Flight-Dynamics-Inference-Bench.pdf) · [Data tables](../results/README.md)

## Task and clock

One simulated fixed-wing aircraft, one measurement at a time. Estimate the aircraft family, total mass in kg, lift, total engine thrust and drag in N at the instant shown. The estimator may use its preceding observations and answers within this flight. It receives no answer key, demonstrations or accuracy feedback.

1. Start a fresh process, thread, working directory and configuration directory.
2. Supply the instructions and one observation. The model may return one current estimate through the commit tool.
3. Validate the fields, timestamp the reply, append the record and flush it to disk.
4. Only then release the next observation. Close the session after its final estimate.

This is a lockstep replay. The simulated clock pauses during inference. Latency includes transport and service time. Initial CLI startup is measured separately. Latency never changes the accuracy criterion.

## Design

| Group | Conditions | Sessions | Estimates | What changes |
|---|---:|---:|---:|---|
| Main | 240 | 1,200 | 15,600 | 60 paths × four reasoning levels |
| Reset | 144 | 720 | 2,640 | 12 paths × three shorter histories × four levels |
| Sensor | 96 | 480 | 2,400 | Velocity representation and noise |
| Weather | 51 | 255 | 1,275 | Flight conditions and reasoning effort |
| Prompt | 90 | 450 | 2,250 | Instructions and information supplied |
| Total | 621 | 3,105 | 24,165 | Five fresh runs per condition |

The four effort settings were low, medium, high and xhigh. [Plan](../data/plan.csv) job IDs are strings. Retain leading zeros. Join each row to [stimuli](../data/stimuli.csv) using `stream@t`, where `t = start + step × i` and `0 ≤ i < count`. The prompt key is the first 12 hexadecimal digits of its SHA-256 digest. The CLI adds the fixed tool instructions in `POST` in [runner.py](../experiment/runner.py). Job identifiers and the reference table never enter the estimator prompt.

### Main and Reset

Main gives local east, north and up position (m) and ground velocity (m/s) as text at 0, 10, …, 120 s. Gaussian noise has a per-axis standard deviation of 10 m and 1 m/s respectively. Values are rounded to 0.1 m and 0.01 m/s. Each path uses one noise draw shared across repeats and effort levels.

- **Grid, cases 0–29.** A coordinated, level point mass starts at 93 m/s on a 25° course. Five speed schedules cross six turn schedules. Acceleration is zero or ±0.4 m/s², with changes of sign at 60 s in the last two schedules. Courses are straight, turn right by 15°, 30°, 60° or 90° per 24 s, or alternate right and left by 45° every 12 s. Mass is fixed at 2,200 kg. There is no aircraft identity.
- **JSBSim, cases 30–59.** [Thirty aircraft models](../data/aircraft.csv) each have one assigned path and load. Displayed time zero is simulator time 1 s. Velocities use a backward displacement over 0.2 s. Labels use the exact matching simulator sample, including changing mass, wind-axis lift and drag, and thrust summed across engines. The maneuver or gust follows a 96 s lead-in. Ten of the 13 readings precede it. Aircraft, maneuver and load effects are confounded.
- **Reset.** A new session sees the final 1, 3 or 7 observations. Main supplies the 13-observation comparison. All four histories end at the same measurement at 120 s. Only that final answer is scored for this comparison. The six Grid paths and six JSBSim paths are also reported separately. History length includes the model's own earlier answers.

### Sensor, Weather and Prompt

Each session receives samples at 1, 7, 13, 19 and 25 s. Images show the current point in horizontal and time–height views. Only one new image is supplied per step.

- **Sensor.** P gives position alone. S adds horizontal speed, R radial velocity and V three ground-velocity components. Suffix 0 means clean and 1 means noisy. All 30 paths compare P1 with V1. Six also cover all eight combinations. Radial velocity is positive away from the specified fixed sensor. This is a synthetic measurement model.
- **Weather.** Three aircraft cross level flight, extra load, climb, descent, right turn, headwind, tailwind, gust, high altitude, hot/low pressure and cold/high pressure. All 33 conditions use images at low effort. The right-turn and gust cases also use the other effort levels. Only 24 distinct image sequences remain at this resolution. Level and loaded flights match pixel for pixel within each of the three aircraft. In case 31 the Cessna 310 had only one engine running. The [sensitivity check](../results/weather_sensitivity.csv) excludes that aircraft from both sides of the cold versus level comparison.
- **Prompt.** A supplies an image. B adds flight-mechanics guidance. C adds numerical position and velocity to B. D adds atmosphere and wind to C. E adds the aircraft identity to C. F includes both additions. Six paths cover A–F, while all 33 compare A with F. A versus F changes several factors together. E and F are excluded from aircraft scoring.

## Scoring

The reference is the [instantaneous state](../data/reference.csv). Grid uses the new command at a switch. The relative error is 100 × |estimate − reference| / reference. Mean absolute percentage error can exceed 100% by a large margin when a light aircraft is mistaken for a heavy one. The report shows medians too.

- A hit is within 20% inclusive. The [threshold table](../results/convergence.csv) also reports 10% and 30%. A joint hit requires all four quantities on one observation. A family hit uses the [fixed alias table](../experiment/aircraft.py). Unmatched answers count as misses. The family criterion allows some variants.
- First hit is the earliest qualifying observation. Confirmation is the third consecutive qualifying observation. A miss breaks the streak. Times are medians **among successful sessions**. The rate denominator includes unsuccessful sessions. A median can fall between ticks. First and confirmed medians may refer to different subsets.
- For mean errors, average over time within a path and then equally over matched paths within each round. Report sample SD and approximate 95% t intervals from five round means using a multiplier of 2.776445 divided by √5. Paired changes use the same paths and rounds. These intervals assume independent, approximately normal round means. They quantify run variation on fixed inputs. They do not describe variation across new flights or independent noise draws. Comparisons are exploratory.

## Numerical controls

For still air, level coordinated flight and thrust along the velocity, let V be horizontal speed and ψ the course. Backward differences over two successive observations estimate the derivatives.

- Lift per mass is √(g² + (V · dψ/dt)²).
- Excess thrust per mass is (T − D)/m = dV/dt.
- With air density, area, mass and drag polar supplied, Q = ρV²S/2, D = C₀Q + kL²/Q and T = D + m · dV/dt.

Scaling m and C₀ by c, dividing k by c and scaling thrust by c leaves the trajectory invariant. [baseline.py](../baseline.py) checks c = 1.5 for all 360 measured pairs. Absolute forces from this control use privileged parameters. The report compares models without those parameters using ratios formed from each model reply. Astra can use more history than the two-sample baseline.

## Reproduction

Python 3.12 was used for the published artifacts. From the repository root, install [the pinned packages](../requirements.txt) in a virtual environment for the optional simulation and transport tests. The image renderer requires DejaVu Sans Mono. Font or rasterizer changes can invalidate the pixel checksums.

```bash
python -m pip install -r requirements.txt
python simulator/long.py
python simulator/verify.py
python experiment/frameset.py
python -m unittest discover -s experiment -v
python experiment/probe_frames.py
```

The simulator commands regenerate and compare the 780 Main observations and instantaneous labels. The auxiliary paths are frozen tables. The renderer verifies 330 RGB image digests. The API tests use a local WebSocket stub. The last command requires Codex CLI and uses a loopback mock with no login. It checks text, image and mixed turns, including whether future observations or instructions planted in the temporary workspace appear. The mock may report missing model metadata because it serves no model catalog.

### Optional live evaluation

The reported run requested `gpt-6.3-astra` through Codex CLI. The public CLI adapter executes one condition and repetition at a time. Use `python experiment/runner.py --job 085` to preview a condition. Adding `--live` sends the benchmark input to the model provider and uses account capacity. It requires a compatible CLI, model access and a file-backed CLI login. The runner links the existing login into a temporary profile, keeps user configuration and memories disabled, and uses a dedicated local tool. CLI defaults and account authentication are shared. Model builds, sampling and server state are uncontrolled.

The reported experiment randomized order within blocks and used up to 12 concurrent sessions. A total of 166 starts with unavailable model metadata were discarded before any estimate and rerun from the beginning. Repeats started from fresh threads. The first observation returned identical values for all four quantities on all five runs in 0 of 621 conditions. Output variation alone cannot establish whether a service retained context.

Use `--rep 1` through `--rep 5` with distinct output records. After a complete session, `python experiment/score_cli.py --job 085 --rep 1` verifies the observation hashes and prints per-tick scores. The runner refuses to overwrite existing records. Keep the ignored runs directory local.

The optional [API adapter](../experiment/isolated.py) uses a separate WebSocket for each job. Its dry run needs no key. Live mode requires an explicit model, job or group, API credentials and `--live`. It may incur charges. [score_api.py](../experiment/score_api.py) scores a directory and can compare paired directories. This transport differs from the reported CLI experiment.

The public files allow independent analysis of the aggregate tables and new experiments. Individual model replies and session metadata are withheld, so the published model scores cannot be independently recomputed from raw replies.
