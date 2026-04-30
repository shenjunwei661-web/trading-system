"""Social / Twitter intelligence collector — tracks trader accounts and sentiment.

Uses RSS feeds from crypto news sites as fallback since Twitter/X API
requires a paid tier and nitter instances are unreliable.
"""

import re
import httpx
from datetime import datetime
from typing import Optional
from core.intelligence.base import IntelSource


DEFAULT_TRADERS = [
    {"username": "cryptoSomething", "label": "某交易员", "platform": "twitter"},
]

BULLISH_KEYWORDS = [
    "bought", "long", "bullish", "moon", "pump", "buying", "accumulate",
    "breakout", "support", "buy the dip", "oversold",
    "做多", "买入", "看涨", "抄底", "拉盘", "起飞",
]

BEARISH_KEYWORDS = [
    "sold", "short", "bearish", "dump", "crash", "selling",
    "reject", "resistance", "take profit", "overbought",
    "做空", "卖出", "看跌", "砸盘", "崩盘", "清仓",
]

COIN_KEYWORDS: dict[str, list[str]] = {
    "BTC/USDT": ["btc", "bitcoin", "#btc", "大饼"],
    "ETH/USDT": ["eth", "ethereum", "#eth", "以太"],
    "SOL/USDT": ["sol", "solana", "#sol"],
    "BNB/USDT": ["bnb", "binancecoin"],
    "DOGE/USDT": ["doge", "dogecoin"],
    "TON/USDT": ["ton", "toncoin"],
    "XRP/USDT": ["xrp", "ripple"],
    "ADA/USDT": ["ada", "cardano"],
    "AVAX/USDT": ["avax", "avalanche"],
    "LINK/USDT": ["link", "chainlink"],
    "SUI/USDT": ["sui"],
}

RSS_FEEDS = [
    "https://cointelegraph.com/rss",
    "https://coindesk.com/arc/outboundfeeds/rss/",
]


class SocialCollector(IntelSource):
    """Collects sentiment from social media / trader accounts.

    Attempts nitter.net RSS for tracked Twitter accounts (unreliable).
    Falls back to keyword sentiment analysis on crypto news RSS feeds.
    """

    def __init__(self):
        super().__init__("social_sentiment", weight=1.0)
        self.tracked_accounts: list[dict] = list(DEFAULT_TRADERS)

    def set_accounts(self, accounts: list[dict]):
        self.tracked_accounts = accounts

    def get_accounts(self) -> list[dict]:
        return self.tracked_accounts

    async def collect(self, symbols: list[str]) -> dict[str, float]:
        scores: dict[str, float] = {}
        errors: list[str] = []

        # Try nitter for tracked accounts
        nitter_scores = None
        try:
            nitter_scores = await self._collect_from_nitter(symbols)
        except Exception as e:
            errors.append(f"nitter: {e}")

        # Always run RSS fallback for better coverage
        rss_scores = await self._collect_from_rss(symbols)

        # Merge: prefer nitter data if available, otherwise use RSS
        for symbol in symbols:
            n = nitter_scores.get(symbol, 0.0) if nitter_scores else None
            r = rss_scores.get(symbol, 0.0)

            if n is not None and n != 0.0:
                scores[symbol] = n  # nitter data is more relevant
            else:
                scores[symbol] = r  # fallback to RSS sentiment

        self.last_error = "; ".join(errors) if errors else None
        self.last_run = datetime.utcnow()
        return scores

    async def _collect_from_nitter(self, symbols: list[str]) -> dict[str, float]:
        """Try fetching from nitter RSS for tracked accounts."""
        scores: dict[str, float] = {}
        all_posts: list[str] = []

        for account in self.tracked_accounts:
            username = account.get("username", "")
            if not username:
                continue

            # Try multiple nitter instances
            instances = [
                "https://nitter.net",
                "https://nitter.poast.org",
            ]
            fetched = False
            for base in instances:
                try:
                    async with httpx.AsyncClient(timeout=6, follow_redirects=True) as client:
                        resp = await client.get(
                            f"{base}/{username}/rss",
                            headers={"User-Agent": "Mozilla/5.0"},
                        )
                        if resp.status_code == 200 and len(resp.text) > 100:
                            texts = re.findall(
                                r"<(?:description|title)>(.*?)</(?:description|title)>",
                                resp.text,
                            )
                            all_posts.extend(t[:500] for t in texts[:10])
                            fetched = True
                            break
                except Exception:
                    continue

        if not all_posts:
            return {s: 0.0 for s in symbols}

        for symbol in symbols:
            keywords = COIN_KEYWORDS.get(symbol, [symbol.split("/")[0].lower()])
            bullish = bearish = total = 0
            for post in all_posts:
                post_lower = post.lower()
                if any(kw in post_lower for kw in keywords):
                    total += 1
                    if any(bk in post_lower for bk in BULLISH_KEYWORDS):
                        bullish += 1
                    if any(bk in post_lower for bk in BEARISH_KEYWORDS):
                        bearish += 1

            if total == 0:
                scores[symbol] = 0.0
            else:
                net = (bullish - bearish) / total
                scores[symbol] = max(-0.6, min(0.6, net * 0.8))

        return scores

    async def _collect_from_rss(self, symbols: list[str]) -> dict[str, float]:
        """Analyze crypto news RSS feeds for bullish/bearish sentiment per coin."""
        all_text = ""
        async with httpx.AsyncClient(timeout=15) as client:
            for feed_url in RSS_FEEDS:
                try:
                    resp = await client.get(
                        feed_url,
                        headers={"User-Agent": "Mozilla/5.0"},
                        follow_redirects=True,
                    )
                    if resp.status_code == 200:
                        text = re.sub(r"<[^>]+>", " ", resp.text)
                        all_text += text.lower() + " "
                except Exception:
                    continue

        if not all_text:
            return {s: 0.0 for s in symbols}

        scores: dict[str, float] = {}
        for symbol in symbols:
            keywords = COIN_KEYWORDS.get(symbol, [symbol.split("/")[0].lower()])
            mentions = sum(1 for kw in keywords if kw in all_text)
            if mentions == 0:
                scores[symbol] = 0.0
                continue

            bullish = sum(
                1 for bk in BULLISH_KEYWORDS if bk in all_text
            )
            bearish = sum(
                1 for bk in BEARISH_KEYWORDS if bk in all_text
            )

            net = (bullish - bearish) / max(mentions, 1)
            scores[symbol] = max(-0.4, min(0.4, net * 0.3))

        return scores
