import pandas as pd
from XAUSD_AI import *

def run(frames,contract,spread=.30,commission=0):
    balance=CAPITAL; p=None; pending=None; trades=[]; d=frames['M5']
    for t,r in d.iterrows():
        if pending and not p:
            s=pending; pending=None; e=float(r.open)+(spread if s['side']=='BUY' else 0); dist=abs(e-s['sl']); valid=e>s['sl'] if s['side']=='BUY' else e<s['sl']; q=size(balance,e,s['sl'],contract) if valid else 0
            if q: p=dict(s,entry=e,target=e+(1 if s['side']=='BUY' else -1)*RR*dist,lots=q,opened=str(t))
        if p:
            hit=exit_bar(p,r,spread)
            if hit:
                x,why=hit; pnl=(x-p['entry'])*(1 if p['side']=='BUY' else -1)*p['lots']*contract[0]-commission*p['lots']; balance+=pnl; trades.append(dict(p,exit=x,closed=str(t),pnl=pnl,result=why,balance=balance)); p=None
        if not p:
            end=t+pd.Timedelta(minutes=5); f={k:v.loc[v.index+pd.Timedelta(minutes=TF[k])<=end].tail(400) for k,v in frames.items()}; s=signal(f)
            if s['side']!='WAIT': pending=s
    if p:
        x=float(d.iloc[-1].close)+(spread if p['side']=='SELL' else 0); pnl=(x-p['entry'])*(1 if p['side']=='BUY' else -1)*p['lots']*contract[0]-commission*p['lots']; balance+=pnl; trades.append(dict(p,exit=x,closed=str(d.index[-1]),pnl=pnl,result='END',balance=balance))
    return pd.DataFrame(trades)
