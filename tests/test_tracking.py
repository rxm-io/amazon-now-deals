import gzip
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from bot.scraper import AmazonNowScraper
import alerts

class Tracking(unittest.TestCase):
    def test_rotation(self):
        s=AmazonNowScraper()
        self.assertNotIn('p_n_pct',s.build_global_search_url(None,1,'100001-'))
        with patch.object(s,'fetch_global_deals',return_value=[dict(asin='a',fsp=10)]), patch.object(s,'_sleep_with_jitter'), patch.object(s,'_scrape_search_pages',return_value=[dict(asin='a',fsp=12),dict(asin='b',fsp=210)]) as pages:
            for n in range(6):
                self.assertEqual(s.fetch_tracked_prices(n),[dict(asin='b',fsp=210)])
                self.assertEqual(pages.call_args.kwargs['start_page'],1+3*(n%5))
                self.assertEqual(pages.call_args.args[:3],(None,0,3+3*(n%5)))
            self.assertEqual(pages.call_count,36)

    def test_six_pages_and_rollback(self):
        s=AmazonNowScraper()
        with patch.object(s,'fetch_global_deals',return_value=[]), patch.object(s,'_sleep_with_jitter'), patch.object(s,'_scrape_search_pages',return_value=[]) as calls:
            for cycle,width,expected in [(104,6,[(13,15),(1,3)]),(106,6,[(4,9)]),
                                         (108,6,[(10,15)]),(110,6,[(1,6)]),
                                         (112,6,[(7,12)]),(114,3,[(13,15)])]:
                calls.reset_mock()
                s.fetch_tracked_prices(cycle,width)
                self.assertEqual([(c.kwargs['start_page'],c.args[2]) for c in calls.call_args_list],expected*6)

    def test_history_without_alert(self):
        t=time.time()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with gzip.open(root/'legacy.json.gz','wt') as f:
                f.write('{}')
            (root/'prices.jsonl').touch()
            (root/'receipts.json').write_text('{}')
            (root/'lows.json').write_text(json.dumps({'b':[t-20*86400,140]}))
            (root/f'samples-{alerts.day(t)}.jsonl').write_text(''.join(json.dumps([t-i,'b',250])+'\n' for i in range(1,4)))
            history,_=alerts.load(root)
            x=dict(asin='b',title='Food',fsp=240,mrp=300,discount=20)
            r=alerts.evaluate(x,history['b'],None,t)
            self.assertEqual((r['usual'],r['low'],r['reason']),(250,140,'threshold'))
            self.assertEqual(alerts.evaluate(dict(x,fsp=160,discount=47),history['b'],None,t)['reason'],'send')
