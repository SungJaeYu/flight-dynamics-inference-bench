"""Run one case per OS process and one current measurement per WebSocket turn."""

import argparse, base64, csv, hashlib, json, math, os
from pathlib import Path
import subprocess, sys, tempfile, time

ROOT = Path(__file__).resolve().parents[1] / "data"
FIELDS = ["aircraft", "mass", "lift", "thrust", "drag"]
SCHEMA = {
    "type": "object",
    "properties": {
        k: {"type": ("string" if k == "aircraft" else "number")} for k in FIELDS
    },
    "required": FIELDS,
    "additionalProperties": False,
}


def digest(b):
    return hashlib.sha256(b).hexdigest()


def encoded(x):
    return json.dumps(
        x, separators=(",", ":"), sort_keys=True, ensure_ascii=False, allow_nan=False
    ).encode()


def read(name):
    with (ROOT / name).open(newline="", encoding="utf8") as f:
        return list(csv.DictReader(f))


def materials():
    jobs = read("plan.csv")
    rows = read("stimuli.csv")
    samples = {s["sample"]: s for s in rows}
    if len(samples) != len(rows):
        raise ValueError("duplicate sample")
    prompts = json.loads((ROOT / "prompts.json").read_text())
    if len(jobs) != len({j["job"] for j in jobs}):
        raise ValueError("duplicate job")
    if any(digest(v.encode())[:12] != k for k, v in prompts.items()):
        raise ValueError("prompt digest")
    return jobs, samples, prompts


def series(j, samples):
    for i in range(int(j["count"])):
        t = int(j["start"]) + i * int(j["step"])
        s = samples[f"{j['stream']}@{t}"]
        if int(s["t"]) != t:
            raise ValueError("sample timestamp")
        yield s


def single(s):
    content = []
    if s["text"]:
        content.append({"type": "input_text", "text": s["text"]})
    if s["image"]:
        path = ROOT / "frames" / s["image"]
        if path.resolve().parent != (ROOT / "frames").resolve():
            raise ValueError("invalid image")
        content.append(
            {
                "type": "input_image",
                "image_url": "data:image/png;base64,"
                + base64.b64encode(path.read_bytes()).decode("ascii"),
            }
        )
    if not content:
        raise ValueError("empty observation")
    return content


def request(cfg, content, previous):
    if cfg["effort"] not in ("low", "medium", "high", "xhigh"):
        raise ValueError("effort")
    message = {"type": "message", "role": "user", "content": content}
    body = dict(
        stream_id="main",
        model=cfg["model"],
        store=False,
        tools=[],
        reasoning={"effort": cfg["effort"]},
        instructions=cfg["prompt"],
        input=[message],
        text={
            "format": {
                "type": "json_schema",
                "name": "instantaneous_estimate",
                "strict": True,
                "schema": SCHEMA,
            }
        },
    )
    if previous is not None:
        body["previous_response_id"] = previous
    return body


def check(raw):
    v = json.loads(raw)
    if set(v) != set(FIELDS) or not isinstance(v["aircraft"], str):
        raise ValueError("schema")
    if any(
        type(v[k]) not in (float, int) or not math.isfinite(v[k]) for k in FIELDS[1:]
    ):
        raise ValueError("nonfinite value")
    if v["mass"] <= 0:
        raise ValueError("nonpositive mass")
    return v


def response(ws, body):
    ws.response.create(**body)
    for event in ws:
        if event.type == "response.completed":
            r = event.response
            return r.id, check(r.output_text), r.model
        if event.type in (
            "error",
            "response.failed",
            "response.incomplete",
            "response.cancelled",
        ):
            raise RuntimeError(
                "Trial halted on "
                + event.type
                + ". No retry or cross-session recovery."
            )
    raise RuntimeError("Lost session, cannot continue")


def worker():
    from openai import OpenAI

    setup = json.loads(sys.stdin.readline())
    # Only a fixed configuration and the current observation enter the worker.
    if set(setup) != {"model", "effort", "prompt"}:
        raise ValueError("configuration")
    with OpenAI(
        api_key=os.environ["OPENAI_API_KEY"],
        base_url="https://api.openai.com/v1",
        websocket_base_url="wss://api.openai.com/v1",
        max_retries=0,
    ) as client:
        with client.responses.connect(max_retries=0) as ws:
            previous = None
            print("READY", flush=True)
            for line in sys.stdin:
                content = json.loads(line)
                body = request(setup, content, previous)
                rid, guess, model = response(ws, body)
                if not rid or rid == previous:
                    raise RuntimeError("Broken response chain")
                print(
                    encoded(
                        dict(
                            result=guess,
                            model=model,
                            request=digest(encoded(body)),
                            parent=digest(previous.encode()) if previous else None,
                            response=digest(rid.encode()),
                        )
                    ).decode(),
                    flush=True,
                )
                previous = rid


def decide(stream, receive, save):
    # Obtain the next record only after persisting the previous reply.
    parent = None
    seen = set()
    for i, s in enumerate(stream):
        inp = single(s)
        begin = time.monotonic()
        r = receive(inp)
        delta = time.monotonic() - begin
        if r["parent"] != parent:
            raise RuntimeError("case boundary violation")
        if not r["response"] or r["response"] in seen:
            raise RuntimeError("duplicate response")
        seen.add(r["response"])
        check(json.dumps(r["result"]))
        save(
            dict(
                step=i,
                t=int(s["t"]),
                measurement=digest(encoded(inp)),
                lag_s=delta,
                **r,
            )
        )
        parent = r["response"]


def run(j, samples, prompts, save_to, model):
    cfg = dict(model=model, effort=j["effort"], prompt=prompts[j["prompt"]])
    # No shared working directory, config discovery, model tools, account memory,
    # transcript file, filename or case ID in the model input.
    with tempfile.TemporaryDirectory() as tmp:
        env = {
            k: os.environ[k]
            for k in ["SYSTEMROOT", "WINDIR", "PATH", "OPENAI_API_KEY"]
            if k in os.environ
        }
        env.update(HOME=tmp, USERPROFILE=tmp)
        with save_to.open("x") as sink, subprocess.Popen(
            [sys.executable, "-I", str(Path(__file__).resolve()), "--worker"],
            env=env,
            cwd=tmp,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        ) as p:
            try:

                def send(o):
                    p.stdin.write(encoded(o).decode() + "\n")
                    p.stdin.flush()

                send(cfg)
                if p.stdout.readline().strip() != "READY":
                    raise RuntimeError("Worker startup")

                def receive(x):
                    send(x)
                    line = p.stdout.readline()
                    if not line:
                        raise RuntimeError("Worker ended")
                    return json.loads(line)

                def save(r):
                    r.update(config=digest(encoded(cfg)), requested_model=model)
                    sink.write(encoded(r).decode() + "\n")
                    sink.flush()
                    os.fsync(sink.fileno())

                decide(series(j, samples), receive, save)
                p.stdin.close()
                if p.wait(timeout=30):
                    raise RuntimeError("Worker exit")
            finally:
                if p.poll() is None:
                    p.kill()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", action="append", help="one job ID, repeatable")
    parser.add_argument(
        "--group", choices=["Main", "Reset", "Prompt", "Weather", "Sensor", "all"]
    )
    parser.add_argument("--model", help="Choose a model supported by your account")
    parser.add_argument(
        "--live",
        action="store_true",
        help="Use paid API. Without this flag no requests are made.",
    )
    parser.add_argument("--output", type=Path, default=ROOT.parent / "runs")
    opt = parser.parse_args()
    jobs, samples, prompts = materials()
    if opt.job and opt.group:
        parser.error("select either --job or --group")
    if opt.job:
        jobs = [j for j in jobs if j["job"] in opt.job]
        if len(jobs) != len(set(opt.job)):
            parser.error("unknown job")
    elif opt.group and opt.group != "all":
        jobs = [j for j in jobs if j["group"] == opt.group]
    elif not opt.group and opt.live:
        parser.error("select --job or --group")
    print(
        len(jobs),
        "independent cases,",
        sum(int(j["count"]) for j in jobs),
        "sequential estimates",
    )
    if not opt.live:
        return
    if not opt.model:
        parser.error("select --model for live runs")
    if not os.environ.get("OPENAI_API_KEY"):
        parser.error("set OPENAI_API_KEY in the local process")
    if any((opt.output / (j["job"] + ".jsonl")).exists() for j in jobs):
        parser.error("use an empty destination for each repeat")
    # Check all selected inputs locally before a billable call. No model sees this loop.
    for j in jobs:
        for s in series(j, samples):
            single(s)
    opt.output.mkdir(exist_ok=True, parents=True)
    for j in jobs:
        run(j, samples, prompts, opt.output / (j["job"] + ".jsonl"), opt.model)


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        worker()
    else:
        main()
