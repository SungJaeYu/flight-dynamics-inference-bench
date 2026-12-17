"""Exercise the real SDK and worker against a loopback-only Responses stub."""

import json
import os
from queue import Queue
from threading import Thread
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from websockets.sync.server import serve

import isolated


class InputPipe(Queue):
    def readline(self):
        return self.get()

    def __iter__(self):
        return iter(self.readline, None)


class TransportTest(unittest.TestCase):
    def setUp(self):
        # Neither the SDK nor the worker sees credentials or proxy settings.
        environment = patch.object(
            os, "environ", {"OPENAI_API_KEY": "dummy", "NO_PROXY": "*"}
        )
        environment.start()
        self.addCleanup(environment.stop)
        import openai

        self.connections = []
        self.committed = []
        self.invalid_at = None
        server = serve(self.handle, "127.0.0.1", 0)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(server.shutdown)
        local = f"127.0.0.1:{server.socket.getsockname()[1]}/v1"
        sdk = openai.OpenAI

        def local_client(**options):
            options.update(
                base_url="http://" + local, websocket_base_url="ws://" + local
            )
            return sdk(**options)

        redirect = patch.object(openai, "OpenAI", local_client)
        redirect.start()
        self.addCleanup(redirect.stop)

    def handle(self, ws):
        case = len(self.connections)
        requests = []
        self.connections.append(requests)
        for message in ws:
            step = len(requests)
            requests.append((json.loads(message), len(self.committed)))
            answer = dict(
                aircraft="dummy",
                mass=1,
                lift=2,
                thrust=3,
                drag=4,
                east=step,
                north=case,
                up=0,
            )
            if self.invalid_at == step:
                answer["mass"] = -1
            output = dict(
                type="message",
                role="assistant",
                status="completed",
                id=f"msg_{case}_{step}",
                content=[
                    dict(type="output_text", text=json.dumps(answer), annotations=[])
                ],
            )
            reply = dict(
                id=f"resp_{case}_{step}",
                object="response",
                model="dummy",
                status="completed",
                output=[output],
            )
            ws.send(
                json.dumps(
                    dict(
                        type="response.completed", sequence_number=step, response=reply
                    )
                )
            )

    def run_case(self, case):
        # Replace only the worker's pipes with in-memory queues.
        incoming, outgoing = InputPipe(), Queue()
        incoming.put(json.dumps(dict(model="dummy", effort="low", prompt="test")))

        def worker():
            try:
                isolated.worker()
            except Exception as exc:
                outgoing.put(exc)

        def read():
            reply = outgoing.get(timeout=10)
            if isinstance(reply, Exception):
                raise reply
            return reply

        def receive(content):
            incoming.put(json.dumps(content))
            return json.loads(read())

        def observations():
            for step in range(3):
                self.assertEqual(len(self.committed), 3 * case + step)
                yield dict(t=step, text=f"obs_{case}_{step}", image="")

        with patch.object(
            isolated, "sys", SimpleNamespace(stdin=incoming)
        ), patch.object(
            isolated, "print", lambda value, **kw: outgoing.put(value), create=True
        ):
            thread = Thread(target=worker, daemon=True)
            thread.start()
            try:
                self.assertEqual(read(), "READY")
                isolated.decide(observations(), receive, self.committed.append)
            finally:
                incoming.put(None)
                thread.join(5)
                self.assertFalse(thread.is_alive())

    def test_independent_cases(self):
        self.run_case(0)
        self.run_case(1)
        self.assertEqual(list(map(len, self.connections)), [3, 3])
        self.assertEqual(len(self.committed), 6)
        for case, messages in enumerate(self.connections):
            for step, (body, saved) in enumerate(messages):
                self.assertEqual(saved, 3 * case + step)
                self.assertEqual(body["type"], "response.create")
                self.assertIs(body["store"], False)
                self.assertEqual(body["tools"], [])
                self.assertNotIn("conversation", body)
                self.assertEqual(
                    body["input"],
                    [
                        dict(
                            type="message",
                            role="user",
                            content=[
                                dict(type="input_text", text=f"obs_{case}_{step}")
                            ],
                        )
                    ],
                )
                if step == 0:
                    self.assertNotIn("previous_response_id", body)
                else:
                    self.assertEqual(
                        body["previous_response_id"], f"resp_{case}_{step-1}"
                    )
                record = self.committed[saved]
                self.assertEqual(
                    record["response"], isolated.digest(f"resp_{case}_{step}".encode())
                )
                self.assertEqual(
                    (record["result"]["north"], record["result"]["east"]), (case, step)
                )

    def test_invalid_response_stops_case(self):
        self.invalid_at = 1
        with self.assertRaisesRegex(ValueError, "nonpositive"):
            self.run_case(0)
        self.assertEqual(list(map(len, self.connections)), [2])
        self.assertEqual(len(self.committed), 1)
