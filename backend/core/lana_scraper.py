"""拉娜 (Lana/@lanaaielsa) 交易数据采集器.

监测币安广场上提及拉娜的帖子, 提取实盘交易记录.
持续更新 known_trades 数据库, 用于策略调优.

工作流:
  1. 定期扫描币安广场 hashtag 拉哪 和关键币种
  2. 提取帖子中的交易信息 (方向/币种/入场价/杠杆等)
  3. 合并到已知交易记录中
  4. 提供对账和统计接口
"""

import json
import re
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional
from collections import defaultdict

import httpx

from config import settings
from data.lana_trades import KNOWN_TRADES, LANA_ALL_SYMBOLS

logger = logging.getLogger(__name__)

# 拉娜相关的币安广场搜索标签
SEARCH_TAGS = [
    "拉哪", "拉娜", "lanaaielsa",
    "ORDI", "RAVE", "DRIFT", "TRUMP",
]

# 交易关键词模式 (中文)
TRADE_KEYWORDS = [
    "做多", "开多", "多单", "long",
    "开仓", "入场", "进场", "entry",
    "止盈", "止损", "止损",
    "倍", "杠杆", "leverage",
    "U", "usd", "盈利", "亏损",
]


class LanaTradeScraper:
    """拉娜实盘交易数据采集器."""

    def __init__(self):
        self.trades: list[dict] = list(KNOWN_TRADES)
        self.seen_post_ids: set[str] = set()
        self.last_scan_time: Optional[datetime] = None
        self.new_trades_found: int = 0

    async def scan_binance_square(self) -> list[dict]:
        """扫描币安广场寻找拉娜相关交易帖子."""
        proxy = settings.PROXY or None
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        }
        new_trades = []

        async with httpx.AsyncClient(proxy=proxy, timeout=10) as client:
            for tag in SEARCH_TAGS:
                try:
                    resp = await client.get(
                        "https://www.binance.com/bapi/composite/v4/friendly/pgc/content/queryByHashtag",
                        params={
                            "hashtag": tag,
                            "pageIndex": 1,
                            "pageSize": 20,
                            "orderBy": "HOT",
                        },
                        headers=headers,
                    )
                    if resp.status_code != 200:
                        continue

                    data = resp.json()
                    feed = data.get("data", {}).get("feedData") or []
                    for item in feed:
                        post_id = str(item.get("id", ""))
                        if post_id and post_id in self.seen_post_ids:
                            continue
                        if post_id:
                            self.seen_post_ids.add(post_id)

                        content = item.get("content", "") or ""
                        trade_info = self._extract_trade_info(content, item)
                        if trade_info:
                            trade_info["source_post_id"] = post_id
                            trade_info["source_tag"] = tag
                            trade_info["scraped_at"] = datetime.utcnow().isoformat()
                            trade_info["author"] = item.get("authorName", "")
                            new_trades.append(trade_info)

                except Exception as e:
                    logger.debug(f"Error scanning tag '{tag}': {e}")

        # 去重合并新发现的交易
        for trade in new_trades:
            if not self._is_duplicate(trade):
                self.trades.append(trade)
                self.new_trades_found += 1
                logger.info(f"[拉娜采集] 发现新交易: {trade.get('symbol')} {trade.get('side')}")

        self.last_scan_time = datetime.utcnow()
        return new_trades

    def _extract_trade_info(self, content: str, item: dict) -> Optional[dict]:
        """从帖子内容中提取交易信息."""
        if not content or len(content) < 10:
            return None

        # 确定是否讨论拉娜
        is_about_lana = any(kw in content for kw in ["拉哪", "拉娜", "lana", "这位大佬"])
        if not is_about_lana:
            return None

        # 查找涉及的币种
        found_symbols = set()
        for sym in LANA_ALL_SYMBOLS:
            base = sym.split("/")[0]
            if base in content.upper() or base in content:
                found_symbols.add(sym)

        if not found_symbols:
            return None

        # 判断方向 (拉娜仅做多, 提及拉娜的帖子默认推定为做多)
        side = None
        if any(kw in content for kw in ["做多", "开多", "多单", "long", "多多多", "多", "开多"]):
            side = "long"
        elif any(kw in content for kw in ["做空", "开空", "空单", "short"]):
            side = "short"
        elif is_about_lana:
            # 拉娜只做多, 提及她的帖子未明确方向时推定做多
            side = "long"

        # 尝试提取价格
        price_patterns = [
            r'(?:入场|进场|entry|开仓)[\s:]*(?:价[格位])?[\s:]*(\d+\.?\d*)',
            r'(\d+\.?\d*)[\s]*(?:入场|进场|entry)',
        ]
        entry_price = None
        for pattern in price_patterns:
            m = re.search(pattern, content)
            if m:
                try:
                    entry_price = float(m.group(1))
                except ValueError:
                    pass

        # 尝试提取杠杆 (排除"XX倍"表示收益倍数的语境)
        leverage = None
        # Only match when "x/倍" is near "杠杆" or position-related words
        lev_match = re.search(r'(?:杠杆|开仓)[^。]*?(\d{1,2})\s*[xX倍]', content)
        if not lev_match:
            lev_match = re.search(r'(\d{1,2})\s*[xX]\s*(?:杠杆|做)', content)
        if not lev_match:
            lev_match = re.search(r'(\d{1,2})\s*[xX倍](?!\s*(?:收|回|赚|盈利|收益|回报))', content)
        if lev_match:
            try:
                v = int(lev_match.group(1))
                if 0 < v <= 150:  # 杠杆一般是 1-150x
                    leverage = v
            except ValueError:
                pass
        if lev_match:
            try:
                leverage = int(lev_match.group(1))
            except ValueError:
                pass

        result = {
            "symbol": list(found_symbols)[0] if len(found_symbols) == 1 else list(found_symbols),
            "all_symbols_mentioned": list(found_symbols),
            "side": side or "unknown",
            "entry_price": entry_price,
            "leverage": leverage,
            "content_snippet": content[:200],
            "confidence": self._calc_confidence(content),
        }
        return result

    def _calc_confidence(self, content: str) -> str:
        """根据内容质量评估可信度."""
        score = 0
        if re.search(r'\d+\.?\d*', content):
            score += 1
        if re.search(r'\d+\s*[xX倍]', content):
            score += 1
        if re.search(r'(做多|开多|long)', content, re.I):
            score += 1
        if re.search(r'(止盈|止损|盈亏|liquidation)', content, re.I):
            score += 1
        if re.search(r'[U$]\s*\d+', content):
            score += 1

        if score >= 4:
            return "high"
        elif score >= 2:
            return "medium"
        return "low"

    def _is_duplicate(self, trade: dict) -> bool:
        """检查是否已有相同交易记录."""
        for existing in self.trades:
            existing_symbols = existing.get("symbol", "")
            new_symbols = trade.get("symbol", "")

            # 如果是列表, 取第一个币种
            if isinstance(existing_symbols, list):
                existing_symbols = existing_symbols[0] if existing_symbols else ""
            if isinstance(new_symbols, list):
                new_symbols = new_symbols[0] if new_symbols else ""

            if existing_symbols == new_symbols and existing.get("side") == trade.get("side"):
                # 如果已有精确入场价, 认为是重复
                if existing.get("entry_price") and trade.get("entry_price"):
                    if abs(existing["entry_price"] - trade["entry_price"]) < 0.01:
                        return True
        return False

    def get_all_trades(self) -> list[dict]:
        """获取所有已知交易记录."""
        return self.trades

    def get_recent_trades(self, limit: int = 20) -> list[dict]:
        """获取最近发现的交易."""
        recent = [t for t in self.trades if t.get("scraped_at")]
        recent.sort(key=lambda x: x.get("scraped_at", ""), reverse=True)
        return recent[:limit]

    def get_stats(self) -> dict:
        """统计信息."""
        longs = sum(1 for t in self.trades if t.get("side") == "long")
        shorts = sum(1 for t in self.trades if t.get("side") == "short")
        with_price = sum(1 for t in self.trades if t.get("entry_price"))
        with_leverage = sum(1 for t in self.trades if t.get("leverage"))
        high_conf = sum(1 for t in self.trades if t.get("confidence") == "high")

        return {
            "total_trades": len(self.trades),
            "known_long_trades": longs,
            "known_short_trades": shorts,
            "trades_with_entry_price": with_price,
            "trades_with_leverage": with_leverage,
            "high_confidence_trades": high_conf,
            "new_trades_from_scraper": self.new_trades_found,
            "last_scrape": self.last_scan_time.isoformat() if self.last_scan_time else None,
        }


# Singleton
lana_scraper = LanaTradeScraper()
