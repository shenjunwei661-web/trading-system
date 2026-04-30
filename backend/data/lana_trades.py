"""拉娜 (Lana/@lanaaielsa) 已知实盘交易记录.

数据来源:
  - Odaily 深度报道 (2026-04-17)
  - Binance Square 公开帖子
  - 多家媒体引用 (Gate, Bitget, Coinlive)
"""

from datetime import datetime
from typing import Optional

# 拉娜完整交易过的币种 (按报道整理)
LANA_ALL_SYMBOLS = [
    "BTC/USDT", "ORDI/USDT", "1000SATS/USDT", "1000RATS/USDT",
    "RAVE/USDT", "TRUMP/USDT", "DRIFT/USDT",
    "BASED/USDT", "SIREN/USDT", "EIGEN/USDT",
    "PIXEL/USDT", "EDGE/USDT", "BAN/USDT",
    "ASTER/USDT", "AIA/USDT", "FIGHT/USDT",
    "GENIUS/USDT", "CL/USDT", "GIGGLE/USDT",
    "HYPE/USDT", "BLESS/USDT", "PUMP/USDT",
    "HEMI/USDT", "CFX/USDT",
]

# 币安人生 (Binance Life) 是 BSC 上的 meme, 没有标准 USDT 交易对
LANA_MEME_TOKENS = ["BINANCE_LIFE"]


# ── 已知的交易记录 ──

KNOWN_TRADES = [
    {
        "symbol": "ORDI/USDT",
        "side": "long",
        "entry_price": 3.25,
        "leverage": 25,
        "profit_pct": 1299.69,
        "profit_usd": 22000,
        "notes": "最大盈利单之一, 三层共振入场",
        "source": "Odaily/Bitget 报道",
        "date": "2026-04-16",
    },
    {
        "symbol": "1000SATS/USDT",
        "side": "long",
        "entry_price": None,  # 未披露入场价
        "leverage": 25,
        "profit_pct": 935,
        "profit_usd": 5611,
        "notes": "Ordinals 生态, 跟 ORDI 同期持有",
        "source": "Odaily/Bitget 报道",
        "date": "2026-04-16",
    },
    {
        "symbol": "1000RATS/USDT",
        "side": "long",
        "entry_price": None,
        "leverage": 20,
        "profit_pct": 473,
        "profit_usd": 2926,
        "notes": "Ordinals 生态",
        "source": "Odaily/Bitget 报道",
        "date": "2026-04-16",
    },
    {
        "symbol": "RAVE/USDT",
        "side": "long",
        "entry_price": 0.5,
        "leverage": None,  # 未披露
        "profit_pct": None,  # 从 0.5 到 13 = +2500%
        "profit_usd": None,
        "notes": "从 0.5 入场, 最高到 13U, 是主要盈利来源之一",
        "source": "Binance Square 社区引用",
        "date": "2026-04-13",
    },
    {
        "symbol": "TRUMP/USDT",
        "side": "long",
        "entry_price": None,
        "leverage": None,
        "profit_pct": None,
        "profit_usd": None,
        "notes": "社区观察到拉哪开了 TRUMP 多单",
        "source": "Binance Square @三和社区-xuehaha",
        "date": "2026-04-17",
    },
    {
        "symbol": "DRIFT/USDT",
        "side": "long",
        "entry_price": None,
        "leverage": None,
        "profit_pct": None,
        "profit_usd": None,
        "notes": "纯做多两周 3000 倍后开多 DRIFT",
        "source": "Binance Square @三和社区-冷小博",
        "date": "2026-04-18",
    },
    {
        "symbol": "GENIUS/USDT",
        "side": "long",
        "entry_price": None,
        "leverage": None,
        "profit_pct": None,
        "profit_usd": -6880,
        "notes": "新币波动大, 放宽止损, 浮亏超 6880U 仍未平仓",
        "source": "Odaily 报道 (Lana 本人解释)",
        "date": "2026-04-16",
    },
    {
        "symbol": "BINANCE_LIFE",  # MEME 币, 非标准交易对
        "side": "long",
        "entry_price": None,
        "leverage": None,
        "profit_pct": None,
        "profit_usd": None,
        "notes": "主要盈利来源之一(前三大盈利币种)",
        "source": "Odaily 报道",
        "date": "2026-04-16",
    },
    {
        "symbol": "HYPE/USDT",
        "side": "long",
        "entry_price": None,
        "leverage": None,
        "profit_pct": None,
        "profit_usd": None,
        "notes": "交易过的币种之一",
        "source": "Odaily 报道 (完整币种列表)",
        "date": "2026-04-16",
    },
    {
        "symbol": "PUMP/USDT",
        "side": "long",
        "entry_price": None,
        "leverage": None,
        "profit_pct": None,
        "profit_usd": None,
        "notes": "交易过的币种之一",
        "source": "Odaily 报道 (完整币种列表)",
        "date": "2026-04-16",
    },
    {
        "symbol": "CFX/USDT",
        "side": "long",
        "entry_price": None,
        "leverage": None,
        "profit_pct": None,
        "profit_usd": None,
        "notes": "交易过的币种之一",
        "source": "Odaily 报道 (完整币种列表)",
        "date": "2026-04-16",
    },
    {
        "symbol": "EIGEN/USDT",
        "side": "long",
        "entry_price": None,
        "leverage": None,
        "profit_pct": None,
        "profit_usd": None,
        "notes": "交易过的币种之一",
        "source": "Odaily 报道 (完整币种列表)",
        "date": "2026-04-16",
    },
    {
        "symbol": "PIXEL/USDT",
        "side": "long",
        "entry_price": None,
        "leverage": None,
        "profit_pct": None,
        "profit_usd": None,
        "notes": "交易过的币种之一",
        "source": "Odaily 报道 (完整币种列表)",
        "date": "2026-04-16",
    },
    {
        "symbol": "BAN/USDT",
        "side": "long",
        "entry_price": None,
        "leverage": None,
        "profit_pct": None,
        "profit_usd": None,
        "notes": "交易过的币种之一",
        "source": "Odaily 报道 (完整币种列表)",
        "date": "2026-04-16",
    },
]


def get_trades_by_symbol(symbol: str) -> list[dict]:
    """查某个币种的已知交易记录."""
    return [t for t in KNOWN_TRADES if t["symbol"] == symbol]


def get_profitable_symbols() -> list[str]:
    """返回拉娜盈利过的币种."""
    return list(set(
        t["symbol"] for t in KNOWN_TRADES
        if t.get("profit_usd") is None or t["profit_usd"] > 0
    ))


def get_summary() -> dict:
    """返回拉娜交易数据摘要."""
    total_trades = len(KNOWN_TRADES)
    profitable_trades = sum(1 for t in KNOWN_TRADES
                           if t.get("profit_usd") and t["profit_usd"] > 0)
    losing_trades = sum(1 for t in KNOWN_TRADES
                       if t.get("profit_usd") and t["profit_usd"] < 0)
    total_profit = sum(t.get("profit_usd") or 0 for t in KNOWN_TRADES)

    return {
        "total_known_trades": total_trades,
        "profitable_trades": profitable_trades,
        "losing_trades": losing_trades,
        "total_known_profit_usd": total_profit,
        "all_symbols_count": len(LANA_ALL_SYMBOLS),
        "all_symbols": LANA_ALL_SYMBOLS,
        "start_capital": 100,
        "peak_value": 250000,
        "days_to_peak": 8,
        "known_winrate_approx": profitable_trades / total_trades if total_trades else 0,
    }
