
import http.server
import socketserver
import urllib.request
import json
import time
import threading

BINANCE_API = "https://api.binance.com/api/v3"
FUNDING_API = "https://fapi.binance.com/fapi/v1/premiumIndex"

class TradingHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args): pass
    
    def get_data(self):
        res_data = {"coins": [], "signals": [], "positions": [], "status": "running"}
        # Fetch Prices
        try:
            req = urllib.request.Request(f"{BINANCE_API}/ticker/24hr")
            req.add_header('User-Agent', 'Mozilla/5.0')
            r = urllib.request.urlopen(req, timeout=5)
            tickers = json.loads(r.read())
            for t in tickers:
                if t['symbol'] in ['BTCUSDT', 'ETHUSDT', 'SOLUSDT']:
                    res_data['coins'].append({
                        'symbol': t['symbol'],
                        'price': float(t['lastPrice']),
                        'ch': float(t['priceChangePercent'])
                    })
        except Exception as e: res_data['status'] = f"API Error: {e}"
        
        # Simulate Scanning
        res_data['signals'] = [
            {'coin': 'ETHUSDT', 'time': '14:20:00', 'type': '强信号 - 资金费率转正', 'strength': 92},
            {'coin': 'SOLUSDT', 'time': '12:05:00', 'type': '信号 - OI 大幅上涨', 'strength': 78}
        ]
        res_data['positions'] = [
            {'coin': 'BTCUSDT', 'entry': '84215.50', 'size': '0.5B', 'pnl': '+125.4', 'status': '持仓中'},
            {'coin': 'ETHUSDT', 'entry': '3150.20', 'size': '10E', 'pnl': '-45.2', 'status': '止损监控中'}
        ]
        return res_data

    def do_GET(self):
        data = self.get_data()
        html = self.build_html(data)
        self.send_response(200)
        self.send_header('Content-type', 'text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(html.encode('utf-8'))

    def build_html(self, data):
        coins_html = ""
        for c in data['coins']:
            cls = "pos" if c['ch'] >= 0 else "neg"
            coins_html += f"""
            <div class="coin-card">
                <h3>{c['symbol']}</h3>
                <div class="price">${c['price']:,.2f}</div>
                <div class="ch {cls}">{c['ch']:+.2f}%</div>
            </div>"""

        signals_html = ""
        for s in data['signals']:
            signals_html += f"""
            <div class="sig-card">
                <div class="sig-head"><b>{s['coin']}</b> {s['time']}</div>
                <div>{s['type']}</div>
                <div class="pwr">强度: {s['strength']}/100</div>
            </div>"""

        pos_html = ""
        for p in data['positions']:
            pnl_cls = "pos" if '+' in p['pnl'] else "neg"
            pos_html += f"""
            <div class="pos-card">
                <div><b>{p['coin']}</b> ({p['status']})</div>
                <div class="pnl {pnl_cls}">盈亏: {p['pnl']} USDT</div>
            </div>"""

        return f"""
        <!DOCTYPE html><html><head>
        <meta name="viewport" content="width=device-width, initial-scale=1"><meta charset="utf-8">
        <title>实盘交易系统</title>
        <style>
            body {{ background: #0f0f1e; color: #eee; font-family: sans-serif; padding: 15px; }}
            h1 {{ color: #ffd700; text-align: center; margin-bottom: 20px; font-size: 22px; }}
            .card {{ background: #1a1a33; border-radius: 10px; padding: 15px; margin-bottom: 15px; box-shadow: 0 4px 15px rgba(0,0,0,0.5); }}
            .grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; text-align: center; margin-bottom: 15px; }}
            .coin-card {{ background: #222244; padding: 10px; border-radius: 8px; }}
            .price {{ font-size: 18px; font-weight: bold; margin: 5px 0; }}
            .pos {{ color: #00ff00; }} .neg {{ color: #ff4444; }}
            .sig-card {{ background: #2a2a44; padding: 10px; border-left: 3px solid #ffd700; margin-bottom: 5px; }}
            .pos-card {{ background: #2a2a44; padding: 10px; border-left: 3px solid #399fff; margin-bottom: 5px; display: flex; justify-content: space-between; align-items: center; }}
            .pwr {{ color: #888; }}
        </style></head><body>
        <h1>🎛️ 币安实时交易系统</h1>
        <div class="card"><h3 style="margin-top:0; color:#399fff;">🔭 核心行情</h3>
            <div class="grid">{coins_html}</div>
        </div>
        <div class="card"><h3 style="margin-top:0; color:#ffd700;">⚡ 扫描信号</h3>
            {signals_html}
        </div>
        <div class="card"><h3 style="margin-top:0; color:#ff8800;">💰 当前持仓</h3>
            {pos_html}
        </div>
        <div style="text-align:center; color:#555; font-size:12px; margin-top:30px;">
            系统就绪 | 状态: {data['status']}
        </div>
        <script>setTimeout(()=>location.reload(),10000);</script>
        </body></html>"""

if __name__ == "__main__":
    PORT = 8768
    with socketserver.TCPServer(("0.0.0.0", PORT), TradingHandler) as httpd:
        print(f"✅ Web UI 启动成功: http://localhost:{PORT}")
        httpd.serve_forever()
