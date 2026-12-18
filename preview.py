import json, os, time, contextlib, io
from pathlib import Path
from bs4 import BeautifulSoup
from bot import main, config

scraper = main.AmazonNowScraper()
response = scraper.session.get("https://www.amazon.in/s?i=amazontez&srs=100147972031&bbn=100147972031&dc&page=1", timeout=25)
print("Amazon HTTP", response.status_code)
if "/ap/signin" in response.url or any("/ap/signin" in r.url for r in response.history):
    print("Amazon sign-in required. No scan.")
    raise SystemExit(1)
soup = BeautifulSoup(response.content, "html.parser")
pin = os.environ.get("DELIVERY_PIN")
location = soup.select("#glow-ingress-line1, #nav-packard-glow-loc-icon, #nav-global-location-data-modal-action, #nav-global-location-popover-link, #glow-ingress-line2, #nav-global-location-data-modal-action, #nav-global-location-slot")
confirmed = bool(pin and (any(pin in node.get_text() for node in location) or "Jaipur " + pin in soup.get_text()))
if not config.AMAZON_COOKIE or not confirmed or not response.ok:
    print("Location unverified. No product scan or alerts.")
    raise SystemExit(1)

import alerts
from bot.telegram import TelegramNotifier
folder=Path('ledger')
history, receipts=alerts.load(folder)
now=time.time()
with contextlib.redirect_stdout(io.StringIO()) as log:
    items=scraper.fetch_global_deals(min_discount=config.MIN_DISCOUNT)
    if not items:
        raise SystemExit('No products available')
    items.sort(key=lambda x:x['discount'],reverse=True)
    candidates,_=main.evaluate_deals(items,{},now,config.INFLATED_BRAND_MIN_DISCOUNT)
    rows=alerts.report([x for x,_ in candidates],history,receipts,now)
    with (folder/'prices.jsonl').open('a') as out:
        for x in items:
            record={k:x.get(k) for k in ('asin','title','fsp','mrp','discount')}
            print(json.dumps(dict(record,timestamp=now)),file=out)
    (folder/'report.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    if os.getenv('SEND')=='true':
        bot=TelegramNotifier()
        if not bot.is_configured:
            raise SystemExit('Missing test destination')
        for row in rows:
            if row['reason']!='send':
                continue
            ok=bot._send_text(row['message'])
            row['delivery']='confirmed' if ok else 'failed'
            if ok:
                receipts[row['asin']]=[time.time(),row['price']]
                (folder/'receipts.json').write_text(json.dumps(receipts))
            (folder/'report.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
            time.sleep(1.2)
if any(row.get('delivery')=='failed' for row in rows):
    raise SystemExit('Telegram delivery incomplete')
print('Verified location. Private report saved.')
