import datetime
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import nse  # noqa: E402

RES = {"desc": "Outcome of Board Meeting", "attchmntText": "X has submitted the financial results for the period ended Sep 30"}
CALL = {"desc": "Analysts/Institutional Investor Meet/Con. Call Updates", "attchmntText": "Transcript"}
OTHER = {"desc": "Outcome of Board Meeting", "attchmntText": "Outcome of Investment Committee"}


class FakeSession(nse.Session):
    def __init__(self, bodies):
        super().__init__(pause=0, sleep=lambda s: None)
        self.bodies, self.urls = list(bodies), []

    def _open(self, url):
        self.urls.append(url)
        b = self.bodies.pop(0)
        if isinstance(b, Exception):
            raise b
        return b


class NseTest(unittest.TestCase):
    def test_kind_classification(self):
        self.assertEqual([nse.kind_of(x) for x in (RES, CALL, OTHER)], ["results", "calls", "other"])
        self.assertEqual(nse.pick([RES, CALL, OTHER], "results"), [RES])
        self.assertEqual(len(nse.pick([RES, CALL, OTHER], "all")), 3)

    def test_symbol_validation(self):
        nse.check_symbol("M&M")
        for bad in ("tcs", "TCS;rm", "", "A" * 30, "../x"):
            with self.assertRaises(nse.NseError):
                nse.check_symbol(bad)

    def test_pct(self):
        self.assertAlmostEqual(nse.pct("110", "100"), 10.0)
        self.assertIsNone(nse.pct("1", "0"))
        self.assertIsNone(nse.pct(None, "5"))

    def test_announcements_builds_query_and_warms_up(self):
        s = FakeSession([b"<html>", b'[{"desc": "x"}]'])
        out = s.announcements("TCS", datetime.date(2026, 1, 2), datetime.date(2026, 12, 13))
        self.assertEqual(out, [{"desc": "x"}])
        self.assertIn("from_date=02-01-2026", s.urls[1])
        self.assertIn("symbol=TCS", s.urls[1])

    def test_retries_once_after_block_then_gives_up(self):
        s = FakeSession([b"home", nse.NseError("HTTP 403"), b"home", b"[]"])
        self.assertEqual(s.announcements("TCS", datetime.date(2026, 1, 1), datetime.date(2026, 1, 2)), [])
        s = FakeSession([b"home", nse.NseError("a"), b"home", nse.NseError("b")])
        with self.assertRaises(nse.NseError):
            s.announcements("TCS", datetime.date(2026, 1, 1), datetime.date(2026, 1, 2))

    def test_non_json_is_a_clear_error(self):
        s = FakeSession([b"home", b"<html>blocked</html>"])
        with self.assertRaises(nse.NseError):
            s.results_table("TCS")

    def test_download_checks_host_and_pdf_magic(self):
        d = tempfile.mkdtemp()
        with self.assertRaises(nse.NseError):
            FakeSession([]).download("https://evil.example/a.pdf", os.path.join(d, "a.pdf"))
        s = FakeSession([b"home", b"not a pdf"])
        with self.assertRaises(nse.NseError):
            s.download("https://nsearchives.nseindia.in/a.pdf", os.path.join(d, "a.pdf"))
        s = FakeSession([b"home", b"%PDF-1.7 data"])
        self.assertEqual(s.download("https://nsearchives.nseindia.in/a.pdf", os.path.join(d, "a.pdf")), 13)

    def test_table_summary_and_date(self):
        rows = nse.table_summary([{"re_to_dt": "31-DEC-2024", "re_net_sale": "5", "re_net_profit": "1", "re_basic_eps_for_cont_dic_opr": "2"}])
        self.assertEqual(rows[0]["revenue"], "5")
        self.assertEqual(nse.parse_nse_date("31-DEC-2024"), datetime.date(2024, 12, 31))


if __name__ == "__main__":
    unittest.main()
