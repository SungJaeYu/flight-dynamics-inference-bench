"""Inspect request structure using fresh Codex CLI processes and a local mock.

This test never sends credentials, a real prompt or a benchmark record. The
collector never prints message contents or persists HTTP bodies.
"""

import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler


class Collector(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_error(404)

    def do_POST(self):
        if self.path != "/v1/responses" or self.headers.get("authorization"):
            self.send_error(400)
            return
        self.server.requests.append(
            json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        )
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        message = dict(
            type="message",
            id="msg_probe",
            role="assistant",
            status="completed",
            content=[dict(type="output_text", text="OK", annotations=[])],
        )
        reply = dict(
            id="resp_probe", status="completed", object="response", output=[message]
        )
        events = [
            dict(
                type="response.created",
                response=dict(
                    id="resp_probe", object="response", status="in_progress", output=[]
                ),
            ),
            dict(type="response.output_item.done", output_index=0, item=message),
            dict(type="response.completed", response=reply),
        ]
        for event in events:
            self.wfile.write(
                (
                    "event: " + event["type"] + "\ndata: " + json.dumps(event) + "\n\n"
                ).encode()
            )


def audit(server, root):
    # Same disposable home for all processes. No real profile or API key.
    home = root / "profile"
    home.mkdir()
    env = dict(
        PATH=os.environ["PATH"],
        HOME=str(home),
        CODEX_HOME=str(home),
        NO_PROXY="*",
        LANG="C.UTF-8",
    )
    provider = (
        'model_providers.probe={name="Local",base_url="http://127.0.0.1:'
        + str(server.server_port)
        + '/v1",wire_api="responses",requires_openai_auth=false,request_max_retries=0,stream_max_retries=0}'
    )
    base = [
        "codex",
        "exec",
        "--ephemeral",
        "--ignore-user-config",
        "--skip-git-repo-check",
        "--sandbox",
        "read-only",
        "--disable",
        "memories",
        "--disable",
        "shell_tool",
        "-c",
        "project_doc_max_bytes=0",
        "-c",
        'model_provider="probe"',
        "-c",
        provider,
        "-m",
        "gpt-6.3-astra",
        "--json",
        "-",
    ]
    tokens = [secrets.token_hex(20) for _ in range(3)]
    threads = set()
    for i, token in enumerate(tokens):
        work = root / str(i)
        work.mkdir()
        result = subprocess.run(
            base,
            input=token,
            text=True,
            cwd=work,
            env=env,
            capture_output=True,
            timeout=45,
        )
        if result.returncode != 0 or len(server.requests) != i + 1:
            raise RuntimeError("Run failed or local request count is unexpected")
        thread = next(
            json.loads(line)["thread_id"]
            for line in result.stdout.splitlines()
            if json.loads(line)["type"] == "thread.started"
        )
        if thread in threads:
            raise RuntimeError("Thread reused")
        threads.add(thread)
        body = server.requests[-1]
        wire = json.dumps(body)
        if (
            token not in wire
            or any(t in wire for t in tokens[:i])
            or body.get("previous_response_id")
        ):
            raise RuntimeError("Missing current token or detected prior context")
        print(
            json.dumps(
                dict(
                    case=i,
                    roles=[m.get("role", m["type"]) for m in body["input"]],
                    tool_entries=len(body.get("tools", [])),
                    prior_token=False,
                )
            )
        )
    print("Three distinct threads. Mock HTTP responses only.")


def main():
    with ThreadingHTTPServer(("127.0.0.1", 0), Collector) as server:
        server.requests = []
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                audit(server, Path(tmp))
        finally:
            server.shutdown()
            t.join(5)


if __name__ == "__main__":
    main()
