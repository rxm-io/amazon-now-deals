import time, gzip, html, json, re, unicodedata
from statistics import median

DAY = 86400
SEASON = re.compile(r'christm[aá]s|christmas|chrismas|christmass|xmas|क्रिसमस|क्रिस्मस|बड़ादिन|বড়দিন|ক্রিসমাস|🎄|🎅|🤶|🧑‍🎄|☃|⛄|santaclaus|secretsanta|santahat|santacap|santasuit|santacostume|santatopi|reindeer|jinglebells?|adventcalendar|yuletide|yuletree|nativityset|nativityscene|festivewreath|treetopper|snowman|gingerbreadhouse|christmastree|mistletoe|candycane|plumcake|holidayornament|xmastree|सांता|सैंटा')

def load(folder):
    with gzip.open(folder/'legacy.json.gz','rt') as f:
        history = json.load(f)
    for line in (folder/'prices.jsonl').read_text().splitlines():
        x = json.loads(line)
        history.setdefault(x['asin'], []).append([x['timestamp'], x['fsp']])
    cutoff=day(time.time())-8
    lows=folder/'lows.json'
    if lows.exists():
        for a,pair in json.loads(lows.read_text()).items():
            if day(pair[0])<cutoff:
                history.setdefault(a, []).append(pair)
    for path in folder.glob('samples-*.jsonl'):
        if float(path.stem.split('-')[1])<cutoff:
            continue
        with path.open() as stream:
            for line in stream:
                t,a,p=json.loads(line)
                history.setdefault(a, []).append([t,p])
    return history, json.loads((folder/'receipts.json').read_text())

def money(n):
    return '₹'+f'{n:,.2f}'.rstrip('0').rstrip('.')

def day(t):
    return (t+19800)//DAY

def evaluate(x, samples, prior, now):
    p,m = x['fsp'],x['mrp'] or 0
    old = [(t,v) for t,v in samples if t<now and v>0]
    week = [(t,v) for t,v in old if t>=now-7*DAY]
    prices = [v for t,v in week]
    usual = median(prices) if len(prices)>=3 else None
    if m and usual and usual>=m*.98:
        below = [v for v in prices if v<m*.9]
        if len(below)>=max(2,.15*len(prices)):
            usual=median(below)
    low=min((v for t,v in old),default=None)
    high=max(((t,v) for t,v in week if round(p*100)*100<=round(v*100)*70),default=None)
    returned=bool(prior and high and high[0]>prior[0] and high[1]>prior[1])
    text=unicodedata.normalize('NFKC',' '.join(str(x.get(k,'')) for k in ('title','category','brand'))).lower()
    reason='send'
    if SEASON.search(re.sub(r'[\s_.,!/?-]+','',text)) or re.search(r'\b(santa|no[eë]l|christmas|christmastide|christkind|holly wreath|stocking fillers?)\b',text):
        reason='seasonal'
    elif prior and day(now)==day(prior[0]) and p>=prior[1]:
        reason='same day'
    elif not returned and prior and (p==prior[1] or (p>prior[1] and now-prior[0]<3*DAY)):
        reason='repeat'
    elif not returned and usual and p>=usual:
        reason='not below usual'
    elif not returned and x['discount']<70 and not (usual and p<=usual*.70):
        reason='threshold'
    drop=(usual and usual>p) or (low and low>p) or (prior and prior[1]>p)
    label='Deal back' if returned else 'Price drop' if drop else 'Deal'
    lines=[f'<b>🔥 Amazon Now  ·  {label}</b>','', '<b>'+html.escape(x['title'])+'</b>','']
    tag='💰 <b>'+money(p)+'</b>'
    if m>p:
        tag+=f'   <s>{money(m)}</s>   {int(100*(1-p/m)+.5)}% off MRP'
    lines.append(tag)
    if usual and usual>p:
        lines.extend([f'📉 Usual price (7 days) {money(usual)}  ·  <b>{int(100*(1-p/usual)+.5)}% lower</b>',f'💸 You save {money(usual-p)} vs usual'])
    if low:
        if p==low: lines.append('🏆 Matched previous low '+money(low))
        elif p<low: lines.append('📉 New recorded low  ·  Previous low '+money(low))
        else: lines.append('ℹ️ Previous low '+money(low)+('  ·  You may want to wait.' if p>low*1.03 else ''))
    lines.extend(['',f'👉 <a href="https://www.amazon.in/dp/{x["asin"]}">Open on Amazon Now</a>'])
    return dict(asin=x['asin'],price=p,usual=usual,low=low,reason=reason,message='\n'.join(lines))

def report(items,history,receipts,now):
    groups={}
    for x in items:
        if x['fsp']>0:
            groups.setdefault(x['asin'],{})[x['fsp']]=x
    return [evaluate(next(iter(group.values())),history.get(a,[]),receipts.get(a),now)
            for a,group in groups.items() if len(group)==1]


