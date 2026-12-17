# Flight Dynamics Inference Bench

**How much can a flight path tell us about an aircraft's mass and forces?**

At each observation, an estimator names the aircraft family and estimates its current mass, lift, engine thrust and drag. The simulator waits for the answer before revealing the next observation.

[Experiment report · PDF](docs/Flight-Dynamics-Inference-Bench.pdf) · [**Watch the narrated demo · 1:11**](docs/Aircraft-Inference-EN.mp4) · [English subtitles](docs/Aircraft-Inference-EN.srt) · [Original 19-second clip](docs/replay.mp4) · [Interactive replay](index.html) · [Protocol](docs/PROTOCOL.md) · [한국어 요약](docs/README.ko.md)

[![JSBSim results for 600 sessions. All four quantities were within 20% at least once in 9.2% of sessions and three times in a row in 7.2%.](docs/overview.png)](docs/Flight-Dynamics-Inference-Bench.pdf)

## What worked?

In **55 of 600 sessions**, GPT-6.3 Astra estimated all four physical quantities within 20% at the same instant at least once. In **8 of 600**, it also named the correct aircraft family at that instant. Each session had 13 chances. At the final observation alone, all four estimates met the threshold in **21 of 600** sessions.

The figure covers 30 JSBSim aircraft models, one noisy path per model, four reasoning levels and five runs per condition. The [full study](docs/Flight-Dynamics-Inference-Bench.pdf) adds 30 analytical paths and controlled comparisons of history length, sensor inputs, weather and prompts. Across all experiments there were 621 conditions, 3,105 sessions and 24,165 estimates.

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
- **Evaluation** · [CLI adapter](experiment/runner.py), [scoring](experiment/score_cli.py), [optional API adapter](experiment/isolated.py) and [aggregate tables](results/README.md). The report uses the CLI. Raw session transcripts and individual model responses are excluded.
- **Limits** · The clock pauses during inference. These simulations do not measure wall-clock streaming performance. Repeated runs share the same paths and noise. A single path per aircraft cannot separate aircraft effects from maneuver effects.

SungJae Yu · [Citation](CITATION.cff) · [Related work](docs/REFERENCES.md) · [Checksums](SHA256SUMS)
