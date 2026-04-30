#!/usr/bin/env python3
"""
📊 市场分析兵 - 分析市场趋势、成交量、OI变化、资金费率
"""
import json
import os
import time
import requests
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent.parent
FR_FILE = SCRIPT_DIR / "fr_snapshot.json"
ANALYSIS_FILE = SCRIPT_DIR / "agent_corps" / "analysis_report.json"
BINANCE_API = "https://fapi.binance.com"

# 使用环境变量代理（与server.py一致）
for var in ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY']:
    os.environ.setdefault(var, 'http://127.0.0.1:7890')


def api_get(url, timeout=60):
    """带超时和重试的GET请求"""
    for attempt in range(2):
        try:
            resp = requests.get(url, timeout=timeout)
            if resp.status_code == 200:
                return resp.json()
        except Exception as e:
            if attempt == 0:
                time.sleep(2)
            else:
                raise e
    return None


def get_top_movers():
    """获取24h涨跌幅前列的币"""
    data = api_get(f"{BINANCE_API}/fapi/v1/ticker/24hr")
    if not data:
        return {"top_gainers": [], "top_losers": []}
    usdt_tickers = [t for t in data if t['symbol'].endswith('USDT') and float(t.get('quoteVolume', 0)) > 1_000_000]
    
    by_chg = sorted(usdt_tickers, key=lambda t: float(t['priceChangePercent']), reverse=True)
    return {
        "top_gainers": [{"s": t['symbol'], "chg": float(t['priceChangePercent']), "vol": float(t['quoteVolume'])} for t in by_chg[:10]],
        "top_losers": [{"s": t['symbol'], "chg": float(t['priceChangePercent']), "vol": float(t['quoteVolume'])} for t in by_chg[-10:]],
    }

def get_funding_analysis():
    """分析资金费率情况"""
    fr_all = api_get(f"{BINANCE_API}/fapi/v1/premiumIndex")
    if not fr_all:
        return {"negative_count": 0, "positive_count": 0, "most_negative": [], "most_positive": [], "newly_negative": []}
    fr_current = {item['symbol']: float(item['lastFundingRate']) for item in fr_all}
    
    negative = {k: v for k, v in sorted(fr_current.items(), key=lambda x: x[1]) if v < 0}
    positive = {k: v for k, v in sorted(fr_current.items(), key=lambda x: x[1], reverse=True) if v > 0}
    
    neg_count = len(negative)
    pos_count = len(positive)
    
    # 读取上次快照分析转负
    new_negative = []
    if FR_FILE.exists():
        try:
            prev = json.loads(FR_FILE.read_text())
            for sym in negative:
                if sym in prev and prev[sym] >= 0:
                    new_negative.append({"symbol": sym, "prev_fr": prev[sym], "current_fr": negative[sym]})
        except:
            pass
    
    return {
        "negative_count": neg_count,
        "positive_count": pos_count,
        "most_negative": list(negative.items())[:5],
        "most_positive": list(positive.items())[:5],
        "newly_negative": new_negative[:10],
    }

def get_oi_surge():
    """找出OI大幅增长的币"""
    tickers = api_get(f"{BINANCE_API}/fapi/v1/ticker/24hr")
    if not tickers:
        return []
    oi_sorted = sorted(
        [t for t in tickers if t['symbol'].endswith('USDT') and float(t.get('quoteVolume', 0)) > 1_000_000],
        key=lambda t: abs(float(t.get('openInterestChangePercent', 0) or 0)),
        reverse=True
    )
    return [{"s": t['symbol'], "oi_chg_pct": float(t.get('openInterestChangePercent', 0)), "vol": float(t['quoteVolume'])} for t in oi_sorted[:10]]

def main():
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 📊 市场分析兵出动...")
    
    movers = get_top_movers()
    funding = get_funding_analysis()
    oi_surge = get_oi_surge()
    
    report = {
        "timestamp": datetime.now().isoformat(),
        "market": movers,
        "funding": funding,
        "oi_surge": oi_surge,
    }
    
    ANALYSIS_FILE.parent.mkdir(exist_ok=True)
    ANALYSIS_FILE.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    
    # 打印摘要
    print(f"  涨幅榜: {', '.join([m['s'] for m in movers['top_gainers'][:5]])}")
    print(f"  跌幅榜: {', '.join([m['s'] for m in movers['top_losers'][:5]])}")
    print(f"  费率: {funding['negative_count']}负/{funding['positive_count']}正")
    if funding['newly_negative']:
        print(f"  新转负: {', '.join([n['symbol'] for n in funding['newly_negative'][:5]])}")
    print(f"  OI异动: {', '.join([o['s'] for o in oi_surge[:5]])}")

if __name__ == "__main__":
    main()
