from XAUSD_AI import *
import time
P=Path('paper_state.json')
def main():
    bot=XAUUSDTradingBot(); contract=bot.contract(); state=json.loads(P.read_text()) if P.exists() else {'balance':CAPITAL,'position':None,'last_signal':'','trades':[]}
    def save():
        tmp=P.with_suffix('.tmp'); tmp.write_text(json.dumps(state,indent=2)); tmp.replace(P)
    while True:
        try:
            tick=bot.tick()
            if not tick or time.time()-tick.time>30 or tick.ask<=tick.bid or tick.bid<=0: time.sleep(5); continue
            p=state['position']
            if p:
                x=tick.bid if p['side']=='BUY' else tick.ask; sign=1 if p['side']=='BUY' else -1
                if sign*(x-p['sl'])<=0 or sign*(x-p['target'])>=0:
                    pnl=sign*(x-p['entry'])*p['lots']*contract[0]; state['balance']+=pnl; state['trades'].append(dict(p,exit=x,pnl=pnl,closed=pd.Timestamp.now(tz='UTC').isoformat())); state['position']=None; save(); telegram(f'PAPER EXIT {SYMBOL} P&L ${pnl:.2f}')
            else:
                f=bot.get_market_data(); stamp=str(f['M5'].index[-1]); age=(pd.Timestamp.now(tz='UTC')-f['M5'].index[-1]).total_seconds()
                if stamp!=state['last_signal'] and 300<=age<=390:
                    state['last_signal']=stamp; s=signal(f); review=ai_review(s); save()
                    if s['side']!='WAIT' and isinstance(review,dict) and review.get('approve') is True:
                        tick=bot.tick()
                        if not tick or time.time()-tick.time>30: continue
                        e=tick.ask if s['side']=='BUY' else tick.bid; sign=1 if s['side']=='BUY' else -1; dist=sign*(e-s['sl']); q=size(state['balance'],e,s['sl'],contract) if dist>0 else 0
                        if q: state['position']=dict(s,entry=e,target=e+sign*RR*dist,lots=q,ai=review); save(); telegram(f'PAPER {s["side"]} {SYMBOL} {e} SL {s["sl"]} lots {q}')
            time.sleep(2)
        except Exception as e: print(type(e).__name__,str(e),flush=True); time.sleep(10)
if __name__=='__main__': main()
