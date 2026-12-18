import json
from pathlib import Path
from datetime import datetime,timedelta,timezone
from collections import defaultdict
ist=timezone(timedelta(hours=5,minutes=30))
day=datetime.now(ist).date()-timedelta(days=1)
samples=defaultdict(list)
with open('data/ledger/prices.jsonl') as f:
    for line in f:
        x=json.loads(line)
        if datetime.fromtimestamp(x['timestamp'],ist).date()==day:
            samples[x['asin']].append(x['fsp'])
if samples:
    p=Path('daily-prices.csv')
    header='date_ist,unique_variants,observations,lower,higher,unchanged,single_sample'
    lines=p.read_text().splitlines() if p.exists() else [header]
    values=list(samples.values())
    down=sum(v[-1]<v[0] for v in values)
    up=sum(v[-1]>v[0] for v in values)
    single=sum(len(v)==1 for v in values)
    row=[day,len(values),sum(map(len,values)),down,up,len(values)-down-up-single,single]
    lines=[l for l in lines if not l.startswith(str(day)+',')]
    p.write_text('\n'.join(lines+[','.join(map(str,row))])+'\n')
