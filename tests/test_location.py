import unittest
from unittest.mock import patch, Mock, call
import requests
from bot.scraper import AmazonNowScraper

class LocationCheck(unittest.TestCase):
    @patch("bot.scraper.time.sleep")
    @patch("builtins.print")
    def test_busy_then_ok_or_still_busy(self, output, sleep):
        def page(code, headers=None, text="busy"):
            return Mock(status_code=code, headers=headers or {}, history=[], url="/", text=text)
        for responses, waits in [
            ([page(503),page(200)], [60]),
            ([page(503),page(503),page(503)], [60,90]),
            ([page(503,{"Retry-After":"75"}),page(200)], [75]),
            ([page(503,{"Retry-After":"120"}),page(503)], [120]),
            ([requests.Timeout(),page(502),page(200)], [60,90]),
            ([page(503,text="validatecaptcha")], []),
            ([page(503,{"Retry-After":"invalid"})], []),
        ]:
            scraper=AmazonNowScraper()
            scraper.session.get=Mock(side_effect=responses)
            self.assertIs(scraper.location_page(),responses[-1])
            self.assertEqual(scraper.session.get.call_count,len(responses))
            self.assertEqual(sleep.call_args_list,[call(t) for t in waits])
            sleep.reset_mock()

    @patch("bot.scraper.time.sleep")
    def test_no_extra_request(self, sleep):
        for status,headers,url in [(200,{},"/"),(403,{},"/"),(429,{},"/"),(503,{"Retry-After":"300"},"/"),(503,{},"/ap/signin")]:
            scraper=AmazonNowScraper()
            response=Mock(status_code=status,headers=headers,history=[],url=url,text="")
            scraper.session.get=Mock(return_value=response)
            self.assertIs(scraper.location_page(),response)
            scraper.session.get.assert_called_once()
        sleep.assert_not_called()
