#!/usr/bin/env python3
"""
简易交易看板 - 单文件, 纯Python http.server
端口: 8080
手机/PC自适应
"""
import os, json, time, requests, http.server, urllib.parse
from pathlib import Path
from datetime import datetime

os.environ.setdefault('http_proxy', 'http://127.0.0.1:7890')
os.environ.setdefault('https_proxy', 'http://127.0.0.1:7890')

SCRIPT_DIR = Path(__file__).parent
BINANCE_API = "https://fapi.binance.com"

# 缓存
_cache = {}

def api_get(endpoint, params=None):
    url = f"{BINANCE_API}{endpoint}"
    try:
        r = requests.get(url, params=params, timeout=8)
        return r.json()
    except:
        return []

def get_data():
    now = datetime.now().strftime('%H:%M:%S')
    
    # 价格
    tickers = api_get('/fapi/v1/ticker/24hr') or []
    
    # 费率
    fr_all = api_get('/fapi/v1/premiumIndex') or []
    fr_map = {}
    for item in fr_all:
        if item.get('symbol','').endswith('USDT'):
            fr_map[item['symbol']] = float(item.get('lastFundingRate',0))
    
    # 大币
    majors = ['BTCUSDT','ETHUSDT','SOLUSDT','BNBUSDT']
    major_data = {}
    for t in tickers:
        if t['symbol'] in majors:
            major_data[t['symbol']] = {
                'p': float(t['lastPrice']),
                'c': float(t['priceChangePercent'])
            }
    
    # 成交量排序
    volumes = []
    gainers = []
    losers = []
    for t in tickers:
        if t['symbol'].endswith('USDT'):
            v = float(t['quoteVolume'])
            p = float(t['priceChangePercent'])
            volumes.append((t['symbol'], float(t['lastPrice']), p, v))
            if p > 0: gainers.append((t['symbol'], float(t['lastPrice']), p))
            elif p < 0: losers.append((t['symbol'], float(t['lastPrice']), p))
    
    volumes.sort(key=lambda x: x[3], reverse=True)
    gainers.sort(key=lambda x: x[2], reverse=True)
    losers.sort(key=lambda x: x[2])
    
    # 费率排序
    pos_fr = sorted([(s, r) for s, r in fr_map.items() if r > 0], key=lambda x: x[1], reverse=True)[:15]
    neg_fr = sorted([(s, r) for s, r in fr_map.items() if r < 0], key=lambda x: x[1])[:15]
    
    # 本地数据
    positions = []
    try:
        f = SCRIPT_DIR / "positions.json"
        if f.exists():
            positions = json.loads(f.read_text())
    except: pass
    
    trades = []
    try:
        f = SCRIPT_DIR / "trades.csv"
        if f.exists():
            lines = f.read_text().strip().split('\n')
            if len(lines) > 1:
                trades = [l.split(',') for l in lines[-11:-1]]
    except: pass
    
    # 日志
    logs = []
    try:
        f = SCRIPT_DIR / "scanner.log"
        if f.exists():
            logs = f.read_text().strip().split('\n')[-30:]
    except: pass
    
    return {
        'now': now,
        'majors': major_data,
        'volumes': volumes[:15],
        'gainers': gainers[:10],
        'losers': losers[:10],
        'pos_fr': pos_fr[:10],
        'neg_fr': neg_fr[:10],
        'positions': [p for p in positions if p.get('status')=='open'],
        'trades': trades,
        'logs': logs,
        'total_coins': len(volumes),
    }

HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<title>📊 交易看板</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{background:#0a0a1a;color:#e0e0e0;font-family:-apple-system,sans-serif;line-height:1.5}
.container{max-width:1400px;margin:0 auto;padding:10px}
.header{background:linear-gradient(135deg,#0f1a2e,#1a1a3a);border-radius:12px;padding:14px;margin-bottom:12px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;box-shadow:0 4px 20px rgba(0,0,0,.4)}
.header h1{font-size:18px;color:#ffd700}
.time{color:#888;font-size:12px}
.badge{display:inline-block;padding:2px 8px;border-radius:10px;font-size:11px;font-weight:bold;background:#00c853;color:#000}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin-bottom:12px}
.card{background:#131325;border-radius:10px;padding:12px;text-align:center;box-shadow:0 2px 8px rgba(0,0,0,.3)}
.card .l{color:#888;font-size:11px}
.card .v{font-size:20px;font-weight:bold;margin:4px 0}
.gold{color:#ffd700}.green{color:#00ff88}.blue{color:#399fff}.red{color:#ff5252}
.section{background:#131325;border-radius:12px;padding:14px;margin-bottom:12px;box-shadow:0 2px 8px rgba(0,0,0,.3)}
.section h3{font-size:14px;margin-bottom:10px;padding-bottom:6px;border-bottom:1px solid #2a2a4a;display:flex;align-items:center;gap:6px;color:#ffd700}
.majors{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px;margin-bottom:12px}
.major{background:#1a1a35;border-radius:8px;padding:10px;text-align:center}
.major .n{font-size:13px;font-weight:bold;margin-bottom:4px}
.major .p{font-size:16px;font-weight:bold}
.major .c{font-size:12px}
.pos{color:#00ff88}.neg{color:#ff5252}
table{width:100%;border-collapse:collapse;font-size:12px}
th{text-align:left;padding:6px 4px;color:#888;font-size:10px;border-bottom:1px solid #2a2a4a;white-space:nowrap}
td{padding:6px 4px;border-bottom:1px solid #1a1a3a;white-space:nowrap}
tr:hover{background:#1a1a35}
.log{font-family:monospace;font-size:10px;color:#888;line-height:1.8;max-height:300px;overflow-y:auto}
.log .err{color:#ff5252}
.pos-grid{display:grid;gap:8px}
.pos-item{background:#1a1a35;border-radius:8px;padding:10px;border-left:3px solid #399fff}
.pos-item .n{font-weight:bold;color:#399fff;font-size:14px}
.pos-item .d{color:#aaa;font-size:11px;margin-top:4px}
.pos-item .d span{color:#fff;font-weight:bold}
.empty{color:#555;padding:20px;text-align:center}
@media(min-width:768px){
  .container{padding:20px}
  .header h1{font-size:22px}
  .two-col{display:grid;grid-template-columns:1fr 1fr;gap:12px}
  .three-col{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px}
}
.loading{text-align:center;padding:30px;color:#555}
</style>
</head>
<body><div class="container">
<div class="header">
  <h1>📊 币安合约交易看板</h1>
  <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
    <span id="badge" class="badge">● 运行中</span>
    <span class="time" id="clock">--:--:--</span>
    <button onclick="load()" style="background:#399fff;border:none;border-radius:6px;padding:4px 10px;color:#000;font-weight:bold;cursor:pointer;font-size:11px">↻</button>
  </div>
</div>

<div class="grid" id="stats">
  <div class="card"><div class="l">持仓</div><div class="v blue" id="s-pos">-</div></div>
  <div class="card"><div class="l">扫描</div><div class="v gold" id="s-coins">-</div></div>
  <div class="card"><div class="l">涨</div><div class="v green" id="s-up">-</div></div>
  <div class="card"><div class="l">跌</div><div class="v red" id="s-down">-</div></div>
</div>

<div class="majors" id="majors">
  <div class="loading">加载中...</div>
</div>

<div style="margin-bottom:12px;display:flex;gap:4px;overflow-x:auto;scrollbar-width:none">
  <button class="tab act" onclick="show('v')" style="flex:1;padding:6px;border:none;border-radius:6px;cursor:pointer;font-size:12px;font-weight:bold">🏆 排行</button>
  <button class="tab" onclick="show('f')" style="flex:1;padding:6px;border:none;border-radius:6px;cursor:pointer;font-size:12px;font-weight:bold">💸 费率</button>
  <button class="tab" onclick="show('p')" style="flex:1;padding:6px;border:none;border-radius:6px;cursor:pointer;font-size:12px;font-weight:bold">💰 持仓</button>
  <button class="tab" onclick="show('l')" style="flex:1;padding:6px;border:none;border-radius:6px;cursor:pointer;font-size:12px;font-weight:bold">📋 日志</button>
</div>

<div id="page-v" class="page">
  <div class="three-col">
    <div class="section"><h3>🔥 成交额 Top</h3><table id="t-vol"></table></div>
    <div class="section"><h3>🚀 涨幅榜</h3><table id="t-up"></table></div>
    <div class="section"><h3>📉 跌幅榜</h3><table id="t-down"></table></div>
  </div>
</div>
<div id="page-f" class="page" style="display:none">
  <div class="two-col">
    <div class="section"><h3>🔴 最高费率</h3><table id="t-posfr"></table></div>
    <div class="section"><h3>🟢 最低费率</h3><table id="t-negfr"></table></div>
  </div>
</div>
<div id="page-p" class="page" style="display:none">
  <div class="section"><h3>💰 当前持仓</h3><div id="positions"></div></div>
  <div class="section"><h3>📝 最近交易</h3><div id="trades"></div></div>
</div>
<div id="page-l" class="page" style="display:none">
  <div class="section"><h3>📋 扫描日志</h3><div class="log" id="logs"></div></div>
</div>

<div style="text-align:center;color:#444;font-size:10px;padding:15px 0" id="footer">Trading Dashboard v3.0</div>
</div>

<script>
let autoTimer = setInterval(load, 15000);
document.getElementById('clock').textContent = new Date().toLocaleTimeString('zh-CN');
setInterval(()=>{document.getElementById('clock').textContent=new Date().toLocaleTimeString('zh-CN')},1000);

function show(id){
  document.querySelectorAll('.page').forEach(p=>p.style.display='none');
  document.getElementById('page-'+id).style.display='block';
  document.querySelectorAll('.tab').forEach(t=>t.style.background='#151528',t.style.color='#888');
  event.target.style.background='#399fff';
  event.target.style.color='#000';
}

function fmt(n){
  if(n>=1e9) return '$'+(n/1e9).toFixed(2)+'B';
  if(n>=1e6) return '$'+(n/1e6).toFixed(1)+'M';
  if(n>=1e3) return '$'+(n/1e3).toFixed(0)+'K';
  return '$'+n.toFixed(2);
}
function fr(v){return (v*100).toFixed(4)+'%'}
function pr(v){
  if(v>=1000) return v.toFixed(2);
  if(v>=1) return v.toFixed(4);
  return v.toFixed(8);
}

function load(){
  fetch('/api/data')
    .then(r=>r.json())
    .then(d=>{
      document.getElementById('s-pos').textContent = d.positions.length;
      document.getElementById('s-coins').textContent = d.total_coins;
      
      let up=0, down=0;
      for(let m in d.majors){if(d.majors[m].c>0)up++;else down++}
      document.getElementById('s-up').textContent = up;
      document.getElementById('s-down').textContent = down;
      
      // 大币
      let mh='';
      for(let s in d.majors){
        let x=d.majors[s], cls=x.c>=0?'pos':'neg';
        mh+='<div class="major"><div class="n">'+s.replace('USDT','')+'</div><div class="p">$'+pr(x.p)+'</div><div class="c '+cls+'">'+(x.c>=0?'▲ ':'▼ ')+x.c.toFixed(2)+'%</div></div>';
      }
      document.getElementById('majors').innerHTML = mh;
      
      // 成交额
      let vh='<tr><th>币种</th><th>价格</th><th>涨跌</th><th>成交额</th></tr>';
      for(let r of d.volumes){
        let cls=r[2]>=0?'pos':'neg';
        vh+='<tr><td style="color:#399fff;font-weight:bold">'+r[0].replace('USDT','')+'</td><td>$'+pr(r[1])+'</td><td class="'+cls+'">'+r[2].toFixed(2)+'%</td><td style="color:#ffd700">'+fmt(r[3])+'</td></tr>';
      }
      document.getElementById('t-vol').innerHTML = vh;
      
      // 涨幅
      let uh='<tr><th>币种</th><th>价格</th><th>涨幅</th></tr>';
      for(let r of d.gainers){
        uh+='<tr><td style="color:#399fff;font-weight:bold">'+r[0].replace('USDT','')+'</td><td>$'+pr(r[1])+'</td><td class="pos">+'+r[2].toFixed(2)+'%</td></tr>';
      }
      document.getElementById('t-up').innerHTML = uh;
      
      // 跌幅
      let dh='<tr><th>币种</th><th>价格</th><th>跌幅</th></tr>';
      for(let r of d.losers){
        dh+='<tr><td style="color:#399fff;font-weight:bold">'+r[0].replace('USDT','')+'</td><td>$'+pr(r[1])+'</td><td class="neg">'+r[2].toFixed(2)+'%</td></tr>';
      }
      document.getElementById('t-down').innerHTML = dh;
      
      // 费率
      let pfh='<tr><th>币种</th><th>费率</th></tr>';
      for(let r of d.pos_fr){
        pfh+='<tr><td style="color:#399fff;font-weight:bold">'+r[0].replace('USDT','')+'</td><td style="color:#00c853">'+fr(r[1])+'</td></tr>';
      }
      document.getElementById('t-posfr').innerHTML = pfh;
      
      let nfh='<tr><th>币种</th><th>费率</th></tr>';
      for(let r of d.neg_fr){
        nfh+='<tr><td style="color:#399fff;font-weight:bold">'+r[0].replace('USDT','')+'</td><td style="color:#ff5252">'+fr(r[1])+'</td></tr>';
      }
      document.getElementById('t-negfr').innerHTML = nfh;
      
      // 持仓
      let ph='';
      if(d.positions.length===0){
        ph='<div class="empty">🟢 当前无持仓</div>';
      }else{
        for(let p of d.positions){
          let sc=p.side==='LONG'?'#00ff88':'#ff5252';
          ph+='<div class="pos-item"><div class="n">'+p.symbol.replace('USDT','')+' <span style="color:'+sc+';font-size:11px">'+p.side+'</span></div>';
          ph+='<div class="d">入场: <span>$'+p.entry_price+'</span> | 数量: <span>'+p.qty+'</span> | 杠杆: <span>'+p.leverage+'x</span></div>';
          if(p.stop_loss) ph+='<div class="d">止损: <span style="color:#ff5252">$'+p.stop_loss+'</span> | 止盈: <span style="color:#00c853">$'+p.take_profit+'</span></div>';
          if(p.oi_change) ph+='<div class="d">OI: <span style="color:#ffd700">+'+p.oi_change.toFixed(1)+'%</span></div>';
          ph+='</div>';
        }
      }
      document.getElementById('positions').innerHTML = ph;
      
      // 交易
      let th='';
      if(d.trades.length===0){
        th='<div class="empty">暂无交易记录</div>';
      }else{
        th='<table><tr><th>时间</th><th>币种</th><th>方向</th><th>价格</th></tr>';
        for(let r of d.trades){
          th+='<tr><td style="color:#888">'+(r[0]||'').substring(5,16)+'</td><td style="color:#399fff;font-weight:bold">'+(r[1]||'').replace('USDT','')+'</td><td style="color:'+(r[3]==='BUY'?'#00ff88':'#ff5252')+'">'+(r[3]||'')+'</td><td>$'+(r[4]||'')+'</td></tr>';
        }
        th+='</table>';
      }
      document.getElementById('trades').innerHTML = th;
      
      // 日志
      let lh='';
      for(let l of d.logs){
        let cls='';
        if(l.includes('ERROR')) cls='err';
        lh+=l.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')+'\\n';
      }
      document.getElementById('logs').textContent = lh;
      
      document.getElementById('footer').textContent = 'Trading Dashboard v3.0 | 最后更新: '+d.now;
    })
    .catch(e=>{
      document.getElementById('majors').innerHTML = '<div class="loading">⚠️ 加载失败，自动重试...</div>';
    });
}

load();
</script>
</body></html>"""

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args): pass
    
    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path == '/api/data':
            data = get_data()
            body = json.dumps(data).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(body)
        else:
            body = HTML.encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(body)

if __name__ == '__main__':
    PORT = 8080
    server = http.server.HTTPServer(('0.0.0.0', PORT), Handler)
    print(f"📊 交易看板: http://localhost:{PORT}")
    print(f"📱 局域网: http://<本机IP>:{PORT}")
    server.serve_forever()
