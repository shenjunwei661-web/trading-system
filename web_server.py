import http.server
import socketserver
import json
import urllib.request
import threading

# Allow address reuse so we don't get "Address already in use" on crash
socketserver.TCPServer.allow_reuse_address = True

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api":
            try:
                data = json.loads(urllib.request.urlopen("https://api.binance.com/api/v3/ticker/24hr", timeout=5).read())
                res = {d["symbol"]: {"price": float(d["lastPrice"]), "change": float(d["priceChangePercent"])} for d in data if d["symbol"].endswith("USDT")}
            except:
                res = {"error": "API failed"}
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(res).encode())
        elif self.path == "/mobile":
            html = """<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Mobile</title><style>body{background:#111;color:#0f0;font-family:sans-serif;padding:10px}</style></head><body><h1>📱 Mobile</h1><div id="c"></div><script>setInterval(()=>fetch("/api").then(r=>r.json()).then(j=>document.getElementById("c").innerHTML=Object.keys(j).slice(0,5).map(k=>j[k]?"<b>"+k+"</b> $"+j[k].price+" ("+j[k].change+"%)":"").join("<br>"), 5000)</script></body></html>"""
            self.send_response(200)
            self.send_header("Content-type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html.encode())
        elif self.path == "/desktop":
            html = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>Desktop</title><style>body{background:#111;color:#0f0;font-family:sans-serif;margin:0;padding:20px;text-align:center} .grid{display:grid;grid-template-columns:repeat(3, 1fr);gap:20px} .card{background:#222;padding:20px;border-radius:10px}</style></head><body><h1>💻 Desktop</h1><div class="grid" id="c"></div><script>setInterval(()=>fetch("/api").then(r=>r.json()).then(j=>document.getElementById("c").innerHTML=Object.keys(j).slice(0,9).map(k=>j[k]?"<div class='card'><h2>"+k+"</h2><div>$"+j[k].price+"</div><div>"+j[k].change+"%"+" </div></div>":").join(""), 5000)</script></body></html>"""
            self.send_response(200)
            self.send_header("Content-type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html.encode())
        else:
            self.send_response(302)
            self.send_header("Location", "/desktop")
            self.end_headers()

    def log_message(self, format, *args):
        pass # Silence logs

print("Starting services...")
t1 = threading.Thread(target=lambda: socketserver.TCPServer(("", 8766), Handler).serve_forever())
t1.daemon = True
t1.start()
print(" Mobile: http://127.0.0.1:8766/mobile")

print(" Desktop: http://127.0.0.1:8767/desktop")
socketserver.TCPServer(("", 8767), Handler).serve_forever()
