"""Kiểm thử phần runner (Bảo): ca thử verifier, prompt, số liệu và chấm lại từ log."""

import argparse
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from lab19 import run_lab
from lab19.environment import make_task, solve


def quiet(fn, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*args)


class VerifierCaseFileTests(unittest.TestCase):
    def test_all_cases_match_expected_label(self):
        results = run_lab.run_cases()
        self.assertGreaterEqual(len(results), 20)
        for case, status, reason in results:
            with self.subTest(case=case["name"]):
                self.assertEqual(status, case["expected"], reason)

    def test_cases_cover_required_groups(self):
        names = " ".join(c["name"] for c, _, _ in run_lab.run_cases())
        for word in ("tối ưu thứ nhất", "tối ưu thứ hai", "đường đóng", "ngược chiều",
                     "đắt hơn", "sai điểm đầu", "sai điểm đích", "rỗng", "nhiều đáp án"):
            self.assertIn(word, names)


class PromptTests(unittest.TestCase):
    def test_prompt_lists_every_road_once(self):
        for seed in range(20):
            task = make_task(seed)
            prompt = run_lab.build_prompt(task)
            road_lines = [line for line in prompt.splitlines() if line.startswith("- ")]
            self.assertEqual(len(road_lines), len(task["edges"]))
            self.assertEqual(prompt.count(", CLOSED"), sum(e["closed"] for e in task["edges"]))
            self.assertIn(f"Start: {task['start']}", prompt)
            self.assertIn(f"Destination: {task['goal']}", prompt)


def record(task, run, raw, status="?", reason="?"):
    return {"task": task, "run": run, "prompt": "p", "model": "m", "generation": {},
            "raw_output": raw, "status": status, "reason": reason}


class StatsAndRescoreTests(unittest.TestCase):
    def test_pass_rate_is_none_without_graded_runs(self):
        task = make_task(0)
        st = run_lab.compute_stats([record(task, 1, None, "ERROR", "TimeoutError")])
        self.assertIsNone(st["pass_rate"])
        self.assertEqual((st["total_runs"], st["ERROR"]), (1, 1))

    def test_rescore_from_log_without_model(self):
        t0, t1 = make_task(0), make_task(1)
        best0 = json.dumps(solve(t0)[0])
        rows = [
            record(t0, 1, best0),
            record(t0, 2, "```json\n" + best0 + "\n```"),
            record(t1, 1, "[]"),
            record(t1, 2, None, "ERROR", "URLError: connection refused"),
        ]
        with tempfile.TemporaryDirectory() as d:
            runs = Path(d) / "runs.jsonl"
            run_lab.write_jsonl(runs, rows)
            args = argparse.Namespace(out=d, dry_run=False, readme_block=None, doc=None)
            quiet(run_lab.cmd_rescore, args)

            accepted = run_lab.read_jsonl(Path(d) / "accepted.jsonl")
            rejected = run_lab.read_jsonl(Path(d) / "rejected.jsonl")
            st = json.loads((Path(d) / "stats.json").read_text(encoding="utf-8"))

        self.assertEqual([r["status"] for r in accepted], ["PASS"])
        self.assertEqual(len(rejected), 2)
        self.assertTrue(all(r["reason"] for r in rejected))
        self.assertEqual((st["PASS"], st["FAIL"], st["ERROR"]), (1, 2, 1))
        self.assertEqual(st["total_runs"], 4)
        self.assertAlmostEqual(st["pass_rate"], 1 / 3, places=3)
        self.assertEqual(st["tasks_with_pass_and_fail"], 1)

    def test_reads_old_log_format(self):
        task = make_task(2)
        old = {"task": task, "attempt": 1, "prompt": "p", "model": "m",
               "generation_config": {"temperature": 0.7}, "raw_output": "[]",
               "status": "FAIL", "reason": "x"}
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "runs.jsonl"
            path.write_text(json.dumps(old) + "\n", encoding="utf-8")
            (row,) = run_lab.read_jsonl(path)
        self.assertEqual(row["run"], 1)
        self.assertEqual(row["generation"], {"temperature": 0.7})


if __name__ == "__main__":
    unittest.main()
