from XAUSD_AI import *
from storage import request

def main():
    bot=XAUUSDTradingBot(); f=bot.get_market_data(); d=f['M5']; now=pd.Timestamp.now(tz='UTC'); close=d.index[-1]+pd.Timedelta(minutes=5)
    # Resolve existing signals using closed candles only, never the signal candle.
    for p in request('GET',{'status':'eq.OPEN','select':'*'}):
        start=pd.Timestamp(p['candle_time']); rows=d.loc[d.index>=start]
        if len(rows) and rows.index[0]>start:
            request('PATCH',{'id':'eq.'+str(p['id'])},{'status':'UNKNOWN_GAP'}); continue
        for t,r in rows.iterrows():
            hit=exit_bar(p,r)
            if hit:
                price,reason=hit
                request('PATCH',{'id':'eq.'+str(p['id']),'status':'eq.OPEN'},{'status':'TARGET' if reason=='TP' else 'SL','exit_price':price,'exit_candle':(t+pd.Timedelta(minutes=5)).isoformat()}); break
    s=signal(f); print('Signal:',s['side'],s.get('reason'))
    if s['side']=='WAIT': return
    if not 0 <= (now-close).total_seconds() <= 600: print('Stale candle; skipped'); return
    stamp=close.isoformat()
    if request('GET',{'symbol':'eq.'+SYMBOL,'candle_time':'eq.'+stamp,'select':'id'}): return
    review=ai_review(s)
    if not isinstance(review,dict) or review.get('approve') is not True: print('AI not approved:',review); return
    row={'symbol':SYMBOL,'candle_time':stamp,'detected_at':now.isoformat(),'side':s['side'],'entry':s['entry'],'sl':s['sl'],'target':s['target'],'status':'OPEN','ai_reason':str(review.get('reason',''))}
    inserted=request('POST',{'on_conflict':'symbol,candle_time'},row)
    if inserted: telegram(f"SIGNAL {SYMBOL} {s['side']} | {now.tz_convert('Asia/Kolkata'):%d-%m-%Y %H:%M IST} | Entry {s['entry']:.2f} SL {s['sl']:.2f} Target {s['target']:.2f}")
if __name__=='__main__': main()
