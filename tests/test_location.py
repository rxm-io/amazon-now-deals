import unittest
from unittest.mock import patch, Mock
from bot.scraper import AmazonNowScraper

class LocationCheck(unittest.TestCase):
    @patch("bot.scraper.time.sleep")
    @patch("builtins.print")
    def test_busy_then_ok_or_still_busy(self, output, sleep):
        for status in (200,503):
            scraper=AmazonNowScraper()
            first=Mock(status_code=503,headers={},history=[],url="https://example.org/",text="busy")
            last=Mock(status_code=status)
            scraper.session.get=Mock(side_effect=[first,last])
            self.assertIs(scraper.location_page(),last)
            self.assertEqual(scraper.session.get.call_count,2)
            sleep.assert_called_once_with(60)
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
