# Flight Dynamics Inference Bench

**How much can a flight path tell us about an aircraft's mass and forces?**

**A path alone cannot determine absolute mass.** If an aircraft is 50% heavier and all the forces on it are 50% larger, it can fly the same turn. What can GPT-6.3 Astra recover from motion, and how much does knowing the aircraft model help?

At each step, Astra names the aircraft family and estimates **current** mass, lift, total engine thrust and drag. The simulator waits for the answer before revealing the next measurement.

[Experiment report · PDF](docs/Flight-Dynamics-Inference-Bench.pdf) · [**Watch the narrated demo · 1:11**](docs/Aircraft-Inference-EN.mp4) · [English subtitles](docs/Aircraft-Inference-EN.srt) · [Original 19-second clip](docs/replay.mp4) · [Interactive replay](index.html) · [Protocol](docs/PROTOCOL.md) · [한국어 요약](docs/README.ko.md)

[![JSBSim results for 600 sessions. All four quantities were within 20% at least once in 9.2% of sessions and three times in a row in 7.2%.](docs/overview.png)](docs/Flight-Dynamics-Inference-Bench.pdf)

## How often did all four estimates agree with the simulator?

Astra saw noisy position and velocity every 10 seconds from 0 to 120 s. We used 30 JSBSim paths, one per aircraft model, with four reasoning settings and five runs per setting. These **600 sessions reuse the same 30 paths and noise samples**. A joint hit requires all four estimates to be within 20% of their reference values at the same instant.

| Sessions out of 600 | At least once in 13 readings | Three in a row | At 120 s |
|---|---:|---:|---:|
| Mass alone | 108 | 70 | 101 |
| All four quantities | 55 | 43 | 21 |
| All four and the correct family | **8** | **6** | **2** |

The [three counts](results/convergence.csv) overlap. A session can meet the threshold early and miss at the end. The [full study](docs/Flight-Dynamics-Inference-Bench.pdf) also covers 30 analytical paths and separate experiments on history, sensors, weather and instructions. Together they comprise 621 conditions, 3,105 sessions and 24,165 estimates.

### What changed when Astra knew the aircraft model?

In a separate experiment, each of six paths was shown five times with five observations per run. Each row summarizes 150 mass estimates. Large errors on individual estimates can push the mean far above the median.

| Input | Mean absolute percentage error | Median |
|---|---:|---:|
| A · Trajectory image | 1,429.1% | 51.5% |
| B · A plus flight mechanics guidance | 901.2% | 37.1% |
| C · B plus numerical position and velocity | 66.0% | 26.6% |
| D · C plus atmosphere and wind | 85.8% | 38.9% |
| E · C plus aircraft identity | 22.1% | 19.9% |
| F · C plus both additions | 21.2% | 16.8% |

Compare **C with E** to isolate the added identity information on these paths. Only A to B changes guidance alone. D and E are separate branches from C. [All input results](results/input_distribution.csv) · [Experimental design](docs/PROTOCOL.md#sensor-weather-and-prompt)

### Does a longer history help?

We held the final observation and the answer key fixed at 120 seconds. On the six JSBSim paths in the history experiment, most of the change in median mass error occurred by the third observation.

| Observations received | 1 | 3 | 7 | 13 |
|---|---:|---:|---:|---:|
| History span | 0 s | 20 s | 60 s | 120 s |
| Median absolute percentage error | 49.5% | 38.8% | 38.9% | 38.8% |
| Mass estimates within 20% | 8.3% | 17.5% | 24.2% | 19.2% |

Each column covers 120 sessions on the same six paths. A longer session also contains more of the model's previous answers. [History results](results/history_120.csv)

### Why can two masses fit the same path?

Multiplying mass and all forces by the same factor preserves acceleration. In the [analytical example](baseline.py), a 2,200 kg aircraft and a 3,300 kg aircraft follow the same track when the drag polar and thrust change accordingly. Velocity differences can still estimate **lift per unit mass** and **excess thrust per unit mass** under specific flight assumptions.

On the same 360 analytical intervals, the two-reading calculation had mean absolute errors of 0.186 N/kg for lift per mass and 0.137 N/kg for (thrust − drag) per mass. Astra's pooled errors were 0.145 and 0.106 N/kg. Astra could use earlier readings and its own previous answers. These [ratio errors](results/specific_force.csv) do not establish that any absolute force was recovered.

## Try it offline

Download [index.html](https://raw.githubusercontent.com/SungJaeYu/flight-dynamics-inference-bench/main/index.html) and open the saved file in a browser. Change the maneuver, move through the track, or switch to the Astra tab to compare reasoning levels.

With Python 3.12, the following commands use the standard library and make no network requests.

```bash
python baseline.py
python demo/build.py
python experiment/runner.py
python -m unittest discover -s tests -v
```

The first two commands regenerate the [numerical results](results/math_summary.csv) and replay. The third prints the workload. The last checks the data and published aggregates. [Rebuilding the simulations and running a new trial](docs/PROTOCOL.md#reproduction) require additional dependencies.

## Scope and reproducibility

- **Inputs** · [Aircraft and maneuvers](data/aircraft.csv), [conditions](data/plan.csv), [prompts](data/prompts.json), [observations](data/stimuli.csv) and [instantaneous reference values](data/reference.csv).
- **Evaluation** · [CLI adapter](experiment/runner.py), [scoring](experiment/score_cli.py), [optional API adapter](experiment/isolated.py) and [aggregate tables](results/README.md). The report uses the CLI. We publish aggregate model results. Raw transcripts and individual replies are excluded, so readers can reproduce the numerical baseline and check the tables but cannot rescore the original model answers.
- **Limits** · The clock pauses during inference. These simulations do not measure wall-clock streaming performance. Repeated runs share the same paths and noise. A single path per aircraft cannot separate aircraft effects from maneuver effects.

## License

The [MIT License](LICENSE) covers the original source code and documentation written for this project. It excludes demo videos, raw experimental data and model outputs. Third-party libraries, models and other third-party materials remain subject to their respective licenses.

SungJae Yu · [Citation](CITATION.cff) · [Related work](docs/REFERENCES.md) · [Checksums](SHA256SUMS)
