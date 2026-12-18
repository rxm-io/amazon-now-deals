import json, os, time, contextlib, io
from pathlib import Path
from bs4 import BeautifulSoup
from bot import main, config

scraper = main.AmazonNowScraper()
response = scraper.session.get("https://www.amazon.in/s?i=amazontez&srs=100147972031&bbn=100147972031&dc&page=1", timeout=25)
print("Amazon HTTP", response.status_code)
if "/ap/signin" in response.url or any("/ap/signin" in r.url for r in response.history):
    print("Amazon sign-in required. No scan.")
    raise SystemExit(0)
soup = BeautifulSoup(response.content, "html.parser")
pin = os.environ.get("DELIVERY_PIN")
location = soup.select("#glow-ingress-line1, #nav-packard-glow-loc-icon, #nav-global-location-data-modal-action, #nav-global-location-popover-link, #glow-ingress-line2, #nav-global-location-data-modal-action, #nav-global-location-slot")
confirmed = bool(pin and (any(pin in node.get_text() for node in location) or "Jaipur " + pin in soup.get_text()))
if not config.AMAZON_COOKIE or not confirmed or not response.ok:
    print("Location unverified. No product scan or alerts.")
    raise SystemExit(0)

original = main.AmazonNowScraper.fetch_global_deals
def observe(self, *args, **kwargs):
    items = original(self, *args, **kwargs)
    path = Path("ledger/prices.jsonl")
    previous = {}
    if path.exists():
        for line in path.read_text().splitlines():
            row = json.loads(line)
            previous[row["asin"]] = row["fsp"]
    with path.open("a") as out:
        for item in items:
            row = {key:item.get(key) for key in ("asin","title","fsp","mrp","discount")}
            row.update(timestamp=time.time(), previous=previous.get(row["asin"]))
            print(json.dumps(row), file=out)
    print("Products", len(items))
    return items

main.AmazonNowScraper.fetch_global_deals = observe
with contextlib.redirect_stdout(io.StringIO()) as log:
    main.main()
Path("ledger/preview.txt").write_text(log.getvalue())
print("Verified location. Preview saved privately.")


