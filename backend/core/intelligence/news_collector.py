"""News intelligence collector — fetches and analyzes crypto news sentiment.

Primary: CryptoPanic (free tier, 200 req/day, needs auth_token).
Fallback: CoinTelegraph + CoinDesk RSS → keyword sentiment analysis.
"""

import re
import httpx
from datetime import datetime, timedelta
from typing import Optional
from core.intelligence.base import IntelSource
from config import settings

COIN_NEWS_KEYWORDS: dict[str, list[str]] = {
    "BTC/USDT": ["bitcoin", "btc"],
    "ETH/USDT": ["ethereum", "eth"],
    "SOL/USDT": ["solana", "sol"],
    "BNB/USDT": ["bnb", "binance coin"],
    "DOGE/USDT": ["dogecoin", "doge"],
    "TON/USDT": ["toncoin", "ton", "telegram open network"],
    "XRP/USDT": ["xrp", "ripple"],
    "ADA/USDT": ["cardano", "ada"],
    "AVAX/USDT": ["avalanche", "avax"],
    "LINK/USDT": ["chainlink", "link"],
    "SUI/USDT": ["sui"],
}

BULLISH_NEWS_KW = [
    "surge", "rally", "breakout", "bullish", "upgrade", "partnership",
    "launch", "approval", "adoption", "institutional", "etf", "all-time high",
    "主网上线", "升级", "合作", "获批", "大涨", "突破",
]

BEARISH_NEWS_KW = [
    "hack", "exploit", "ban", "crackdown", "crash", "dump", "sell-off",
    "liquidation", "regulatory", "fine", "lawsuit", "delist",
    "被盗", "黑客", "监管", "禁止", "大跌", "崩盘", "清算",
]

RSS_FEEDS = [
    ("CoinTelegraph", "https://cointelegraph.com/rss"),
    ("CoinDesk", "https://coindesk.com/arc/outboundfeeds/rss/"),
]


class NewsCollector(IntelSource):
    """Collects and analyzes crypto news sentiment.

    Primary: CryptoPanic (free tier, 200 req/day).
    Fallback: CoinTelegraph + CoinDesk RSS feeds (always available).
    """

    CRYPTOPANIC_URL = "https://cryptopanic.com/api/v1/posts/"

    def __init__(self):
        super().__init__("news_sentiment", weight=1.5)
        self.cryptopanic_token: Optional[str] = settings.CRYPTOPANIC_TOKEN

    async def collect(self, symbols: list[str]) -> dict[str, float]:
        errors: list[str] = []

        # Try CryptoPanic first if token configured
        if self.cryptopanic_token:
            try:
                articles = await self._fetch_cryptopanic()
                if articles:
                    scores = {
                        sym: self._analyze_articles(articles, sym)
                        for sym in symbols
                    }
                    self.last_run = datetime.utcnow()
                    return scores
            except Exception as e:
                errors.append(f"cryptopanic: {e}")

        # Fallback: RSS feed parsing
        try:
            articles = await self._fetch_rss_articles()
            if articles:
                scores = {
                    sym: self._analyze_articles(articles, sym)
                    for sym in symbols
                }
                self.last_error = "; ".join(errors) if errors else None
                self.last_run = datetime.utcnow()
                return scores
        except Exception as e:
            errors.append(f"rss: {e}")

        # Ultimate fallback: no data
        self.last_error = "; ".join(errors) if errors else "no news sources available"
        self.last_run = datetime.utcnow()
        return {sym: 0.0 for sym in symbols}

    async def _fetch_cryptopanic(self) -> list[dict]:
        """Fetch latest crypto news from CryptoPanic."""
        params = {
            "auth_token": self.cryptopanic_token,
            "kind": "news",
            "public": "true",
            "limit": 50,
        }
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(self.CRYPTOPANIC_URL, params=params)
            if resp.status_code == 200:
                return resp.json().get("results", [])
        return []

    async def _fetch_rss_articles(self) -> list[dict]:
        """Parse crypto news RSS feeds into article-like dicts."""
        articles: list[dict] = []
        async with httpx.AsyncClient(timeout=15) as client:
            for name, feed_url in RSS_FEEDS:
                try:
                    resp = await client.get(
                        feed_url,
                        headers={"User-Agent": "Mozilla/5.0"},
                        follow_redirects=True,
                    )
                    if resp.status_code != 200:
                        continue

                    raw = resp.text

                    # Extract items
                    items = re.findall(r"<item>(.*?)</item>", raw, re.DOTALL)
                    if not items:
                        items = re.findall(
                            r"<entry>(.*?)</entry>", raw, re.DOTALL
                        )

                    for item in items:
                        title_match = re.search(
                            r"<title>(.*?)</title>", item, re.DOTALL
                        )
                        desc_match = re.search(
                            r"<description>(.*?)</description>", item, re.DOTALL
                        )
                        title = title_match.group(1) if title_match else ""
                        desc = desc_match.group(1) if desc_match else ""
                        # Strip CDATA if present
                        title = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", title)
                        title = re.sub(r"<[^>]+>", "", title)
                        desc = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", desc)
                        desc = re.sub(r"<[^>]+>", "", desc)

                        if title or desc:
                            articles.append({
                                "title": title,
                                "metadata": {"description": desc},
                                "votes": {"positive": 0, "negative": 0},
                                "_source": name,
                            })
                except Exception:
                    continue

        return articles

    def _analyze_articles(self, articles: list[dict], symbol: str) -> float:
        """Analyze news articles for a specific coin and return sentiment score."""
        keywords = COIN_NEWS_KEYWORDS.get(symbol, [])
        if not keywords:
            return 0.0

        relevant: list[float] = []
        for article in articles:
            title = (article.get("title", "") or "").lower()
            content = (article.get("metadata", {}).get("description", "") or "").lower()
            combined = title + " " + content

            if not any(kw in combined for kw in keywords):
                continue

            # Sentiment from community votes (CryptoPanic only)
            votes = article.get("votes", {})
            positive = int(votes.get("positive", 0) or 0)
            negative = int(votes.get("negative", 0) or 0)
            total_votes = positive + negative
            vote_score = (positive - negative) / total_votes if total_votes > 0 else 0.0

            # Sentiment from keyword matching
            kw_score = 0.0
            if any(bk in title for bk in BULLISH_NEWS_KW):
                kw_score += 0.3
            if any(bk in title for bk in BEARISH_NEWS_KW):
                kw_score -= 0.3

            # For RSS articles (no votes), rely entirely on keyword score
            if total_votes == 0:
                relevant.append(kw_score)
            else:
                relevant.append(vote_score * 0.5 + kw_score * 0.5)

        if not relevant:
            return 0.0

        return sum(relevant) / len(relevant)
