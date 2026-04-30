#!/usr/bin/env python3
"""
📣 通知兵 - 汇总各兵种报告，生成综合简报
"""
import json
import requests
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent.parent
CORPS_DIR = SCRIPT_DIR / "agent_corps"

# 读取.env配置
def load_env():
    env = {}
    env_file = SCRIPT_DIR / ".env.oi"
    if env_file.exists():
        for line in env_file.read_text().strip().split('\n'):
            if '=' in line and not line.startswith('#'):
                k, v = line.split('=', 1)
                env[k.strip()] = v.strip()
    return env

env = load_env()
TG_BOT_TOKEN = env.get('TG_BOT_TOKEN', '')
TG_CHAT_ID = env.get('TG_CHAT_ID', '')

def send_tg(text):
    if not TG_BOT_TOKEN or not TG_CHAT_ID:
        print("[TG] 未配置")
        return
    url = f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage"
    try:
        requests.post(url, json={'chat_id': TG_CHAT_ID, 'text': text[:4000], 'parse_mode': 'HTML'}, timeout=10)
    except Exception as e:
        print(f"[TG] 失败: {e}")

def load_report(name):
    path = CORPS_DIR / name
    if path.exists():
        try:
            return json.loads(path.read_text())
        except:
            return None
    return None

def build_briefing():
    """生成综合简报"""
    analyst = load_report("analysis_report.json") or {}
    risk = load_report("risk_report.json") or {}
    intel = load_report("intel_report.json") or {}
    ops = load_report("ops_report.json") or {}
    strategy = load_report("strategy_report.json") or {}
    
    now = datetime.now().strftime("%m-%d %H:%M")
    
    lines = [f"🤖 Agent军团简报 @ {now}", ""]
    
    # ⚙️ 运维
    server_status = "✅ 运行中" if ops.get("server_running") else "❌ 已停止"
    lines.append(f"⚙️ 服务: {server_status}")
    
    # 📊 市场
    funding = analyst.get("funding", {})
    neg = funding.get("negative_count", "?")
    pos = funding.get("positive_count", "?")
    lines.append(f"📊 费率: {neg}负/{pos}正")
    
    new_neg = funding.get("newly_negative", [])
    if new_neg:
        lines.append(f"  新转负: {', '.join([n['symbol'] for n in new_neg[:3]])}")
    
    # 🛡️ 风控
    risk_lvl = risk.get("risk_level", "LOW")
    risk_icon = {"LOW": "🟢", "MEDIUM": "🟡", "HIGH": "🔴"}
    lines.append(f"🛡️ 风控: {risk_icon.get(risk_lvl, '⚪')} {risk_lvl}")
    
    positions = risk.get("open_positions", 0)
    lines.append(f"  持仓: {positions} 个")
    
    # 💡 策略
    if strategy.get("suggestions"):
        lines.append(f"💡 策略建议: {strategy['suggestions'][0][:60]}")
    
    # 📰 情报
    snapshot = intel.get("market_snapshot", [])
    if snapshot:
        btc = next((i for i in snapshot if i.get('coin') == 'bitcoin'), None)
        eth = next((i for i in snapshot if i.get('coin') == 'ethereum'), None)
        if btc:
            chg = btc.get('change_24h', 0)
            arrow = "📈" if chg and chg > 0 else "📉"
            lines.append(f"📰 BTC: ${btc.get('price_usd', '?')} {arrow} {chg:+.2f}%")
        if eth:
            chg = eth.get('change_24h', 0)
            lines.append(f"  ETH: ${eth.get('price_usd', '?')} ({chg:+.2f}%)" if chg else "")
    
    return "\n".join(lines)

def main():
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 📣 通知兵出动...")
    briefing = build_briefing()
    print(briefing)
    send_tg(briefing)
    print("[TG] 简报已推送 ✅")

if __name__ == "__main__":
    main()
