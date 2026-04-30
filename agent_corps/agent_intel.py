#!/usr/bin/env python3
"""
📰 全球情报侦察兵 v2 — 追踪FOMC等宏观事件对币市的影响
监控维度: 消息面 + 链上数据 + 合约市场反应
"""
import json
import requests
import os
import time
from datetime import datetime, timedelta
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent.parent
INTEL_FILE = SCRIPT_DIR / "agent_corps" / "intel_report.json"
FR_FILE = SCRIPT_DIR / "fr_snapshot.json"
BINANCE_API = "https://fapi.binance.com"

# 代理
for var in ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY']:
    os.environ.setdefault(var, 'http://127.0.0.1:7890')

def api_get(url, timeout=30):
    for attempt in range(2):
        try:
            resp = requests.get(url, timeout=timeout)
            if resp.status_code == 200:
                return resp.json()
        except:
            if attempt == 0:
                time.sleep(2)
            else:
                return None
    return None

def check_market_shock():
    """检测FOMC后市场是否出现剧烈波动"""
    tickers = api_get(f"{BINANCE_API}/fapi/v1/ticker/24hr")
    if not tickers:
        return {}
    
    usdt = [t for t in tickers if t['symbol'].endswith('USDT') and float(t.get('quoteVolume', 0)) > 5_000_000]
    
    # 按24h涨跌幅排序
    by_chg = sorted(usdt, key=lambda t: abs(float(t['priceChangePercent'])), reverse=True)
    
    # 按成交量排序
    by_vol = sorted(usdt, key=lambda t: float(t['quoteVolume']), reverse=True)
    
    btc = next((t for t in tickers if t['symbol'] == 'BTCUSDT'), None)
    eth = next((t for t in tickers if t['symbol'] == 'ETHUSDT'), None)
    
    return {
        "timestamp": datetime.now().isoformat(),
        "btc_price": float(btc['lastPrice']) if btc else 0,
        "btc_chg_24h": float(btc['priceChangePercent']) if btc else 0,
        "eth_price": float(eth['lastPrice']) if eth else 0,
        "eth_chg_24h": float(eth['priceChangePercent']) if eth else 0,
        "top_volatile": [{"s": t['symbol'], "chg": float(t['priceChangePercent']), "vol": float(t['quoteVolume'])} for t in by_chg[:10]],
        "top_volume": [{"s": t['symbol'], "price": float(t['lastPrice']), "chg": float(t['priceChangePercent']), "vol": float(t['quoteVolume'])} for t in by_vol[:10]],
        "total_pos_fr": len([t for t in usdt if float(t.get('lastFundingRate', 0) or 0) > 0]),
        "total_neg_fr": len([t for t in usdt if float(t.get('lastFundingRate', 0) or 0) < 0]),
    }

def check_funding_rate_shifts():
    """检测FOMC前后费率变化 — 捕捉市场情绪转向"""
    fr_all = api_get(f"{BINANCE_API}/fapi/v1/premiumIndex")
    if not fr_all:
        return {}
    
    fr_current = {item['symbol']: float(item['lastFundingRate']) for item in fr_all}
    neg_fr = {k: v for k, v in sorted(fr_current.items(), key=lambda x: x[1]) if v < 0}
    pos_fr = {k: v for k, v in sorted(fr_current.items(), key=lambda x: x[1], reverse=True) if v > 0}
    
    # 与上次快照对比找变化
    new_negative = []
    new_positive = []
    if FR_FILE.exists():
        try:
            prev = json.loads(FR_FILE.read_text())
            for sym in neg_fr:
                if sym in prev and prev[sym] >= 0 and prev[sym] < 0.00005:
                    new_negative.append({"s": sym, "prev": prev[sym], "curr": neg_fr[sym]})
            for sym in pos_fr:
                if sym in prev and prev[sym] <= 0 and prev[sym] > -0.00005:
                    new_positive.append({"s": sym, "prev": prev[sym], "curr": pos_fr[sym]})
        except:
            pass
    
    return {
        "neg_count": len(neg_fr),
        "pos_count": len(pos_fr),
        "most_neg": list(neg_fr.items())[:5],
        "most_pos": list(pos_fr.items())[:5],
        "just_turned_neg": new_negative[:5],
        "just_turned_pos": new_positive[:5],
    }

def check_open_interest_surge():
    """FOMC后OI异动检测 — 主力是否在布局"""
    try:
        tickers = api_get(f"{BINANCE_API}/fapi/v1/ticker/24hr")
        if not tickers:
            return []
        usdt = [t for t in tickers if t['symbol'].endswith('USDT') and float(t.get('quoteVolume', 0)) > 2_000_000]
        oi_sorted = sorted(usdt, key=lambda t: abs(float(t.get('openInterestChangePercent', 0) or 0)), reverse=True)
        return [{"s": t['symbol'], "oi_chg": float(t.get('openInterestChangePercent', 0)), "vol": float(t['quoteVolume']), "chg": float(t['priceChangePercent'])} for t in oi_sorted[:10]]
    except:
        return []

def check_liquidation():
    """检测大额爆仓（FOMC后常见）"""
    try:
        # Binance 最近爆仓数据
        resp = requests.get(
            f"{BINANCE_API}/fapi/v1/ticker/24hr",
            timeout=10
        )
        if resp.status_code == 200:
            tickers = resp.json()
            usdt = [t for t in tickers if t['symbol'].endswith('USDT')]
            # 找价格波动大 + 成交量异常的币 = 可能有爆仓
            suspects = sorted(
                [t for t in usdt if float(t.get('quoteVolume', 0)) > 10_000_000],
                key=lambda t: float(t['priceChangePercent']),
            )
            top_losers = suspects[:5]
            top_gainers = sorted(suspects, key=lambda t: float(t['priceChangePercent']), reverse=True)[:5]
            return {
                "possible_liquidation_long": [{"s": t['symbol'], "chg": float(t['priceChangePercent']), "vol": float(t['quoteVolume'])} for t in top_losers],
                "possible_liquidation_short": [{"s": t['symbol'], "chg": float(t['priceChangePercent']), "vol": float(t['quoteVolume'])} for t in top_gainers],
            }
    except:
        return {}

def main():
    tools = []
    
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 📰 全球情报兵出动 (FOMC监控模式)...")
    
    # 1. 市场震荡检测
    shock = check_market_shock()
    if shock:
        btc = shock.get('btc_price', 0)
        btc_chg = shock.get('btc_chg_24h', 0)
        arrow = "📈" if btc_chg >= 0 else "📉"
        print(f"  {arrow} BTC: ${btc:,.0f} ({btc_chg:+.2f}%)")
        print(f"  ETH: ${shock.get('eth_price', 0):,.0f} ({shock.get('eth_chg_24h', 0):+.2f}%)")
        print(f"  费率: {shock.get('total_neg_fr', 0)}负 / {shock.get('total_pos_fr', 0)}正")
        tools.append("market_shock")
    
    # 2. 费率转向检测
    fr_shift = check_funding_rate_shifts()
    if fr_shift:
        if fr_shift.get('just_turned_neg'):
            print(f"  🆕 新转负: {', '.join([n['s'] for n in fr_shift['just_turned_neg'][:3]])}")
        if fr_shift.get('just_turned_pos'):
            print(f"  🆕 新转正: {', '.join([n['s'] for n in fr_shift['just_turned_pos'][:3]])}")
        tools.append("fr_shift")
    
    # 3. OI异动检测
    oi = check_open_interest_surge()
    if oi:
        print(f"  📊 OI暴增: {', '.join([o['s'] for o in oi[:5]])}")
        tools.append("oi_surge")
    
    # 4. 爆仓检测
    liq = check_liquidation()
    if liq:
        if liq.get('possible_liquidation_long'):
            losers = liq['possible_liquidation_long'][:3]
            print(f"  💥 可能多单爆仓: {', '.join([l['s'] + '(' + str(l['chg']) + '%)' for l in losers])}")
        if liq.get('possible_liquidation_short'):
            gainers = liq['possible_liquidation_short'][:3]
            print(f"  💥 可能空单爆仓: {', '.join([g['s'] + '(+' + str(g['chg']) + '%)' for g in gainers])}")
        tools.append("liquidation")
    
    # 保存报告
    report = {
        "timestamp": datetime.now().isoformat(),
        "event": "FOMC Post-Meeting Monitor",
        "shock": shock,
        "funding_shift": fr_shift,
        "oi_surge": oi,
        "liquidation": liq,
        "tools": tools,
    }
    INTEL_FILE.parent.mkdir(exist_ok=True)
    INTEL_FILE.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    
    if not tools:
        print(f"  🟢 市场平静，无明显异动")
    
    print(f"  ✅ 情报扫描完成")

if __name__ == "__main__":
    main()
