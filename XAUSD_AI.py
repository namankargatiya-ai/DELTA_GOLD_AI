import os, json, math
from pathlib import Path
import pandas as pd
import numpy as np
from dotenv import load_dotenv
load_dotenv()
SYMBOL=os.getenv('DELTA_SYMBOL','PAXGUSD')
CAPITAL=float(os.getenv('PAPER_CAPITAL','1000'))
RISK=float(os.getenv('RISK_PCT','1'))/100
RR=float(os.getenv('RR','2'))
TF={'D1':1440,'H4':240,'H1':60,'M30':30,'M15':15,'M5':5}

def indicators(d):
    d=d.copy().sort_index()
    for n in (20,50,200): d[f'ema{n}']=d.close.ewm(span=n,adjust=False,min_periods=n).mean()
    change=d.close.diff(); up=change.clip(lower=0).ewm(alpha=1/14,adjust=False).mean(); dn=(-change.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    d['rsi']=100-100/(1+up/dn.replace(0,np.nan)); d.loc[(dn==0)&(up>0),'rsi']=100
    d['atr']=pd.concat([d.high-d.low,(d.high-d.close.shift()).abs(),(d.low-d.close.shift()).abs()],axis=1).max(axis=1).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    return d

def trend(d):
    r=d.iloc[-1]
    return 'BUY' if r.close>r.ema20>r.ema50>r.ema200 else 'SELL' if r.close<r.ema20<r.ema50<r.ema200 else 'WAIT'

def structure(d):
    # Confirmed pivots: two bars on either side, never use an unfinished pivot.
    h=d.high; l=d.low
    ph=h[(h==h.rolling(5,center=True).max())].loc[:d.index[-3]]
    pl=l[(l==l.rolling(5,center=True).min())].loc[:d.index[-3]]
    if len(ph)<2 or len(pl)<2: return 'WAIT'
    return 'BUY' if ph.iloc[-1]>ph.iloc[-2] and pl.iloc[-1]>pl.iloc[-2] else 'SELL' if ph.iloc[-1]<ph.iloc[-2] and pl.iloc[-1]<pl.iloc[-2] else 'WAIT'

def zones(d,side):
    out=[]
    for i in range(max(2,len(d)-40),len(d)):
        a,b,c=d.iloc[i-2],d.iloc[i-1],d.iloc[i]
        if side=='BUY' and c.low>a.high and b.close>b.open: lo,hi=a.high,c.low
        elif side=='SELL' and c.high<a.low and b.close<b.open: lo,hi=c.high,a.low
        else: continue
        after=d.iloc[i+1:]
        if side=='BUY' and (after.low<=lo).any() or side=='SELL' and (after.high>=hi).any(): continue
        out.append(('FVG',float(lo),float(hi)))
        if (side=='BUY' and a.close<a.open) or (side=='SELL' and a.close>a.open):
            if not ((after.low<a.low).any() if side=='BUY' else (after.high>a.high).any()): out.append(('OB',float(a.low),float(a.high)))
    return out

def signal(frames):
    if any(len(frames[k])<200 for k in TF): return {'side':'WAIT','reason':'Warmup: 200 closed candles per timeframe required'}
    ts={k:trend(v) for k,v in frames.items()}; side=ts['H4']; base={'side':'WAIT','trends':ts}
    if side=='WAIT' or ts['H1']!=side or ts['D1']!=side: return dict(base,reason='HTF EMA alignment missing')
    if structure(frames['H1'])!=side: return dict(base,reason='H1 structure not aligned')
    d=frames['M5']; r=d.iloc[-1]; prev=d.iloc[-2]; prior=d.iloc[-12:-2]; hi=prior.high.max(); lo=prior.low.min()
    sweep=(prev.low<lo and prev.close>lo) if side=='BUY' else (prev.high>hi and prev.close<hi)
    bos=(r.close>hi) if side=='BUY' else (r.close<lo)
    # CHoCH proxy: break against preceding local pivot structure.
    choch=bos and structure(d.iloc[:-1]) not in (side,'WAIT')
    z=zones(frames['M15'],side)+zones(frames['M30'],side)
    touched=[x for x in z if prev.low<=x[2] and prev.high>=x[1]]
    momentum=50<=r.rsi<=75 if side=='BUY' else 25<=r.rsi<=50
    checks={'zone_retest':bool(touched),'liquidity_sweep':bool(sweep),'bos':bool(bos),'choch':bool(choch),'rsi':bool(momentum)}
    if not all(checks[k] for k in ('zone_retest','liquidity_sweep','bos','rsi')): return dict(base,reason='Entry filters not met',checks=checks)
    entry=float(r.close); sl=float(min(prev.low,r.low)-.25*r.atr if side=='BUY' else max(prev.high,r.high)+.25*r.atr); dist=abs(entry-sl)
    if not math.isfinite(dist) or dist<=0: return dict(base,reason='Invalid stop')
    return dict(base,side=side,entry=entry,sl=sl,target=entry+(1 if side=='BUY' else -1)*RR*dist,checks=checks,time=str(d.index[-1]),reason='Rule-based setup')

def ai_review(s):
    if s['side']=='WAIT': return 'No setup to review.'
    if not os.getenv('GROQ_API_KEY'): return 'AI unavailable: missing API key; paper entry blocked.'
    try:
        from groq import Groq
        response=Groq(timeout=15,max_retries=0).chat.completions.create(model=os.getenv('GROQ_MODEL','llama-3.3-70b-versatile'),messages=[{'role':'system','content':'Review supplied rule-based paper trade. Do not invent market data. Return JSON with approve (boolean) and reason (string). Reject inconsistent levels.'},{'role':'user','content':json.dumps(s)}],response_format={'type':'json_object'},temperature=0)
        obj=json.loads(response.choices[0].message.content)
        return obj if isinstance(obj,dict) and isinstance(obj.get('approve'),bool) else 'Invalid AI response'
    except Exception as e: return 'AI unavailable: '+type(e).__name__

def telegram(msg):
    import requests
    token=os.getenv('TELEGRAM_BOT_TOKEN'); chat=os.getenv('TELEGRAM_CHAT_ID')
    if not token or not chat: return False
    try: return requests.post(f'https://api.telegram.org/bot{token}/sendMessage',json={'chat_id':chat,'text':msg},timeout=10).ok
    except requests.RequestException: return False

class XAUUSDTradingBot:
    def __init__(self):
        self.base='https://api.india.delta.exchange'
    def get(self,path,params=None):
        import requests
        r=requests.get(self.base+path,params=params,headers={'User-Agent':'GoldPaperAssistant/1.0'},timeout=20)
        r.raise_for_status(); j=r.json()
        if not j.get('success'): raise RuntimeError('Delta API returned failure')
        return j['result']
    def get_market_data(self,bars=1000):
        import time
        out={}; now=int(time.time())
        for k,m in TF.items():
            resolution={1440:'1d',240:'4h',60:'1h',30:'30m',15:'15m',5:'5m'}[m]
            rows=[]; end=now; remaining=bars+2
            while remaining>0:
                n=min(remaining,1900); start=end-n*m*60
                rows.extend(self.get('/v2/history/candles',{'symbol':SYMBOL,'resolution':resolution,'start':start,'end':end})); end=start; remaining-=n
            if not rows: raise RuntimeError('No candles: '+k)
            d=pd.DataFrame(rows).drop_duplicates('time'); d.index=pd.to_datetime(d.pop('time'),unit='s',utc=True)
            for col in ('open','high','low','close','volume'): d[col]=pd.to_numeric(d[col],errors='raise')
            d=d.loc[d.index+pd.Timedelta(minutes=m)<=pd.Timestamp(now,unit='s',tz='UTC')].sort_index().tail(bars)
            out[k]=indicators(d)
        return out
def analyze(self):
    f = self.get_market_data()

    print("\n===== MARKET DATA DEBUG =====")

    for tf, d in f.items():
        print(f"\nTimeframe: {tf}")
        print(f"Candles: {len(d)}")

        if d.empty:
            print("ERROR: No closed candles")
            continue

        r = d.iloc[-1]

        print(f"Last candle: {d.index[-1]}")
        print(f"Close: {r.close:.2f}")
        print(f"EMA20: {r.ema20:.2f}")
        print(f"EMA50: {r.ema50:.2f}")
        print(f"EMA200: {r.ema200:.2f}")
        print(f"RSI: {r.rsi:.2f}")
        print(f"Trend: {trend(d)}")

    s = signal(f)
    s['ai'] = ai_review(s)

    print("\n===== FINAL SIGNAL =====")
    print(json.dumps(s, indent=2))

    return f, s
    
    def contract(self):
        p=self.get('/v2/products/'+SYMBOL)
        c=float(p['contract_value'])
        if c<=0: raise RuntimeError('Invalid contract size')
        return c,1,1,1000000
    def tick(self):
        from types import SimpleNamespace
        t=self.get('/v2/tickers/'+SYMBOL); q=t.get('quotes') or {}
        return SimpleNamespace(bid=float(q['best_bid']),ask=float(q['best_ask']),time=float(t['time'])/1e6)

def size(balance,entry,sl,contract):
    c,m,step,mx=contract; dist=abs(entry-sl)
    if balance<=0 or min(c,m,step,dist)<=0: return 0
    lots=min(mx,math.floor(balance*RISK/(dist*c)/step+1e-10)*step)
    return round(lots,8) if lots>=m else 0

def exit_bar(p,r,spread=0):
    # MT5 OHLC is generally bid; short exit uses ask approximation.
    shift=spread if p['side']=='SELL' else 0; o,h,l=[float(r[k])+shift for k in ('open','high','low')]
    if p['side']=='BUY':
        if l<=p['sl']: return min(o,p['sl']),'SL'
        if h>=p['target']: return p['target'],'TP'
    else:
        if h>=p['sl']: return max(o,p['sl']),'SL'
        if l<=p['target']: return p['target'],'TP'
    return None
