"""Read-only Gate public market feed + local-only paper execution. Never sends orders."""
import asyncio
import json
import logging
import os
import sqlite3
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

DB = Path(os.getenv('BOT_DB', str(Path(__file__).resolve().parent / 'paper.sqlite3')))
GATE = 'https://api.gateio.ws/api/v4'
STARTING = 100.0
LEVERAGE = 2.0
INTERVAL = 30
FEE_RATE = 0.0005  # configurable paper assumption, not verified Gate account fee
SLIPPAGE = 0.0002
GRID_PCT = 0.012
TP_PCT = 0.008
MAX_LEVELS = 3
MAX_NOTIONAL = STARTING * LEVERAGE
MAX_PER_SYMBOL = 60.0
MAX_DRAWDOWN = 0.15
SYMBOLS_DEFAULT = ['BTC_USDT', 'ETH_USDT', 'SOL_USDT']  # Gate futures; TradFi symbols use TF:EURUSD
logger = logging.getLogger('paper')
logging.basicConfig(level=logging.INFO)
lock = asyncio.Lock()
state = {'last_update': None, 'last_error': None, 'prices': {}, 'contracts': [], 'tradfi_contracts': [], 'running': False}


def db():
    cx = sqlite3.connect(DB)
    cx.row_factory = sqlite3.Row
    return cx


def init_db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with db() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS config(key TEXT PRIMARY KEY,value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS positions(id INTEGER PRIMARY KEY AUTOINCREMENT,symbol TEXT NOT NULL,side INTEGER NOT NULL,qty REAL NOT NULL,entry REAL NOT NULL,level INTEGER NOT NULL,opened_at INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS trades(id INTEGER PRIMARY KEY AUTOINCREMENT,symbol TEXT,side TEXT,qty REAL,entry REAL,exit REAL,pnl REAL,fees REAL,opened_at INTEGER,closed_at INTEGER,reason TEXT);
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT,ts INTEGER,kind TEXT,message TEXT);
        CREATE TABLE IF NOT EXISTS equity(ts INTEGER PRIMARY KEY,equity REAL,cash REAL);
        ''')
        defaults = {'cash': STARTING, 'peak': STARTING, 'enabled': False, 'symbols': SYMBOLS_DEFAULT, 'realized': 0.0, 'fees': 0.0, 'halted': False}
        for k,v in defaults.items():
            c.execute('INSERT OR IGNORE INTO config VALUES (?,?)', (k,json.dumps(v)))


def get(c,k):
    row=c.execute('SELECT value FROM config WHERE key=?',(k,)).fetchone()
    return json.loads(row['value']) if row else None


def put(c,k,v):
    c.execute('INSERT OR REPLACE INTO config VALUES (?,?)',(k,json.dumps(v)))


def log(c,kind,msg):
    c.execute('INSERT INTO events(ts,kind,message) VALUES (?,?,?)',(int(time.time()),kind,msg))


def all_positions(c):
    return [dict(x) for x in c.execute('SELECT * FROM positions ORDER BY opened_at,id')]


def unrealized(p,price):
    return (price-p['entry'])*p['qty']*p['side']


def snapshot(c):
    ps=all_positions(c)
    cash=get(c,'cash')
    marks=state['prices']
    floating=sum(unrealized(p,marks.get(p['symbol'],p['entry'])) for p in ps)
    eq=cash+floating
    notional=sum(p['qty']*marks.get(p['symbol'],p['entry']) for p in ps)
    return {'cash': round(cash,4),'equity': round(eq,4),'unrealized':round(floating,4), 'realized':round(get(c,'realized'),4),'fees_paid':round(get(c,'fees'),4), 'notional':round(notional,4),'free_notional':round(max(0,MAX_NOTIONAL-notional),4), 'max_notional':MAX_NOTIONAL,'leverage':LEVERAGE,'enabled':get(c,'enabled'),'halted':get(c,'halted'), 'symbols':get(c,'symbols'),'positions':[{**p,'mark':marks.get(p['symbol'],p['entry']), 'pnl':round(unrealized(p,marks.get(p['symbol'],p['entry'])),4)} for p in ps], 'last_update':state['last_update'],'last_error':state['last_error'], 'prices':marks, 'contracts_loaded':len(state['contracts']), 'tradfi_loaded':len(state['tradfi_contracts']), 'mode':'PAPER_ONLY_NO_PRIVATE_API','risk':{'grid_pct':GRID_PCT,'take_profit_pct':TP_PCT,'max_levels':MAX_LEVELS,'max_drawdown':MAX_DRAWDOWN,'fee_rate_assumed':FEE_RATE,'slippage_assumed':SLIPPAGE}}


def open_paper(c,sym,side,usd,price,level):
    current=snapshot(c)
    if current['notional']+usd > MAX_NOTIONAL+1e-7 or current['equity']<=0:
        return
    used=sum(p['qty']*current['prices'].get(sym,p['entry']) for p in current['positions'] if p['symbol']==sym)
    if used+usd>MAX_PER_SYMBOL+1e-7:
        return
    fill=price*(1+SLIPPAGE*side)
    qty=usd/fill
    fee=usd*FEE_RATE
    put(c,'cash',get(c,'cash')-fee)
    put(c,'fees',get(c,'fees')+fee)
    c.execute('INSERT INTO positions(symbol,side,qty,entry,level,opened_at) VALUES(?,?,?,?,?,?)',(sym,side,qty,fill,level,int(time.time())))
    log(c,'OPEN',f'{sym} {"LONG" if side==1 else "SHORT"} level {level}, ${usd:.2f} notional')


def close_symbol(c,sym,price,reason):
    for p in [p for p in all_positions(c) if p['symbol']==sym]:
        fill=price*(1-SLIPPAGE*p['side'])
        pnl=unrealized(p,fill)
        fee=p['qty']*fill*FEE_RATE
        put(c,'cash',get(c,'cash')+pnl-fee)
        put(c,'realized',get(c,'realized')+pnl)
        put(c,'fees',get(c,'fees')+fee)
        c.execute('INSERT INTO trades(symbol,side,qty,entry,exit,pnl,fees,opened_at,closed_at,reason) VALUES(?,?,?,?,?,?,?,?,?,?)', (sym,'LONG' if p['side']==1 else 'SHORT',p['qty'],p['entry'],fill,pnl,fee,p['opened_at'],int(time.time()),reason))
        c.execute('DELETE FROM positions WHERE id=?',(p['id'],))
    log(c,'CLOSE',f'{sym}: {reason}')


async def feed(client,sym):
    # Both sources use PUBLIC GET requests only. Gate TradFi interval 15m is supported.
    tradfi = sym.startswith('TF:')
    if tradfi:
        raw = sym[3:]
        r = await client.get(f'{GATE}/tradfi/symbols/{raw}/klines',
                             params={'kline_type':'15m','limit':90}, timeout=12)
        r.raise_for_status()
        payload = r.json()
        if payload.get('label'):
            raise ValueError(f'{sym}: {payload.get("message",payload["label"])}')
        data = payload.get('data',{}).get('list',[])
        seconds = 900
    else:
        r = await client.get(f'{GATE}/futures/usdt/candlesticks',
                             params={'contract':sym,'interval':'5m','limit':90}, timeout=12)
        r.raise_for_status()
        data = r.json()
        seconds = 300
    if not isinstance(data,list): raise ValueError(f'{sym}: invalid candle payload')
    data = sorted(data,key=lambda x:int(x['t']))
    completed = [x for x in data if int(x['t'])+seconds<=int(time.time())]
    if len(completed)<60: raise ValueError(f'{sym}: insufficient completed candles ({len(completed)})')
    return [float(x['c']) for x in completed]


def ema(vals,period):
    v=vals[0]; alpha=2/(period+1)
    for x in vals[1:]:v=alpha*x+(1-alpha)*v
    return v


async def tick():
    async with lock:
        with db() as c: syms=get(c,'symbols'); active=get(c,'enabled'); halted=get(c,'halted')
        if not syms:return
        try:
            async with httpx.AsyncClient(headers={'Accept':'application/json'},timeout=15) as client:
                results=await asyncio.gather(*[feed(client,s) for s in syms],return_exceptions=True)
            valid={s:res for s,res in zip(syms,results) if not isinstance(res,Exception)}
            errors=[str(res) for res in results if isinstance(res,Exception)]
            if not valid:raise ValueError('; '.join(errors) or 'No market data')
            if errors: raise ValueError('Incomplete market feed; no execution: '+'; '.join(errors))
            # Use latest CLOSED candle as mark; not a real-time tick execution engine.
            state['prices'].update({s:v[-1] for s,v in valid.items()})
            state['last_update']=int(time.time())
            state['last_error']='; '.join(errors) if errors else None
            with db() as c:
                s=snapshot(c)
                peak=max(get(c,'peak'),s['equity'])
                put(c,'peak',peak)
                if s['equity'] <= peak*(1-MAX_DRAWDOWN) or s['equity']<=0:
                    if not halted:
                        for sym in {p['symbol'] for p in all_positions(c)}:
                            if sym in state['prices']:close_symbol(c,sym,state['prices'][sym],'EQUITY_STOP')
                        put(c,'halted',True);put(c,'enabled',False)
                        log(c,'HALT','Max drawdown/equity guard hit; manual reset needed')
                    halted=True;active=False
                c.execute('INSERT OR REPLACE INTO equity VALUES (?,?,?)',(int(time.time()),s['equity'],s['cash']))
                if not active or halted:return
                for sym,closes in valid.items():
                    price=closes[-1]
                    group=[p for p in all_positions(c) if p['symbol']==sym]
                    if group:
                        side=group[0]['side']
                        total_qty=sum(p['qty'] for p in group)
                        avg=sum(p['qty']*p['entry'] for p in group)/total_qty
                        # Basket must cover both expected exit fees and entry fees (entry fees were debited at entry).
                        pnl=sum(unrealized(p,price) for p in group)
                        projected_exit_fee=total_qty*price*FEE_RATE
                        if pnl-projected_exit_fee >= max(0.06,sum(p['qty']*p['entry'] for p in group)*0.001):
                            close_symbol(c,sym,price,'BASKET_TP')
                            continue
                        last=group[-1]
                        if len(group)<MAX_LEVELS and (last['entry']-price)*side/last['entry']>=GRID_PCT:
                            current_notional=sum(p['qty']*state['prices'].get(p['symbol'],p['entry']) for p in all_positions(c))
                            used=sum(p['qty']*price for p in group)
                            next_usd=min(10*(1.5**len(group)),MAX_PER_SYMBOL-used,MAX_NOTIONAL-current_notional)
                            if next_usd>=5:open_paper(c,sym,side,next_usd,price,len(group)+1)
                    else:
                        # Approximation only: 9/35 EMA alignment, 5m completed candles.
                        fast=ema(closes[-40:],9);slow=ema(closes[-60:],35)
                        gap=(fast-slow)/slow
                        side=1 if gap>0.001 else (-1 if gap< -0.001 else 0)
                        if side and snapshot(c)['equity']>=20:
                            open_paper(c,sym,side,10,price,1)
        except Exception as e:
            state['last_error']=str(e)
            logger.exception('paper feed error')


async def runner():
    while True:
        await tick()
        await asyncio.sleep(INTERVAL)


@asynccontextmanager
async def lifespan(app):
    init_db()
    async with httpx.AsyncClient(timeout=15) as client:
        try:
            r=await client.get(f'{GATE}/futures/usdt/contracts',params={'limit':1000});r.raise_for_status()
            state['contracts']=[x['name'] for x in r.json() if isinstance(x,dict) and x.get('name')]
        except Exception as e:state['last_error']=f'Futures discovery: {e}'
        try:
            r=await client.get(f'{GATE}/tradfi/symbols')
            r.raise_for_status()
            data=r.json().get('data',{}).get('list',[])
            state['tradfi_contracts']=[x['symbol'] for x in data if isinstance(x,dict) and x.get('symbol') and x.get('status') == 'open']
        except Exception as e:
            state['last_error']=(state['last_error'] or '') + f' TradFi discovery: {e}'
    task=asyncio.create_task(runner())
    try:yield
    finally:task.cancel()

app=FastAPI(title='BOT8-inspired Gate Paper',lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=os.getenv('CORS_ORIGINS','http://localhost:5173,http://127.0.0.1:5173').split(','),allow_methods=['GET','POST'],allow_headers=['*'])

@app.get('/api/status')
async def status():
    async with lock:
        with db() as c:return snapshot(c)

@app.get('/api/markets')
async def markets():
    return {'contracts':state['contracts'] + ['TF:'+x for x in state['tradfi_contracts']],'note':'Gate futures and TradFi public candles; TF: symbols represent TradFi CFDs, not real positions'}

@app.get('/api/trades')
async def trades():
    with db() as c:return [dict(x) for x in c.execute('SELECT * FROM trades ORDER BY id DESC LIMIT 500')]

@app.get('/api/events')
async def events():
    with db() as c:return [dict(x) for x in c.execute('SELECT * FROM events ORDER BY id DESC LIMIT 150')]

@app.get('/api/equity')
async def equity():
    with db() as c:return [dict(x) for x in c.execute('SELECT * FROM equity ORDER BY ts DESC LIMIT 1000')][::-1]

class Settings(BaseModel):
    enabled:bool
    symbols:list[str]=Field(min_length=1,max_length=8)

@app.post('/api/settings')
async def settings(data:Settings):
    async with lock:
        syms=list(dict.fromkeys(s.upper().strip() for s in data.symbols))
        if any(not s or not s.replace('_','').replace(':','').isalnum() for s in syms):raise HTTPException(400,'Invalid contract')
        if not state['contracts']:raise HTTPException(503,'Contract list not available: do not start without validation')
        available = state['contracts'] + ['TF:'+x for x in state['tradfi_contracts']]
        invalid=[s for s in syms if s not in available]
        if invalid:raise HTTPException(400,f'Contracts not verified by public Gate catalog: {invalid}')
        with db() as c:
            current={p['symbol'] for p in all_positions(c)}
            if current-set(syms):raise HTTPException(409,'Close existing paper positions before removing their symbols')
            if data.enabled and get(c,'halted'):raise HTTPException(409,'Risk stop active. Reset paper account to restart.')
            put(c,'enabled',data.enabled);put(c,'symbols',syms)
            log(c,'SETTINGS',f'Enabled={data.enabled}, symbols={syms}')
        return {'ok':True}

@app.post('/api/close-all')
async def close_all():
    async with lock:
        with db() as c:
            put(c,'enabled',False)
            for sym in {p['symbol'] for p in all_positions(c)}:
                if sym not in state['prices']:raise HTTPException(409,f'No recent paper mark for {sym}')
                close_symbol(c,sym,state['prices'][sym],'MANUAL_CLOSE')
            return {'ok':True}

@app.post('/api/reset')
async def reset():
    async with lock:
        with db() as c:
            put(c,'enabled',False)
            c.execute('DELETE FROM positions');c.execute('DELETE FROM trades');c.execute('DELETE FROM events');c.execute('DELETE FROM equity')
            for k,v in {'cash':STARTING,'peak':STARTING,'realized':0,'fees':0,'halted':False}.items():put(c,k,v)
            log(c,'RESET','Virtual account reset to $100')
    return {'ok':True}
