"""Offline local mock. No account, no remote API, no real model responses."""

from runner import *
from http.server import BaseHTTPRequestHandler as Collector, ThreadingHTTPServer
from PIL import Image
import io


class Mock(Collector):
    def log_message(self, *args):
        pass

    def do_POST(self):
        if self.path != "/v1/responses" or self.headers.get("authorization"):
            return self.send_error(400)
        b = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        n = len(self.server.requests)
        self.server.requests.append(b)
        if n == 0:
            print(
                "tools",
                [
                    (x.get("name"), [v.get("name") for v in x.get("tools", [])])
                    for x in b["tools"]
                ],
            )
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        answer = {"aircraft": "test", "mass": 100, "lift": 10, "thrust": 20, "drag": 1}
        if n < 5:
            message = dict(
                type="function_call",
                id=f"fc_{n}",
                call_id=f"call_{n}",
                namespace="mcp__meter",
                name="commit",
                arguments=json.dumps(answer),
                status="completed",
            )
        else:
            message = dict(
                type="message",
                id=f"msg_{n}",
                role="assistant",
                status="completed",
                content=[dict(type="output_text", text="DONE", annotations=[])],
            )
        reply = dict(
            id=f"resp_{n}", status="completed", object="response", output=[message]
        )
        for e in [
            dict(
                type="response.created",
                response=dict(
                    id=f"resp_{n}", object="response", status="in_progress", output=[]
                ),
            ),
            dict(type="response.output_item.done", output_index=0, item=message),
            dict(type="response.completed", response=reply),
        ]:
            self.wfile.write(
                ("event: " + e["type"] + "\ndata: " + json.dumps(e) + "\n\n").encode()
            )


def trial(j):
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(
        ("127.0.0.1", 0), Mock
    ) as srv, socket.socket() as meter:
        srv.requests = []
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        meter.bind(("127.0.0.1", 0))
        meter.listen(1)
        meter.settimeout(0.25)
        d = Path(tmp)
        env, work = scratch(d)
        env["NO_PROXY"] = "*"
        a, b = secrets.token_hex(20), secrets.token_hex(20)
        (d / "AGENTS.md").write_text(a)
        (work / "AGENTS.md").write_text(b)
        provider = (
            'model_providers.offline={name="Local",base_url="http://127.0.0.1:'
            + str(srv.server_port)
            + '/v1",wire_api="responses",requires_openai_auth=false,request_max_retries=0,stream_max_retries=0}'
        )
        ticks = list(clock(j))
        assert len(ticks) == 5
        t, o, im = ticks[0]
        cmd = args(str(meter.getsockname()[1]) + ".local", j["effort"]) + [
            "-c",
            'model_provider="offline"',
            "-c",
            provider,
        ]
        if im:
            (d / "frame.png").write_bytes(im)
            cmd += ["--image", str(d / "frame.png")]
        cmd += ["--json", "-"]
        with subprocess.Popen(
            cmd,
            env=env,
            cwd=work,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        ) as proc:

            def serve():
                for i in range(5):
                    while proc.poll() is None:
                        try:
                            c, _ = meter.accept()
                        except socket.timeout:
                            continue
                        with c:
                            raw = c.makefile("rb").readline()
                            assert raw.startswith(b"local ")
                            parse_reply(raw.split(b" ", 1)[1])
                            c.sendall(
                                (b"END" if i == 4 else contents(*ticks[i + 1][1:]))
                                + b"\n"
                            )
                        break

            th = threading.Thread(target=serve, daemon=True)
            th.start()
            out, err = proc.communicate(input=question(j, o).encode(), timeout=45)
            th.join(2)
            print("exit", proc.returncode, len(srv.requests), "requests")
            print(
                [
                    row.get("message", row.get("item", {}).get("message", ""))[:220]
                    for row in [json.loads(line) for line in out.splitlines()]
                    if row.get("type") == "error"
                    or row.get("item", {}).get("type") == "error"
                ]
            )
            assert len(srv.requests) == 6
            for n, request in enumerate(srv.requests):
                msg = json.dumps(request)
                assert not any(val in msg for val in (a, b))
                assert (
                    question(j, o)
                    in json.dumps(request["input"], ensure_ascii=False).replace(
                        "\\n", "\n"
                    )
                    or n
                )
                assert request["reasoning"]["effort"] == j["effort"]
                images = []

                def walk(z):
                    if isinstance(z, dict):
                        if z.get("type") == "input_image":
                            images.append(z.get("image_url"))
                        for v in z.values():
                            walk(v)
                    elif isinstance(z, list):
                        for v in z:
                            walk(v)

                walk(request["input"])
                print(
                    "request",
                    n,
                    "images",
                    len(images),
                    "obs",
                    sum(bool(v[1]) and v[1] in msg for v in ticks),
                )
                if n < 5:
                    assert not ticks[n][1] or ticks[n][1] in msg
                    assert not any(v[1] and v[1] in msg for v in ticks[n + 1 :])
                    if im:
                        assert len(images) == n + 1, "incorrect number of frames"
                        for src, (_, _, png) in zip(images, ticks):
                            shown = Image.open(
                                io.BytesIO(base64.b64decode(src.split(",")[1]))
                            ).convert("RGB")
                            assert (
                                shown.tobytes()
                                == Image.open(io.BytesIO(png)).convert("RGB").tobytes()
                            )
            assert "END" in str(srv.requests[-1]["input"])
        srv.shutdown()


if __name__ == "__main__":
    for group, arm in [("Weather", "GU"), ("Prompt", "F"), ("Sensor", "V1")]:
        trial(next(j for j in JOBS.values() if j["group"] == group and j["arm"] == arm))
