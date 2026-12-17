"""Score complete local records after inference. Refuse incomplete paired comparisons."""

from pathlib import Path
import argparse, csv, json, math, sys
from aircraft import model as family
from isolated import materials, read, series, single, digest, encoded, check


def score(j, label, v, lag_s):
    typed = label["aircraft"] != "unknown" and not (
        j["group"] == "Prompt" and j["arm"] in ("E", "F")
    )
    metrics = dict(
        lag_s=lag_s,
        aircraft=v["aircraft"],
        family_hit=(int(family(v["aircraft"]) == label["aircraft"]) if typed else ""),
    )
    for k in ["mass", "lift", "thrust", "drag"]:
        if float(label[k]) <= 0:
            raise ValueError("bad label")
        metrics[k + "_ape_pct"] = 100 * abs(v[k] - float(label[k])) / float(label[k])
        metrics[k] = v[k]
    metrics["joint_hit"] = int(
        all(metrics[q + "_ape_pct"] <= 20 for q in ("mass", "lift", "thrust", "drag"))
    )
    return metrics


def verified(job, samples, prompts, folder):
    path = folder / (job["job"] + ".jsonl")
    logs = [json.loads(a) for a in path.read_text().splitlines()]
    if len(logs) != int(job["count"]):
        raise ValueError(f"partial log {path}")
    parent = None
    seen = set()
    for i, (event, s) in enumerate(zip(logs, series(job, samples), strict=True)):
        cfg = dict(
            model=event["requested_model"],
            effort=job["effort"],
            prompt=prompts[job["prompt"]],
        )
        if event["config"] != digest(encoded(cfg)) or event["measurement"] != digest(
            encoded(single(s))
        ):
            raise ValueError("changed condition or observation")
        if (
            event["step"] != i
            or event["t"] != int(s["t"])
            or event["parent"] != parent
            or not event["response"]
            or event["response"] in seen
        ):
            raise ValueError("invalid response chain")
        if not math.isfinite(event["lag_s"]) or event["lag_s"] < 0:
            raise ValueError("lag")
        parent = event["response"]
        seen.add(parent)
        yield s, event, check(json.dumps(event["result"]))


def summarize(folder, other=None):
    jobs, samples, prompts = materials()
    labels = {r["sample"]: r for r in read("reference.csv")}

    def ids(directory):
        return {f.stem for f in directory.glob("*.jsonl")}

    selected = ids(folder)
    if not selected or not selected.issubset({j["job"] for j in jobs}):
        raise ValueError("unknown or empty job set")
    if other and (ids(other) != selected or other.resolve() == folder.resolve()):
        raise ValueError("require two separate matched runs")
    rows = []
    for j in jobs:
        if j["job"] not in selected:
            continue
        a = list(verified(j, samples, prompts, folder))
        b = list(verified(j, samples, prompts, other)) if other else []
        for n, (s, e, v) in enumerate(a):
            label = labels[s["sample"]]
            metrics = score(j, label, v, e["lag_s"])
            if other:
                _, r, q = b[n]
                if (e["config"], e["model"]) != (r["config"], r["model"]):
                    raise ValueError("model drift between repeats")
                if r["response"] == e["response"]:
                    raise ValueError("same response reused")
                metrics["equal_all"] = int(v == q)
                metrics["repeat_mass_delta_kg"] = abs(v["mass"] - q["mass"])
            rows.append(
                dict(
                    job=j["job"],
                    group=j["group"],
                    case=j["case"],
                    arm=j["arm"],
                    effort=j["effort"],
                    model=e["model"],
                    t=e["t"],
                    **metrics,
                )
            )
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--compare", type=Path)
    opt = p.parse_args()
    rows = summarize(opt.folder, opt.compare)
    out = csv.DictWriter(sys.stdout, list(rows[0]))
    out.writeheader()
    out.writerows(rows)
