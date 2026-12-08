import streamlit as st
from XAUSD_AI import *
from backtest import run
from storage import history
st.set_page_config(page_title='Gold Paper Assistant',layout='wide'); st.title('PAXGUSD AI Signal Monitor')
st.warning('Paper only. Backtest excludes AI; no live orders.')
@st.cache_resource
def bot(): return XAUUSDTradingBot()
a,b,c=st.tabs(['Analysis','Signal history','Backtest'])
with a:
    if st.button('Run analysis'):
        try:
            f,s=bot().analyze(); st.json(s)
            for k,v in f.items():
                with st.expander(k): st.line_chart(v[['close','ema20','ema50','ema200']].tail(150))
        except Exception as e: st.error(str(e))
with b:
    st.button('Refresh signals')
    try:
        rows=history()
        if not rows: st.info('No saved signals yet.')
        else:
            d=pd.DataFrame(rows)
            for col in ('candle_time','detected_at','exit_candle'):
                d[col]=pd.to_datetime(d[col],utc=True).dt.tz_convert('Asia/Kolkata').dt.strftime('%d-%m-%Y %H:%M IST')
            r=d.iloc[0]; st.subheader(f"Latest signal: {r.side} | {r.detected_at}")
            for box,key in zip(st.columns(3),('entry','sl','target')): box.metric(key.upper(),f'${r[key]:.2f}')
            st.dataframe(d[['detected_at','candle_time','side','entry','sl','target','status','exit_price','exit_candle','ai_reason']],hide_index=True)
            st.download_button('Download signals',d.to_csv(index=False),'signals.csv')
    except Exception as e: st.error('Database unavailable: '+type(e).__name__)
with c:
    bars=st.number_input('Candles per timeframe',min_value=500,max_value=10000,value=3000,step=500); spread=st.number_input('Assumed spread (USD price)',min_value=0.,value=.30); fee=st.number_input('Round-trip commission per lot (USD)',min_value=0.,value=0.)
    if st.button('Run historical test'):
        try:
            t=run(bot().get_market_data(int(bars)),bot().contract(),spread,fee)
            if t.empty: st.info('No qualifying trades in available history.')
            else:
                equity=pd.Series([CAPITAL]+t.balance.tolist()); dd=(equity-equity.cummax()).min(); st.metric('Net P&L',f'${t.pnl.sum():.2f}'); st.metric('Win rate',f'{(t.pnl>0).mean():.1%}'); st.metric('Closed equity drawdown',f'${dd:.2f}'); st.line_chart(equity); st.dataframe(t); st.download_button('Download trades',t.to_csv(index=False),'trades.csv')
        except Exception as e: st.error(str(e))
