import streamlit as st
from XAUSD_AI import *
from backtest import run
st.set_page_config(page_title='Gold Paper Assistant',layout='wide'); st.title('PAXGUSD AI Paper Trading Assistant')
st.warning('Paper only. Backtest excludes AI; no live orders.')
@st.cache_resource
def bot(): return XAUUSDTradingBot()
a,b,c=st.tabs(['Analysis','Paper account','Backtest'])
with a:
    if st.button('Run analysis'):
        try:
            f,s=bot().analyze(); st.json(s)
            for k,v in f.items():
                with st.expander(k): st.line_chart(v[['close','ema20','ema50','ema200']].tail(150))
        except Exception as e: st.error(str(e))
with b:
    if st.button('Refresh paper account'): pass
    p=Path('paper_state.json')
    if p.exists():
        s=json.loads(p.read_text()); st.metric('Paper balance',f'${s["balance"]:.2f}'); st.json(s['position']); st.dataframe(pd.DataFrame(s['trades']))
    else: st.info('Paper worker runs separately on VPS. Cloud local files are not shared with VPS.')
with c:
    bars=st.number_input('Candles per timeframe',min_value=500,max_value=10000,value=3000,step=500); spread=st.number_input('Assumed spread (USD price)',min_value=0.,value=.30); fee=st.number_input('Round-trip commission per lot (USD)',min_value=0.,value=0.)
    if st.button('Run historical test'):
        try:
            t=run(bot().get_market_data(int(bars)),bot().contract(),spread,fee)
            if t.empty: st.info('No qualifying trades in available history.')
            else:
                equity=pd.Series([CAPITAL]+t.balance.tolist()); dd=(equity-equity.cummax()).min(); st.metric('Net P&L',f'${t.pnl.sum():.2f}'); st.metric('Win rate',f'{(t.pnl>0).mean():.1%}'); st.metric('Closed equity drawdown',f'${dd:.2f}'); st.line_chart(equity); st.dataframe(t); st.download_button('Download trades',t.to_csv(index=False),'trades.csv')
        except Exception as e: st.error(str(e))
