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


if __name__ == "__main__":
    unittest.main()
