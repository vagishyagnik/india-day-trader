import json
import os
import stat
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
for sub in ("lib", "tools"):
    sys.path.insert(0, os.path.join(ROOT, sub))
import common  # noqa: E402
import setup as setup_tool  # noqa: E402


def answers(*vals):
    it = iter(vals)
    return lambda prompt="": next(it)


class SetupTests(unittest.TestCase):
    def test_first_run_writes_config_and_private_env(self):
        with tempfile.TemporaryDirectory() as d:
            rc = setup_tool.run([], base=d, ask=answers("200000", "mykey"), ask_secret=lambda p: "mysecret")
            self.assertEqual(rc, 0)
            cfg = json.load(open(os.path.join(d, "trader", "config.json")))
            self.assertEqual(cfg["budget_inr"], 200000)
            self.assertEqual(cfg["max_loss_per_trade_inr"], 2000)
            self.assertEqual(cfg["max_daily_loss_inr"], 6000)
            self.assertTrue(cfg["paper"])
            env = os.path.join(d, "trader", ".env")
            self.assertEqual(stat.S_IMODE(os.stat(env).st_mode), 0o600)
            self.assertIn("KITE_API_SECRET=mysecret", open(env).read())
            self.assertTrue(os.path.exists(os.path.join(d, "trader", ".gitignore")))

    def test_bad_budget_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(setup_tool.run([], base=d, ask=answers("abc")), 1)

    def test_existing_config_kept(self):
        with tempfile.TemporaryDirectory() as d:
            setup_tool.run([], base=d, ask=answers("100000", "k"), ask_secret=lambda p: "s")
            path = os.path.join(d, "trader", "config.json")
            cfg = json.load(open(path))
            cfg["max_trades_per_day"] = 5
            json.dump(cfg, open(path, "w"))
            setup_tool.run([], base=d, ask=answers("k2"), ask_secret=lambda p: "s2")
            self.assertEqual(json.load(open(path))["max_trades_per_day"], 5)

    def test_live_requires_exact_phrase_and_can_be_disabled(self):
        with tempfile.TemporaryDirectory() as d:
            setup_tool.run([], base=d, ask=answers("100000", "k"), ask_secret=lambda p: "s")
            path = os.path.join(d, "trader", "config.json")
            self.assertEqual(setup_tool.run(["--enable-live"], base=d, ask=answers("yes")), 1)
            self.assertTrue(json.load(open(path))["paper"])
            self.assertEqual(setup_tool.run(["--enable-live"], base=d, ask=answers(setup_tool.LIVE_PHRASE)), 0)
            self.assertFalse(json.load(open(path))["paper"])
            self.assertEqual(setup_tool.run(["--disable-live"], base=d), 0)
            self.assertTrue(json.load(open(path))["paper"])

    def test_check_never_prints_secret(self):
        with tempfile.TemporaryDirectory() as d:
            setup_tool.run([], base=d, ask=answers("100000", "KEY123"), ask_secret=lambda p: "SECRET456")
            out = "\n".join(setup_tool.status(d))
            self.assertNotIn("KEY123", out)
            self.assertNotIn("SECRET456", out)
            self.assertIn("PAPER", out)


class EnvTests(unittest.TestCase):
    def test_load_env_does_not_override(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, ".env")
            open(p, "w").write("# c\nIDT_T1=a\nIDT_T2='b'\n")
            os.environ["IDT_T1"] = "keep"
            os.environ.pop("IDT_T2", None)
            try:
                common.load_env(p)
                self.assertEqual(os.environ["IDT_T1"], "keep")
                self.assertEqual(os.environ["IDT_T2"], "b")
            finally:
                os.environ.pop("IDT_T1", None)
                os.environ.pop("IDT_T2", None)

    def test_missing_env_file_ok(self):
        self.assertEqual(common.load_env("/nonexistent/.env"), [])


if __name__ == "__main__":
    unittest.main()
