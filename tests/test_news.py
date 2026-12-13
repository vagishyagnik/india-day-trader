import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import news  # noqa: E402

NOW = datetime.datetime(2026, 12, 13, 12, 0, tzinfo=datetime.timezone.utc)
XML = b"""<?xml version="1.0"?><rss version="2.0"><channel>
<item><title>Reliance Industries hits record</title><link>http://a/1</link>
<description>&amp;lt;p&amp;gt;Shares of Reliance rose&amp;lt;/p&amp;gt; &amp;amp;nbsp;</description>
<pubDate>Sun, 13 Dec 2026 17:00:00 +0530</pubDate></item>
<item><title>TCS wins deal</title><link>http://a/2</link><description>IT</description>
<pubDate>Fri, 11 Dec 2026 10:00:00 +0530</pubDate></item>
<item><title>Reliance Industries hits record</title><link>http://a/1</link><description>dup</description>
<pubDate>Sun, 13 Dec 2026 17:00:00 +0530</pubDate></item>
<item><title>No date item about Infosys</title><link>http://a/3</link><description>x</description></item>
</channel></rss>"""


class NewsTest(unittest.TestCase):
    def feeds(self, url):
        return XML

    def run_collect(self, **kw):
        return news.collect({"One": "u1", "Two": "u2"}, NOW, fetcher=self.feeds, **kw)

    def test_parse_cleans_html_and_times(self):
        items = news.parse_feed(XML, "S")
        self.assertEqual(items[0]["summary"], "Shares of Reliance rose")
        self.assertEqual(items[0]["time"].utcoffset(), datetime.timedelta(hours=5, minutes=30))
        self.assertIsNone(items[3]["time"])

    def test_dedupes_across_feeds_and_within(self):
        items, _ = self.run_collect()
        self.assertEqual(sorted(i["link"] for i in items), ["http://a/1", "http://a/2", "http://a/3"])

    def test_hours_filter_drops_old_and_undated(self):
        items, _ = self.run_collect(hours=24)
        self.assertEqual([i["link"] for i in items], ["http://a/1"])

    def test_term_matching_is_whole_word(self):
        items, _ = self.run_collect(terms=["TCS"])
        self.assertEqual([i["link"] for i in items], ["http://a/2"])
        self.assertEqual(self.run_collect(terms=["TC"])[0], [])

    def test_bad_feed_is_reported_not_fatal(self):
        def f(url):
            if url == "u1":
                raise OSError("down")
            return XML
        items, errors = news.collect({"One": "u1", "Two": "u2"}, NOW, fetcher=f)
        self.assertEqual(len(errors), 1)
        self.assertTrue(items)


if __name__ == "__main__":
    unittest.main()
