import json,re,urllib.parse
from datetime import datetime
from zoneinfo import ZoneInfo
import requests
_ET=ZoneInfo('America/New_York');_UA={'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AmniAI/1.0'}
def _at(t:int)->str:return datetime.fromtimestamp(t,_ET).strftime('%Y-%m-%d %I:%M %p %Z').replace(' 0',' ')
def _sym(q:str)->str:
    s=str(q or '').strip()
    if re.fullmatch(r'[A-Z][A-Z.\-]{0,6}|\^[A-Z]{1,7}|[A-Z]{1,6}=[A-Z]',s):return s
    try:return requests.get('https://query1.finance.yahoo.com/v1/finance/search',params={'q':s,'quotesCount':1,'newsCount':0},headers=_UA,timeout=11).json()['quotes'][0]['symbol']
    except Exception:return s.upper()
def _chart(s:str)->dict:
    for h in ('query1','query2'):
        try:return requests.get(f'https://{h}.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(s)}',params={'interval':'1m','range':'1d','includePrePost':'true'},headers=_UA,timeout=17).json()['chart']['result'][0]
        except Exception:pass
    return {}
def quote(symbol:str)->str:
    s=_sym(symbol);d=_chart(s)
    if not d:return f'stock_quote failed: no data for {symbol!r} (tried Yahoo Finance)'
    m=d['meta'];tp=m.get('currentTradingPeriod') or {};bars=[(t,c) for t,c in zip(d.get('timestamp') or [],(d['indicators']['quote'][0].get('close') or [])) if c is not None]
    reg=m.get('regularMarketPrice');prev=m.get('chartPreviousClose') or m.get('previousClose');now=int(datetime.now().timestamp())
    def sess(k):
        p=tp.get(k) or {};b=[x for x in bars if p.get('start',1)<=x[0]<p.get('end',0)]
        return {'price':round(b[-1][1],2),'change_vs_regular_close':round(b[-1][1]-reg,2),'change_pct':round((b[-1][1]-reg)/reg*100,2),'as_of':_at(b[-1][0])} if b and reg else None
    st=next((k for k in ('pre','regular','post') if (tp.get(k) or {}).get('start',1)<=now<(tp.get(k) or {}).get('end',0)),'closed')
    return json.dumps({'symbol':m.get('symbol'),'name':m.get('longName') or m.get('shortName'),'currency':m.get('currency'),'market_now':{'pre':'pre-market','regular':'regular session','post':'after-hours','closed':'closed'}[st],'regular_session':{'price':reg,'previous_close':prev,'change':round(reg-prev,2) if reg and prev else None,'change_pct':round((reg-prev)/prev*100,2) if reg and prev else None,'as_of':_at(m['regularMarketTime']) if m.get('regularMarketTime') else None},'pre_market':sess('pre'),'after_hours':sess('post'),'latest_trade':{'price':round(bars[-1][1],2),'as_of':_at(bars[-1][0])} if bars else None,'queried':datetime.now(_ET).strftime('%Y-%m-%d %I:%M %p %Z').replace(' 0',' '),'source':'Yahoo Finance'},ensure_ascii=False)
