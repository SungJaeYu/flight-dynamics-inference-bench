"""Lockstep CLI adapter. One process per trajectory and just one observation at a time."""

from pathlib import Path
import base64, secrets, argparse, json, csv, subprocess, sys, os, hashlib, tempfile, threading, socket, time, math, shutil

ROOT = Path(__file__).resolve().parent
SRC = ROOT.parent / "data"
RUNS = ROOT.parent / "runs"
MODEL = "gpt-6.3-astra"
EFFECT = ["low", "medium", "high", "xhigh"]
POST = "\nUse only the commit tool. Submit exactly one call at a time for the current measurement. Do not batch calls. After the tool returns the next measurement, repeat. When it returns END, reply only DONE."


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


PROMPTS = json.loads((SRC / "prompts.json").read_text())
with (SRC / "plan.csv").open() as f:
    JOBS = {j["job"]: j for j in csv.DictReader(f)}
with (SRC / "stimuli.csv").open() as f:
    SAMPLES = {s["sample"]: s for s in csv.DictReader(f)}


def clock(j):
    for i in range(int(j["count"])):
        t = int(j["start"]) + int(j["step"]) * i
        row = SAMPLES[j["stream"] + "@" + str(t)]
        assert int(row["t"]) == t
        im = b""
        if row["image"]:
            frame = (SRC / "frames" / row["image"]).resolve()
            assert frame.parent == (SRC / "frames").resolve() and frame.suffix == ".png"
            im = frame.read_bytes()
        yield t, row["text"], im


def question(j, obs):
    return PROMPTS[j["prompt"]] + POST + ("\n" + obs if obs else "")


def digest(im):
    return hashlib.sha256(im).hexdigest() if im else ""


def contents(obs, im):
    if not im:
        return obs.encode()
    ls = [{"type": "text", "text": obs}] if obs else []
    ls.append(
        {
            "type": "image",
            "mimeType": "image/png",
            "data": base64.b64encode(im).decode("ascii"),
        }
    )
    return b"FRAME " + json.dumps(ls, separators=(",", ":")).encode()


def args(sock, effort):
    # No model permission to run shell commands or retrieve other projects.
    meter = (
        "mcp_servers.meter={command="
        + json.dumps(sys.executable)
        + ',args=["-I",'
        + json.dumps(str(ROOT / "meter.py"))
        + ","
        + json.dumps(str(sock))
        + '],required=true,startup_timeout_sec=35,tools.commit.approval_mode="approve"}'
    )
    cmd = [
        "codex",
        "exec",
        "--ephemeral",
        "--ignore-user-config",
        "--skip-git-repo-check",
        "--sandbox",
        "read-only",
        "-m",
        MODEL,
    ]
    for feature in ("memories", "shell_tool", "multi_agent", "apps", "view_image"):
        cmd += ["--disable", feature]
    for setting in [
        "project_doc_max_bytes=0",
        'web_search="disabled"',
        "model_reasoning_effort=" + json.dumps(effort),
        meter,
    ]:
        cmd += ["-c", setting]
    return cmd


def parse_reply(raw):
    x = json.loads(raw)
    if set(x) != set("aircraft mass lift thrust drag".split()):
        raise ValueError("fields")
    if not isinstance(x["aircraft"], str) or len(x["aircraft"]) > 180:
        raise ValueError("aircraft")
    for k in x:
        if k != "aircraft" and (
            type(x[k]) not in (float, int) or not math.isfinite(x[k])
        ):
            raise ValueError("numeric")
    if x["mass"] <= 0:
        raise ValueError("nonpositive mass")
    return x


def scratch(d):
    h = d / "profile"
    w = d / "work"
    h.mkdir(mode=0o700)
    w.mkdir(mode=0o700)
    return (
        dict(HOME=str(h), CODEX_HOME=str(h), PATH=os.environ["PATH"], LANG="C.UTF-8"),
        w,
    )


def real_environment(d):
    env, work = scratch(d)
    login = (
        Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "auth.json"
    ).resolve()
    if not login.is_file():
        raise RuntimeError("Login unavailable")
    home = Path(env["CODEX_HOME"])
    # Reuse the CLI's own authenticated session without reading or exporting its contents.
    (home / "auth.json").symlink_to(login)
    assert list(home.iterdir()) == [home / "auth.json"] and not list(work.iterdir())
    for key in (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "WS_PROXY",
        "WSS_PROXY",
        "NO_PROXY",
        "http_proxy",
        "https_proxy",
        "no_proxy",
        "all_proxy",
        "ws_proxy",
        "wss_proxy",
        "SSL_CERT_FILE",
        "CODEX_PROXY_CERT",
        "CODEX_NETWORK_PROXY_ACTIVE",
        "CODEX_NO_UPDATE",
    ):
        if key in os.environ:
            env[key] = os.environ[key]
    return env, work


def run(job, rep):
    assert job in JOBS and rep in range(1, 6)
    j = JOBS[job]
    case, effort = int(j["case"]), j["effort"]
    key = f"{job}_{rep}"
    out = RUNS / "logs"
    out.mkdir(exist_ok=True, parents=True)
    checks = RUNS / "checks"
    checks.mkdir(exist_ok=True, parents=True)
    path = out / (key + ".jsonl")
    if path.exists() or (checks / (key + ".json")).exists():
        raise FileExistsError(key)
    with tempfile.TemporaryDirectory() as tmp, socket.socket(socket.AF_INET) as server:
        d = Path(tmp)
        env, work = real_environment(d)
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        server.settimeout(0.5)
        nonce = secrets.token_hex(20)
        endpoint = str(server.getsockname()[1]) + "." + nonce
        cmd = args(endpoint, effort)
        stream = clock(j)
        t, obs, im = next(stream)
        if im:
            (d / "frame.png").write_bytes(im)
            cmd += ["--image", str(d / "frame.png")]
        cmd += ["--json", "-"]
        initial = question(j, obs)
        now = time.monotonic
        begin = now()
        status = dict(
            job=job,
            case=case,
            effort=effort,
            rep=rep,
            requested_model=MODEL,
            prompt_sha=sha(initial),
            thread_hash="",
            steps=0,
            started=time.time(),
            work_hash=sha(str(work)),
            errors=[],
            other_tools=0,
            finished=False,
        )

        def audit():
            tmpfile = checks / (key + ".tmp")
            with tmpfile.open("w") as f:
                json.dump(status, f, indent=1)
            tmpfile.replace(checks / (key + ".json"))

        with subprocess.Popen(
            cmd,
            env=env,
            cwd=work,
            text=True,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf8",
        ) as proc:
            done = threading.Event()

            def read():
                try:
                    for line in proc.stdout:
                        e = json.loads(line)
                        k = e.get("type")
                        if k == "thread.started":
                            status["thread_hash"] = sha(e["thread_id"])
                        if k == "turn.started":
                            status["turn_s"] = now() - begin
                        if k == "turn.completed":
                            status["usage"] = e.get("usage")
                            status["finished"] = True
                        if k == "item.completed":
                            it = e.get("item", {})
                            if (
                                it.get("type") == "mcp_tool_call"
                                and it.get("status") != "completed"
                            ):
                                print(
                                    key, "MCP", it.get("status"), "failure", flush=True
                                )
                            if (
                                it.get("type") == "agent_message"
                                and status["steps"] < 1
                            ):
                                print(key, "initial text before tool", flush=True)
                        if k == "item.started":
                            item = e.get("item", {})
                            if item.get("type") == "mcp_tool_call":
                                if (
                                    item.get("server") != "meter"
                                    or item.get("tool") != "commit"
                                ):
                                    status["other_tools"] += 1
                            elif item.get("type") in (
                                "command_execution",
                                "web_search",
                                "file_change",
                                "collab_tool_call",
                            ):
                                status["other_tools"] += 1
                        if (
                            k in ("error", "turn.failed")
                            or e.get("item", {}).get("type") == "error"
                        ):
                            msg = str(
                                e.get("message")
                                or e.get("error", {}).get("message")
                                or e.get("item", {}).get("message", "")
                            )
                            # The exporter never persists detailed errors.
                            code = next(
                                (
                                    k
                                    for k in [
                                        "usage limit",
                                        "quota",
                                        "limit reached",
                                        "out of credits",
                                        "not supported",
                                        "model metadata",
                                        "401",
                                        "403",
                                        "429",
                                        "500",
                                        "502",
                                        "unauthorized",
                                        "timed out",
                                        "reconnecting",
                                        "failed to start",
                                        "network",
                                        "disconnected",
                                        "rate limit",
                                        "timeout",
                                    ]
                                    if k in msg.lower()
                                ),
                                "other",
                            )
                            status["errors"].append(code)
                            if (
                                code == "model metadata"
                                and not status["steps"]
                                and proc.poll() is None
                            ):
                                # This process would use a different runtime profile. Exclude it before another step.
                                proc.terminate()
                            if code == "other":
                                print(key, "uncategorized error", flush=True)
                finally:
                    done.set()

            def stderr():
                for line in proc.stderr:
                    if "error" in line.lower():
                        if "websocket" in line.lower():
                            status["ws_issue"] = True
                        if "initialize" in line.lower():
                            status["startup_issue"] = True

            th = threading.Thread(target=read, daemon=True)
            th.start()
            err = threading.Thread(target=stderr, daemon=True)
            err.start()
            try:
                proc.stdin.write(initial)
                proc.stdin.close()
                start = now()
                while True:
                    try:
                        c, _ = server.accept()
                    except socket.timeout:
                        if done.is_set() or proc.poll() is not None:
                            break
                        if now() - start > 220:
                            raise TimeoutError("step")
                        continue
                    with c:
                        c.settimeout(10)
                        raw = c.makefile("rb").readline(6000)
                        tag, _, raw = raw.partition(b" ")
                        if not secrets.compare_digest(tag, nonce.encode()):
                            raise RuntimeError("unauthorized")
                        result = parse_reply(raw)
                        if not status["thread_hash"] or status["other_tools"]:
                            raise RuntimeError("unexpected tool or thread")
                        end = now()
                        if t != int(j["start"]) + int(j["step"]) * status["steps"]:
                            raise RuntimeError("clock drift")
                        lag = (
                            end - start
                            if status["steps"]
                            else end - begin - status.get("turn_s", 0)
                        )
                        row = dict(
                            job=job,
                            image_sha=digest(im),
                            case=case,
                            effort=effort,
                            rep=rep,
                            t=t,
                            obs_sha=sha(obs),
                            prompt_sha=sha(initial),
                            thread_hash=status["thread_hash"],
                            lag_s=round(lag, 5),
                            result=result,
                        )
                        with path.open("x" if status["steps"] == 0 else "a") as f:
                            f.write(
                                json.dumps(row, ensure_ascii=False, allow_nan=False)
                                + "\n"
                            )
                            f.flush()
                            os.fsync(f.fileno())
                        status["steps"] += 1
                        audit()
                        if status["steps"] == int(j["count"]):
                            c.sendall(b"END\n")
                            break
                        t, obs, im = next(stream)
                        start = now()
                        c.sendall(contents(obs, im) + b"\n")
                proc.wait(timeout=75)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
                th.join(4)
                err.join(4)
                status.update(
                    elapsed_s=round(now() - begin, 2), exit_code=proc.returncode
                )
                audit()
                print(
                    key,
                    "steps",
                    status["steps"],
                    "finished",
                    status["finished"],
                    "issues",
                    status["errors"][:3],
                    "time",
                    status["elapsed_s"],
                    flush=True,
                )
    return (
        status["steps"] == int(j["count"])
        and not status["other_tools"]
        and status["finished"]
        and status["exit_code"] == 0
        and "model metadata" not in status["errors"]
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--job", help="One condition ID from data/plan.csv")
    cli.add_argument("--rep", type=int, choices=range(1, 6), default=1)
    cli.add_argument(
        "--live",
        action="store_true",
        help="Start a new CLI session using the current subscription",
    )
    opt = cli.parse_args()
    if opt.job is not None and opt.job not in JOBS:
        cli.error("unknown job ID")
    if not opt.job:
        if opt.live:
            cli.error("choose exactly one --job")
        print(
            len(JOBS),
            "conditions,",
            sum(int(j["count"]) for j in JOBS.values()),
            "estimates per repeat",
        )
    else:
        j = JOBS[opt.job]
        print(
            j["group"],
            opt.job,
            j["effort"],
            j["count"],
            "observations, repeat",
            opt.rep,
        )
        if opt.live:
            for _ in clock(j):
                pass
            sys.exit(0 if run(opt.job, opt.rep) else 1)
