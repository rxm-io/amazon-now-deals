import sys, json, os, time, contextlib, io
from pathlib import Path
from bs4 import BeautifulSoup
from bot import main, config

scraper = main.AmazonNowScraper()
response = scraper.location_page()
print("Amazon HTTP", response.status_code)
if "/ap/signin" in response.url or any("/ap/signin" in r.url for r in response.history):
    print("Amazon sign-in required. No scan.")
    raise SystemExit(1)
if not response.ok:
    raise SystemExit(f"Amazon location request failed (HTTP {response.status_code}). No scan or alerts.")
soup = BeautifulSoup(response.content, "html.parser")
pin = os.environ.get("DELIVERY_PIN")
location = soup.select("#glow-ingress-line1, #nav-packard-glow-loc-icon, #nav-global-location-data-modal-action, #nav-global-location-popover-link, #glow-ingress-line2, #nav-global-location-data-modal-action, #nav-global-location-slot")
confirmed = bool(pin and (any(pin in node.get_text() for node in location) or "Jaipur " + pin in soup.get_text()))
if not config.AMAZON_COOKIE or not confirmed:
    print("Location unverified. No product scan or alerts.")
    raise SystemExit(1)

import alerts
from bot.telegram import TelegramNotifier
folder=Path('ledger')
history, receipts=alerts.load(folder)
now=time.time()
with contextlib.redirect_stdout(io.StringIO()) as log:
    cursor=folder/'cycle.txt'
    cycle=int(cursor.read_text()) if cursor.exists() else 0
    pages=6 if os.getenv('HISTORY_PAGES')=='6' else 3
    statuses={}
    def count_response(response, **kwargs):
        code=response.status_code
        statuses[code]=statuses.get(code,0)+1
    scraper.session.hooks['response'].append(count_response)
    start=time.monotonic()
    items=scraper.fetch_tracked_prices(cycle,pages)
    seconds=round(time.monotonic()-start,1)
    print('Scan metrics',dict(pages=pages,first=1+3*(cycle%5),seconds=seconds,
          total=len(items),blocked=scraper.captcha_blocked,http=statuses),file=sys.__stdout__)

    if not items:
        raise SystemExit('No products available')
    items.sort(key=lambda x:x['discount'],reverse=True)
    candidates,_=main.evaluate_deals(items,{},now,config.INFLATED_BRAND_MIN_DISCOUNT)
    rows=alerts.report([x for x,_ in candidates],history,receipts,now)
    low_file=folder/'lows.json'
    lows=json.loads(low_file.read_text()) if low_file.exists() else {}
    with (folder/f'samples-{alerts.day(now)}.jsonl').open('a') as out:
        for x in items:
            a,p=x['asin'],x['fsp']
            if a not in lows or lows[a][1]>p:
                lows[a]=[now,p]
            print(json.dumps([now,a,p]),file=out)
    low_file.write_text(json.dumps(lows))
    if not scraper.captcha_blocked:
        cursor.write_text(str(cycle+pages//3))
    stats=dict(pages=pages,seconds=seconds,http=statuses,total=len(items),above100=sum(x['fsp']>100 for x in items),
               below70=sum(x['discount']<70 for x in items),
               new=sum(x['asin'] not in history for x in items),
               blocked=scraper.captcha_blocked,cycle=cycle,
               eligible=sum(x['reason']=='send' for x in rows))
    (folder/'coverage.json').write_text(json.dumps(stats))
    rows=[x for x in rows if x['reason']!='threshold']
    (folder/'report.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    if os.getenv('SEND')=='true':
        bot=TelegramNotifier()
        if not bot.is_configured:
            raise SystemExit('Missing test destination')
        members=dict.fromkeys(map(str,json.loads(os.getenv('TEST_BOT_MEMBERS') or '[]')))
        recipients=[TelegramNotifier(chat_id=i) for i in members if i.isdigit() and i!=bot.chat_id]
        for row in rows:
            if row['reason']!='send':
                continue
            ok=bot._send_text(row['message'])
            row['delivery']='confirmed' if ok else 'failed'
            if ok:
                receipts[row['asin']]=[time.time(),row['price']]
                (folder/'receipts.json').write_text(json.dumps(receipts))
            (folder/'report.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
            if recipients:
                count=sum(int(bool(member._send_text(row['message'],recipient='member'))) for member in recipients)
                row['member_sent']=count
                row['member_failed']=len(recipients)-count
                (folder/'report.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
            time.sleep(1.2)
if any(row.get('delivery')=='failed' for row in rows):
    raise SystemExit('Telegram delivery incomplete')
if any(row.get('member_failed') for row in rows):
    print('::warning::Additional Telegram deal delivery incomplete')
print('Verified location. Private report saved.')
