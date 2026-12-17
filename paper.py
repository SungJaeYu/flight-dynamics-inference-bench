"""Render Flight-History.pdf using NumPy, Matplotlib and the three adjacent CSVs."""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib as mpl
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
METHODS = ("CV", "CA", "CT")
SUITES = ("Grid", "JSB")
TIMES = tuple(range(0, 121, 10))
INTERVALS = (2, 5, 10, 20)
NOISE = (0, 1, 3, 6, 10)
W, H = 612, 792  # US Letter in points
LEFT, RIGHT = 46, W - 46
INK, MUTED, RULE = "#192C3C", "#405867", "#B6C7CD"
ACCENT = "#126663"
STYLES = {
    "CV": dict(color="#225384", marker="o", linestyle="-"),
    "CA": dict(color="#B6501A", marker="s", linestyle=(0, (4, 2))),
    "CT": dict(color="#007B68", marker="^", linestyle=(0, (1.2, 1.4))),
}


def read_tables():
    """Read the 60 fixed replays and the common-time subset of the sweep."""
    errors = {}
    with (HERE / "baseline.csv").open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            key = row["suite"], int(row["case"]), int(row["t"]), row["method"]
            value = float(row["error_m"])
            if key in errors or not np.isfinite(value) or value < 0:
                raise ValueError(f"Invalid baseline row {key}")
            errors[key] = value
    if len(errors) != 60 * len(TIMES) * len(METHODS):
        raise ValueError("Expected 780 forecasts per method")
    flights = {}
    for suite in SUITES:
        case_ids = sorted({k[1] for k in errors if k[0] == suite})
        if len(case_ids) != 30:
            raise ValueError(f"Expected 30 flights in {suite}")
        for method in METHODS:
            flights[suite, method] = np.array(
                [[errors[suite, case, t, method] for t in TIMES] for case in case_ids]
            )
    sweep = {}
    with (HERE / "noise_sweep.csv").open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            if row["scope"] != "shared_times" or float(row["position_sd"]) != 10:
                continue
            key = (
                row["suite"],
                row["method"],
                float(row["velocity_sd"]),
                int(row["cadence_s"]),
            )
            if key in sweep or int(row["n"]) != 30 * 7 * 256:
                raise ValueError(f"Invalid simulation count for {key}")
            sweep[key] = (float(row["median_m"]), float(row["hit_pct"]))
    return flights, sweep


def label(
    fig,
    x,
    y,
    text,
    size=11.5,
    *,
    color=INK,
    bold=False,
    italic=False,
    align="left",
    rotation=0,
):
    fig.text(
        x / W,
        1 - y / H,
        text,
        ha=align,
        va="baseline",
        fontsize=size,
        color=color,
        fontweight="bold" if bold else "normal",
        fontstyle="italic" if italic else "normal",
        rotation=rotation,
    )


def rule(fig, y, start=LEFT, end=RIGHT, color=RULE, weight=0.55):
    fig.add_artist(
        Line2D(
            [start / W, end / W],
            [1 - y / H] * 2,
            color=color,
            lw=weight,
            solid_capstyle="butt",
        )
    )


def page(number, title, description):
    fig = Figure(figsize=(W / 72, H / 72))
    label(fig, LEFT, 36, "Flight History Bench", 12, bold=True, color=ACCENT)
    label(fig, RIGHT, 36, "Kinematic baselines", 11, italic=True, align="right")
    rule(fig, 45, color=ACCENT, weight=1)
    label(fig, LEFT, 82, title, 26, bold=True)
    for i, line in enumerate(description):
        label(fig, LEFT, 108 + 15 * i, line)
    rule(fig, 745)
    label(fig, LEFT, 764, "© SungJae Yu", 10, color=MUTED)
    label(fig, RIGHT, 764, f"{number}  /  3", 10, align="right", color=MUTED)
    return fig


def section(fig, y, text, legend=False):
    label(fig, LEFT, y, text, 16, bold=True)
    if legend:
        for i, name in enumerate(METHODS):
            x = RIGHT - 158 + 56 * i
            fig.add_artist(
                Line2D(
                    [(x + j) / W for j in (0, 10, 20)],
                    [1 - (y - 3.5) / H] * 3,
                    markevery=[1],
                    markersize=4,
                    lw=1.4,
                    **STYLES[name],
                )
            )
            label(fig, x + 26, y, name, size=10.5, bold=True)


def paired_plot(fig, top, series, subtitles, xticks, yticks, xlabel, ylabel):
    width, height = 209, 132
    for i, suite in enumerate(SUITES):
        x = 78 + i * 270
        label(fig, x, top - 12, suite, 12, bold=True, color=ACCENT)
        label(fig, x + 30, top - 12, subtitles[i], 10.5, color=MUTED)
        ax = fig.add_axes((x / W, 1 - (top + height) / H, width / W, height / H))
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#DCE4E7", linewidth=0.6)
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set(color=RULE, linewidth=0.6)
        ax.tick_params(length=0, pad=4, labelsize=10, colors=MUTED)
        ax.set_xticks(xticks)
        ax.set_yticks(yticks)
        ax.set_ylim(0, yticks[-1])
        dx = xticks[-1] * 0.016
        ax.set_xlim(-dx, xticks[-1] + dx)
        ax.set_xlabel(xlabel, fontsize=11, color=INK, labelpad=4)
        if i == 0:
            ax.set_ylabel(ylabel, fontsize=11, color=INK, labelpad=5)
        for method in METHODS:
            xs, ys = series(suite, method)
            ax.plot(
                xs,
                ys,
                markersize=4,
                markeredgewidth=0.6,
                markeredgecolor="white",
                lw=1.4,
                clip_on=False,
                **STYLES[method],
            )


def table(fig, top, groups, headers, row_keys, values, first_header):
    """Lay out grouped numerical columns with identical widths within each group."""
    columns = len(headers)
    x0 = LEFT + 68
    span = (RIGHT - x0) / len(groups)
    rule(fig, top, weight=0.8, color=INK)
    label(fig, LEFT + 3, top + 33, first_header, size=10.5, bold=True)
    for j, group in enumerate(groups):
        x = x0 + span * j
        label(fig, x + span / 2, top + 14, group, size=11, bold=True, align="center")
        rule(fig, top + 19, x + 4, x + span - 4)
        for k, head in enumerate(headers):
            edge = x + (k + 1) * (span - 8) / columns
            label(fig, edge, top + 33, head, size=10, color=MUTED, align="right")
    rule(fig, top + 39)
    for i, key in enumerate(row_keys):
        y = top + 54 + i * 18
        label(fig, LEFT + 3, y, key, 11, bold=True)
        for j, group in enumerate(groups):
            for k, value in enumerate(values(group, key)):
                edge = x0 + span * j + (k + 1) * (span - 8) / columns
                label(fig, edge, y, value, 11, align="right")
    rule(fig, top + 43 + 18 * len(row_keys), weight=0.8, color=INK)


def replay_page(flights):
    fig = page(
        1,
        "Five-second aircraft position forecasts",
        [
            "Each of 60 simulated flights yields 13 forecasts, one every 10 s from 0 to 120 s of replay. Each method",
            "predicts position 5 s ahead from noisy measurements. The per-axis standard deviations are 10 m for",
            "position and 1 m/s for velocity. Error is the three-dimensional distance to the simulated position.",
        ],
    )
    section(fig, 171, "Position error across flights")

    def stats(group, method):
        errors = (
            np.concatenate([flights[s, method] for s in SUITES])
            if group == "Pooled"
            else flights[group, method]
        )
        median, p90 = np.percentile(errors, [50, 90])
        hit = 100 * np.mean(errors <= 20)
        return f"{median:.1f}", f"{p90:.1f}", f"{hit:.1f}%"

    table(
        fig,
        185,
        (*SUITES, "Pooled"),
        ("Median", "P90", "≤ 20 m"),
        METHODS,
        stats,
        "Method",
    )
    label(
        fig,
        LEFT,
        299,
        "Each suite contributes 390 forecasts per method, for 780 pooled forecasts. Median and P90 are in meters.",
        10.5,
        color=MUTED,
    )
    label(
        fig,
        LEFT,
        313,
        "P90 is the 90th percentile. The last column in each group gives the share of forecasts within 20 m.",
        10.5,
        color=MUTED,
    )

    section(fig, 352, "Median error over the replay", legend=True)
    paired_plot(
        fig,
        390,
        lambda s, m: (TIMES, np.median(flights[s, m], axis=0)),
        ("5 speeds × 6 turn profiles", "96 s of trim, then maneuvers"),
        TIMES[::2],
        range(0, 51, 10),
        "Replay time (s)",
        "Median error (m)",
    )
    jsb = np.array([np.median(flights["JSB", m], axis=0) for m in METHODS])
    before = jsb[:, TIMES.index(90)].max()
    after = jsb[:, TIMES.index(100)].min()
    label(
        fig,
        LEFT,
        576,
        "Each point summarizes 30 flights at one forecast time. As JSB flights transition from trim to maneuvers,",
    )
    label(
        fig,
        LEFT,
        591,
        f"all three median errors rise from at most {before:.1f} m at 90 s to at least {after:.1f} m at 100 s.",
    )

    section(fig, 630, "Motion assumptions")
    for i, (method, name, desc) in enumerate(
        [
            (
                "CV",
                "Constant velocity",
                "Propagate the latest measured position using the latest velocity.",
            ),
            (
                "CA",
                "Constant acceleration",
                "Estimate acceleration from the two latest velocity measurements.",
            ),
            (
                "CT",
                "Constant turn rate",
                "Estimate the turn rate from the two latest headings.",
            ),
        ]
    ):
        y = 655 + i * 21
        label(fig, LEFT, y, method, 11.5, color=ACCENT, bold=True)
        label(fig, LEFT + 33, y, name, 11.5, bold=True)
        label(fig, LEFT + 163, y, desc, 11.5)
    label(
        fig,
        LEFT,
        722,
        "At the first forecast time, CA and CT both use the constant-velocity prediction.",
        10.5,
        italic=True,
        color=MUTED,
    )
    return fig


def sensitivity_page(sweep):
    fig = page(
        2,
        "Sensitivity to measurement noise",
        [
            "The sweep repeats each flight with 256 noise draws and scores every sampling interval at the same seven",
            "times, from 0 to 120 s in steps of 20 s. Each combination of suite, method, noise level and interval yields",
            "53,760 forecasts. The results below use a fixed position noise standard deviation of 10 m per axis.",
        ],
    )
    section(fig, 178, "Forecasts within 20 m", legend=True)
    paired_plot(
        fig,
        216,
        lambda s, m: (NOISE, [sweep[s, m, v, 10][1] for v in NOISE]),
        ("10 s sampling interval", "10 s sampling interval"),
        NOISE,
        range(0, 71, 10),
        "Velocity noise per axis (m/s)",
        "Share within 20 m (%)",
    )
    label(
        fig,
        LEFT,
        402,
        "Velocity noise is the standard deviation of the measurement error. At 3 m/s, the share within 20 m",
        11.5,
    )
    ranges = []
    for suite in SUITES:
        shares = [sweep[suite, method, 3, 10][1] for method in METHODS]
        ranges.append(f"{min(shares):.1f}% to {max(shares):.1f}% on {suite}")
    label(fig, LEFT, 417, f"ranges from {ranges[0]} and from {ranges[1]}.")

    section(fig, 458, "Median error by sampling interval")
    label(
        fig,
        LEFT,
        480,
        "The table holds velocity noise fixed within each group and varies the time between measurements.",
        11.5,
    )
    groups = {f"{suite}  ·  {v} m/s": (suite, v) for v in (1, 6) for suite in SUITES}

    def medians(group, method):
        suite, v = groups[group]
        return [f"{sweep[suite, method, v, dt][0]:.1f}" for dt in INTERVALS]

    table(fig, 494, groups, ("2 s", "5 s", "10 s", "20 s"), METHODS, medians, "Method")
    label(
        fig,
        LEFT,
        609,
        "Entries are median three-dimensional errors in meters. Each forecast still looks 5 s ahead.",
        10.5,
        color=MUTED,
    )
    section(fig, 649, "How the interval affects the estimate")
    ca2, ca20 = (sweep["Grid", "CA", 6, dt][0] for dt in (2, 20))
    cv = sweep["Grid", "CV", 6, 2][0]
    for i, line in enumerate(
        [
            "CA divides the measured change in velocity by the sampling interval. For a given velocity error, a",
            "shorter interval amplifies the error in estimated acceleration. On Grid at 6 m/s of velocity noise,",
            f"the CA median falls from {ca2:.1f} m at a 2 s interval to {ca20:.1f} m at 20 s. CV uses only the latest",
            f"measurement, so its median stays at {cv:.1f} m across the same intervals.",
        ]
    ):
        label(fig, LEFT, 673 + 15 * i, line, 11.5)
    return fig


def read_history(flights):
    """Check all seven window sizes and reproduce the two short-window controls."""
    history = {}
    counts = (1, 2, 3, 5, 7, 10, 13)
    with (HERE / "history.csv").open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            suite, points = row["suite"], int(row["points"])
            n = 60 if suite == "All" else 30
            if (
                (suite, points) in history
                or int(row["n"]) != n
                or int(row["lookback_s"]) != 10 * (points - 1)
            ):
                raise ValueError(
                    f"Invalid history row for {suite} with {points} samples"
                )
            stats = {
                k: float(row[k]) for k in ("median_m", "p90_m", "hit20", "hit_pct")
            }
            np.testing.assert_allclose(stats["hit_pct"], 100 * stats["hit20"] / n)
            history[suite, points] = stats
    expected = {(s, k) for s in (*SUITES, "All") for k in counts}
    if set(history) != expected:
        raise ValueError(
            "Expected seven sample counts for each suite and the pooled data"
        )
    for suite in (*SUITES, "All"):
        for k, method in enumerate(("CV", "CA"), start=1):
            suites = SUITES if suite == "All" else (suite,)
            last = np.concatenate([flights[s, method][:, -1] for s in suites])
            row = history[suite, k]
            np.testing.assert_allclose(
                [row["median_m"], row["p90_m"], row["hit20"]],
                [*np.percentile(last, (50, 90)), np.sum(last <= 20)],
            )
    return counts, history


def history_page(counts, history):
    fig = page(
        3,
        "History length in a linear velocity fit",
        [
            "For each window, each flight yields one forecast at 120 s, scored at 125 s. The seven history windows",
            "all end at 120 s. Each longer window retains the recent velocity measurements and adds earlier ones,",
            "spaced 10 s apart. All forecasts start at the same measured position for that flight.",
        ],
    )
    section(fig, 174, "Results by flight suite")
    styles = (
        dict(color="#126663", marker="o", linestyle="-"),
        dict(color="#79477A", marker="s", linestyle=(0, (4, 2))),
    )
    for i, suite in enumerate(SUITES):
        x = RIGHT - 122 + 66 * i
        fig.add_artist(
            Line2D(
                [(x + j) / W for j in (0, 10, 20)],
                [1 - 170.5 / H] * 3,
                markevery=[1],
                markersize=4,
                lw=1.4,
                **styles[i],
            )
        )
        label(fig, x + 26, 174, suite, size=10.5, bold=True)
    for i, (metric, title, ticks) in enumerate(
        [
            ("median_m", "Median position error (m)", range(0, 251, 50)),
            ("hit_pct", "Share within 20 m (%)", range(0, 51, 10)),
        ]
    ):
        x = 74 + i * 272
        label(fig, x, 201, title, 11.5, bold=True, color=INK)
        ax = fig.add_axes((x / W, 1 - 345 / H, 212 / W, 132 / H))
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#DCE4E7", linewidth=0.6)
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set(color=RULE, linewidth=0.6)
        ax.tick_params(length=0, pad=4, labelsize=10, colors=MUTED)
        ax.set_xticks(counts)
        ax.set_yticks(ticks)
        ax.set_ylim(0, ticks[-1])
        ax.set_xlim(0.8, 13.2)
        ax.set_xlabel("Velocity samples", fontsize=11, color=INK, labelpad=4)
        for style, suite in zip(styles, SUITES):
            values = [history[suite, k][metric] for k in counts]
            ax.plot(
                counts,
                values,
                markersize=4.5,
                markeredgewidth=0.6,
                markeredgecolor="white",
                lw=1.4,
                clip_on=False,
                **style,
            )
    label(
        fig,
        LEFT,
        397,
        "Each point summarizes the same 30 flights in its suite. The horizontal axis counts observations, including",
        10.5,
        color=MUTED,
    )
    label(
        fig,
        LEFT,
        411,
        "the current measurement. One observation spans 0 s and 13 observations span 120 s.",
        10.5,
        color=MUTED,
    )

    section(fig, 448, "Pooled results for 60 flights")
    pooled = [history["All", k] for k in counts]
    table_rows = [
        ("Samples", [str(k) for k in counts]),
        ("Time span (s)", [str(10 * (k - 1)) for k in counts]),
        ("Median (m)", [f"{r['median_m']:.1f}" for r in pooled]),
        ("P90 (m)", [f"{r['p90_m']:.1f}" for r in pooled]),
        ("Within 20 m", [f"{r['hit20']:.0f} / 60" for r in pooled]),
        ("Share within 20 m", [f"{r['hit_pct']:.1f}%" for r in pooled]),
    ]
    rule(fig, 462, weight=0.8, color=INK)
    for i, (name, values) in enumerate(table_rows):
        y = 477 + 18 * i
        label(fig, LEFT + 3, y, name, 11, bold=True)
        for j, value in enumerate(values):
            label(
                fig, RIGHT - 7 - (6 - j) * 59, y, value, 11, align="right", bold=i == 0
            )
    rule(fig, 482)
    rule(fig, 575, weight=0.8, color=INK)
    label(
        fig,
        LEFT,
        595,
        "The one- and two-sample forecasts reproduce CV and CA, respectively, at the final replay time.",
        10.5,
        italic=True,
        color=MUTED,
    )

    section(fig, 633, "What changes with a longer window")
    first, second, last = (pooled[i]["median_m"] for i in (0, 1, -1))
    for i, line in enumerate(
        [
            "With two or more samples, ordinary least squares fits a line to each velocity component over time.",
            "Each sample has equal weight. The forecast uses the fitted velocity at 120 s and the slope as acceleration.",
            f"The pooled median falls from {first:.1f} m with one sample to {second:.1f} m with two, then rises at each tested",
            f"window length to {last:.1f} m with 13 samples. These results apply to this linear fit at a single forecast time.",
        ]
    ):
        label(fig, LEFT, 657 + 15 * i, line)
    return fig


def main():
    flights, sweep = read_tables()
    counts, history = read_history(flights)
    metadata = {
        "Title": "Flight History Bench | Five-second aircraft position forecasts",
        "Author": "SungJae Yu",
        "Subject": "Kinematic baselines for simulated flights",
        "CreationDate": None,
        "ModDate": None,
    }
    with mpl.rc_context(
        {"font.family": "STIXGeneral", "pdf.fonttype": 42, "mathtext.fontset": "stix"}
    ):
        with PdfPages(HERE / "Flight-History.pdf", metadata=metadata) as out:
            out.savefig(replay_page(flights))
            out.savefig(sensitivity_page(sweep))
            out.savefig(history_page(counts, history))


if __name__ == "__main__":
    main()
