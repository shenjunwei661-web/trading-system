"""Binance Square collector — fetches trending discussion per coin via undocumented API."""

import httpx
from datetime import datetime
from typing import Optional
from core.intelligence.base import IntelSource
from config import settings


class SquareCollector(IntelSource):
    """Collects sentiment from Binance Square (social feed) per coin.

    Uses Binance's internal API via GET with proxy (Cloudflare bypass).
    Query params: hashtag, pageIndex, pageSize, orderBy.
    """

    BASE_URL = "https://www.binance.com/bapi/composite/v4/friendly/pgc/content/queryByHashtag"

    # Coin → hashtag
    HASHTAG_MAP: dict[str, str] = {
        "BTC/USDT": "BTC",
        "ETH/USDT": "ETH",
        "SOL/USDT": "SOL",
        "BNB/USDT": "BNB",
        "DOGE/USDT": "DOGE",
        "TON/USDT": "TON",
        "XRP/USDT": "XRP",
        "ADA/USDT": "ADA",
        "AVAX/USDT": "AVAX",
        "LINK/USDT": "LINK",
        "DOT/USDT": "DOT",
        "SUI/USDT": "SUI",
    }

    def __init__(self):
        super().__init__("binance_square", weight=0.8)

    async def collect(self, symbols: list[str]) -> dict[str, float]:
        """Score each symbol by Binance Square discussion activity.

        Score logic:
        - Checks contentCount + feed engagement for each coin's hashtag
        - Returns -0.1 to 0.7 based on discussion activity
        """
        scores: dict[str, float] = {}
        proxy = settings.PROXY or None
        headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}

        async with httpx.AsyncClient(proxy=proxy, timeout=10) as client:
            for symbol in symbols:
                hashtag = self.HASHTAG_MAP.get(symbol)
                if not hashtag:
                    scores[symbol] = 0.0
                    continue

                try:
                    resp = await client.get(
                        self.BASE_URL,
                        params={
                            "hashtag": hashtag,
                            "pageIndex": 1,
                            "pageSize": 5,
                            "orderBy": "HOT",
                        },
                        headers=headers,
                    )
                    if resp.status_code != 200:
                        scores[symbol] = 0.0
                        continue

                    data = resp.json()
                    body = data.get("data")
                    if not body:
                        scores[symbol] = 0.0
                        continue

                    hashtag_info = body.get("hashtag") or {}
                    content_count = int(hashtag_info.get("contentCount", 0) or 0)
                    view_count = int(hashtag_info.get("viewCount", 0) or 0)

                    feed_data = body.get("feedData") or []
                    total_feed = len(feed_data)

                    # Score based on content count + feed engagement
                    if content_count == 0:
                        scores[symbol] = -0.1  # No discussion
                    elif content_count >= 1_000_000:
                        # Very hot topic
                        scores[symbol] = min(0.7, 0.3 + (total_feed / 10) * 0.4)
                    elif content_count >= 100_000:
                        scores[symbol] = 0.4
                    elif content_count >= 10_000:
                        scores[symbol] = 0.2
                    elif content_count >= 1_000:
                        scores[symbol] = 0.1
                    else:
                        scores[symbol] = 0.0

                except Exception as e:
                    self.last_error = f"{symbol}: {e}"
                    scores[symbol] = 0.0

        self.last_run = datetime.utcnow()
        return scores
