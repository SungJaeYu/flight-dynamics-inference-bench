"""Offline protocol checks. Run frameset.py once before the image tests."""

from collections import defaultdict
from pathlib import Path

import json, re, tempfile, unittest
import isolated as bench
from score_api import summarize


def stub():
    return dict(
        aircraft="fixture", mass=1, lift=2, thrust=3, drag=4, east=0, north=0, up=0
    )


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs, cls.samples, cls.prompts = bench.materials()

    def test_every_turn(self):
        calls = 0
        for j in self.jobs:
            saved = []
            cfg = dict(
                model="dummy", effort=j["effort"], prompt=self.prompts[j["prompt"]]
            )
            pending = []

            def stream():
                for i, s in enumerate(bench.series(j, self.samples)):
                    self.assertEqual(len(saved), i)
                    self.assertFalse(pending)
                    pending.append(s)
                    yield s

            def receive(content):
                s = pending.pop()
                self.assertEqual(bench.single(s), content)
                p = saved[-1]["response"] if saved else None
                b = bench.request(cfg, content, p)
                self.assertEqual(len(b["input"]), 1)
                self.assertEqual(b["input"][0]["content"], content)
                self.assertEqual(b["instructions"], cfg["prompt"])
                self.assertEqual(b["tools"], [])
                self.assertIs(b["store"], False)
                self.assertNotIn("conversation", b)
                self.assertEqual("previous_response_id" in b, bool(saved))
                self.assertEqual(b.get("previous_response_id"), p)
                self.assertLessEqual(
                    len([x for x in content if x["type"] == "input_image"]), 1
                )
                if s["text"]:
                    self.assertEqual(re.findall(r"t=(\d+) s", s["text"]), [s["t"]])
                return dict(parent=p, response=f"id{len(saved)}", result=stub())

            bench.decide(stream(), receive, saved.append)
            self.assertEqual(len(saved), int(j["count"]))
            calls += len(saved)
        self.assertEqual((len(self.jobs), calls), (621, 4833))

    def test_same_inputs(self):
        by_case = defaultdict(dict)
        records = {(int(r["case"]), int(r["t"])): r for r in bench.read("points.csv")}
        for j in self.jobs:
            if j["group"] not in ("Main", "Reset"):
                continue
            sequence = list(bench.series(j, self.samples))
            k = int(j["case"])
            for s in sequence:
                r = records[k, int(s["t"])]
                p = [float(r[a]) for a in ("east", "north", "up")]
                v = [float(r[a]) for a in ("ve", "vn", "vu")]
                self.assertEqual(
                    s["text"],
                    f"t={r['t']} s | position ENU m {p} | velocity ENU m/s {v}",
                )
                self.assertFalse(s["image"])
            by_case[k, int(j["arm"])][j["effort"]] = (j["prompt"], sequence)
        self.assertEqual(len(by_case), 96)
        for (k, width), conditions in by_case.items():
            self.assertEqual(set(conditions), {"low", "medium", "high", "xhigh"})
            prompt, full = by_case[k, 120]["low"]
            for comp, short in conditions.values():
                self.assertEqual(comp, prompt)
                self.assertEqual(short, full[-(width // 10 + 1) :])

    def test_reset_and_failure(self):
        s = next(bench.series(self.jobs[0], self.samples))
        for broken in ["prior", "duplicate", "write"]:
            committed = []

            def receive(x):
                return dict(
                    parent=(
                        "foreign"
                        if broken == "prior"
                        else ("ID" if committed else None)
                    ),
                    response="ID",
                    result=stub(),
                )

            def save(e):
                if broken == "write":
                    raise OSError
                committed.append(e)

            with self.assertRaises((RuntimeError, OSError)):
                bench.decide([s, s], receive, save)
            self.assertEqual(len(committed), int(broken == "duplicate"))

    def test_scoring(self):
        j = self.jobs[0]
        config = dict(
            model="dummy", effort=j["effort"], prompt=self.prompts[j["prompt"]]
        )
        with tempfile.TemporaryDirectory() as td:
            paths = []
            for rnd in ["A", "B"]:
                output = Path(td) / rnd
                output.mkdir()
                path = output / (j["job"] + ".jsonl")
                paths.append(output)
                logs = []

                def receive(x):
                    return dict(
                        parent=logs[-1]["response"] if logs else None,
                        response=rnd + str(len(logs)),
                        result=stub(),
                        requested_model="dummy",
                        model="dummy",
                        config=bench.digest(bench.encoded(config)),
                    )

                bench.decide(bench.series(j, self.samples), receive, logs.append)
                path.write_text("".join(json.dumps(v) + "\n" for v in logs))
            rows = summarize(*paths)
            self.assertEqual(len(rows), 13)
            self.assertTrue(
                all(r["equal_all"] and r["repeat_distance_m"] == 0 for r in rows)
            )
            path.write_text("")
            with self.assertRaises(ValueError):
                summarize(*paths)


if __name__ == "__main__":
    unittest.main()
