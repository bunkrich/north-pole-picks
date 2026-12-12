import json
import tempfile
import unittest
from pathlib import Path

from tools import cost_row


def line(**kw):
    return json.dumps(kw) + "\n"


class CostRow(unittest.TestCase):
    def test_counts_each_call_once_and_prices_opus(self):
        u = {"input_tokens": 10, "output_tokens": 1000, "cache_read_input_tokens": 1_000_000,
             "cache_creation_input_tokens": 100_000, "cache_creation": {"ephemeral_1h_input_tokens": 100_000,
                                                                        "ephemeral_5m_input_tokens": 0}}
        msg = {"id": "m1", "model": "claude-opus-5-5", "usage": u}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "sess.jsonl"
            p.write_text(line(type="user", timestamp="2026-12-07T19:00:00Z")
                         + line(type="assistant", timestamp="2026-12-07T19:01:00Z", message=msg)
                         + line(type="assistant", timestamp="2026-12-07T19:01:01Z", message=msg)   # streamed chunk, same id
                         + line(type="user", timestamp="2026-12-07T19:30:00Z"))
            r = cost_row.row("build", "", p)
        self.assertEqual((r["steps"], r["tokens_reread"], r["minutes"], r["date"]), (1, 1_000_000, 30, "2026-12-07"))
        # 10*4 + 1000*20 + 1e6*0.20 + 1e5*8 = 1,020,040 per million = $1.02
        self.assertEqual(r["cost_usd_list"], "1.02")
        self.assertEqual(list(r), cost_row.COLUMNS)

    def test_prices_sonnet(self):
        # The Dec 11, 2026 tag check's tokens (PR #49), logged then with no Sonnet price: now $0.62, not 0.00.
        u = {"input_tokens": 40, "output_tokens": 8290, "cache_read_input_tokens": 2_211_182,
             "cache_creation_input_tokens": 78_432, "cache_creation": {"ephemeral_1h_input_tokens": 78_432,
                                                                       "ephemeral_5m_input_tokens": 0}}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "sess.jsonl"
            p.write_text(line(type="assistant", timestamp="2026-12-11T12:00:00Z",
                              message={"id": "m1", "model": "claude-sonnet-5-5", "usage": u}))
            r = cost_row.row("tagcheck", "", p)
        # 40*2 + 8290*10 + 2,211,182*0.10 + 78,432*4 = 617,826.2 per million
        self.assertEqual((r["cost_usd_list"], r["cost_by_model"]), ("0.62", "claude-sonnet-5-5 0.62"))
        self.assertNotIn("no price known", r["note"])

    def test_haiku_long_prompt_is_priced_per_call(self):
        # Rows from the harness's own costUSD (Dec 12, 2026): 99,172 tokens in + 608 out = $0.0102212 (flat),
        # 100,033 in + 348 out = $0.0508865 (5x), 2 in + 15,832 re-read + 534,494 written (1h) + 106 out = $0.5355516.
        self.assertAlmostEqual(cost_row.call_cost("claude-haiku-5-5", 99_172, 608, 0, 0, 0), 0.0102212, places=10)
        self.assertAlmostEqual(cost_row.call_cost("claude-haiku-5-5", 100_033, 348, 0, 0, 0), 0.0508865, places=10)
        self.assertAlmostEqual(cost_row.call_cost("claude-haiku-5-5", 2, 106, 15_832, 534_494, 0), 0.5355516, places=10)
        # Sonnet has no long-prompt price: 226,654 in + 213 out = $0.455438.
        self.assertAlmostEqual(cost_row.call_cost("claude-sonnet-5-5", 226_654, 213, 0, 0, 0), 0.455438, places=10)
        self.assertIsNone(cost_row.call_cost("claude-unknown", 1, 1, 1, 1, 1))
        call = lambda i, n: line(type="assistant", timestamp="2026-12-12T01:00:00Z",
                                 message={"id": i, "model": "claude-haiku-5-5",
                                          "usage": {"input_tokens": n, "output_tokens": 0}})
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "sess.jsonl"
            p.write_text(call("a", 60_000) + call("b", 60_000))   # two short calls: flat, though 120k together
            self.assertEqual(cost_row.row("build", "", p)["cost_usd_list"], "0.01")

    def test_counts_subagents_and_calls_only_the_harness_saw(self):
        # Shaped like a Dec 12, 2026 run: Sonnet searched the web once; the search ran as a Haiku call that no
        # transcript shows, priced by the harness at $0.0116223 (its tokens plus $0.01 a search).
        sonnet = {"input_tokens": 0, "output_tokens": 1000, "cache_read_input_tokens": 0,
                  "cache_creation_input_tokens": 0}                                   # $0.01
        haiku = {"input_tokens": 0, "output_tokens": 20_000}                          # $0.01, in a subagent
        state = {"type": "cost-state", "totalCostUSD": 0.0316223, "modelUsage": {
            "claude-sonnet-5-5": {"costUSD": 0.01},
            "claude-haiku-5-5": {"costUSD": 0.0216223, "webSearchRequests": 1}}}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "sess.jsonl"
            p.write_text(line(type="assistant", timestamp="2026-12-12T01:00:00Z",
                              message={"id": "m1", "model": "claude-sonnet-5-5", "usage": sonnet})
                         + line(**state)
                         + line(type="assistant", timestamp="2026-12-12T01:05:00Z",   # after the checkpoint
                                message={"id": "m3", "model": "claude-sonnet-5-5", "usage": sonnet}))
            (Path(d) / "sess" / "subagents").mkdir(parents=True)
            (Path(d) / "sess" / "subagents" / "agent-a1.jsonl").write_text(
                line(type="assistant", timestamp="2026-12-12T00:59:00Z", isSidechain=True,
                     message={"id": "m2", "model": "claude-haiku-5-5", "usage": haiku}))
            r = cost_row.row("tagcheck", "", p)
        self.assertEqual((r["model"], r["steps"], r["tokens_out"]), ("claude-haiku-5-5+claude-sonnet-5-5", 3, 22_000))
        # Sonnet 0.01 + 0.01 (two calls), Haiku 0.01 (subagent) + 0.0116223 (seen only by the harness).
        self.assertEqual(r["cost_by_model"], "claude-haiku-5-5 0.02; claude-sonnet-5-5 0.02")
        self.assertEqual(r["cost_usd_list"], "0.04")
        self.assertIn("includes 1 subagent transcript(s)", r["note"])
        self.assertIn("claude-haiku-5-5 $0.01 (1 web searches)", r["note"])


if __name__ == "__main__":
    unittest.main()


class Increment(unittest.TestCase):
    def test_second_row_for_a_session_counts_only_the_increase(self):
        import csv
        import tempfile
        from pathlib import Path
        from tools import cost_row
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "cost-log.csv"
            first = {"date": "2026-12-09", "kind": "build", "minutes": 18, "model": "m", "steps": 100, "tokens_new": 10,
                     "tokens_reread": 1000, "tokens_written": 50, "tokens_out": 5, "cost_usd_list": "8.99",
                     "cost_by_model": "m 8.99", "session": "s1", "note": "audit"}
            with log.open("w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=cost_row.COLUMNS)
                w.writeheader()
                w.writerow(first)
            later = first | {"minutes": 60, "steps": 250, "tokens_new": 30, "tokens_reread": 3000, "tokens_written": 80,
                             "tokens_out": 12, "cost_usd_list": "20.50", "note": "follow-up"}
            r = cost_row.increment(later, log)
            self.assertEqual((r["minutes"], r["steps"], r["tokens_new"], r["tokens_out"], r["cost_usd_list"]),
                             (42, 150, 20, 7, "11.51"))
            self.assertIn("session total $20.50", r["note"])
            self.assertEqual(cost_row.increment(later | {"session": "other"}, log)["cost_usd_list"], "20.50")
