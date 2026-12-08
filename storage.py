import os, requests

def request(method, params=None, data=None):
    url=os.environ['SUPABASE_URL'].rstrip('/')+'/rest/v1/gold_signals'
    key=os.environ['SUPABASE_KEY']
    r=requests.request(method,url,params=params,json=data,headers={'apikey':key,'Authorization':'Bearer '+key,'Prefer':'return=representation,resolution=ignore-duplicates'},timeout=25)
    r.raise_for_status(); return r.json() if r.content else []

def history():
    return request('GET',{'select':'*','order':'candle_time.desc','limit':500})
