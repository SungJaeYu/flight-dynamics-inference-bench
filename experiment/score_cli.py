"""Score one complete CLI run, keeping every observation in chronological order."""

import argparse, csv, json, sys
from pathlib import Path
from runner import JOBS, RUNS, SRC, clock, question, digest, sha, parse_reply
from score_api import score


def evaluate(job, rep, folder=RUNS):
    j = JOBS[job]
    key = f"{job}_{rep}"
    status = json.loads((folder / "checks" / (key + ".json")).read_text())
    if not (
        status["finished"]
        and status["exit_code"] == 0
        and status["steps"] == int(j["count"])
        and not status["other_tools"]
        and "model metadata" not in status["errors"]
        and status["job"] == job
        and status["rep"] == rep
        and status["effort"] == j["effort"]
        and status["thread_hash"]
    ):
        raise ValueError("Invalid or incomplete session")
    rows = [
        json.loads(x)
        for x in (folder / "logs" / (key + ".jsonl")).read_text().splitlines()
    ]
    with (SRC / "reference.csv").open() as f:
        truth = {v["sample"]: v for v in csv.DictReader(f)}
    result = []
    for i, ((t, text, image), row) in enumerate(zip(clock(j), rows, strict=True)):
        if i == 0:
            prompt = sha(question(j, text))
        if not (
            row["t"] == t
            and row["job"] == job
            and row["rep"] == rep
            and row["effort"] == j["effort"]
            and row["obs_sha"] == sha(text)
            and row["image_sha"] == digest(image)
            and row["prompt_sha"] == prompt == status["prompt_sha"]
            and row["thread_hash"] == status["thread_hash"]
        ):
            raise ValueError("Unexpected input, time or session")
        obs = truth[j["stream"] + "@" + str(t)]
        fields = score(j, obs, parse_reply(json.dumps(row["result"])), row["lag_s"])
        result.append(dict(job=job, rep=rep, t=t, **fields))
    for q in ["mass", "lift", "thrust", "drag", "joint", "family", "identified"]:
        hits = []
        for r in result:
            if q == "family":
                hit = r["family_hit"]
            elif q == "identified":
                hit = r["family_hit"] and r["joint_hit"]
            elif q == "joint":
                hit = r["joint_hit"]
            else:
                hit = int(r[q + "_ape_pct"] <= 20)
            hits.append(hit)
            r[q + "_confirmed"] = (
                int(len(hits) >= 3 and all(hits[-3:])) if hit != "" else ""
            )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--job", required=True)
    p.add_argument("--rep", default=1, type=int, choices=range(1, 6))
    opt = p.parse_args()
    if opt.job not in JOBS:
        p.error("unknown job")
    rows = evaluate(opt.job, opt.rep)
    writer = csv.DictWriter(sys.stdout, list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
