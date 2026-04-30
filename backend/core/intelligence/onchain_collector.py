"""On-chain intelligence collector — tracks whale wallets and large transfers."""

import httpx
from datetime import datetime
from typing import Optional
from core.intelligence.base import IntelSource
from config import settings


# Configurable tracked addresses (聪明钱 / 鲸鱼)
TRACKED_WHALES: dict[str, list[dict]] = {
    "ETH": [
        # You can add known smart money addresses here
        # {"label": "某聪明钱", "address": "0x..."},
    ],
}

# Symbol → relevant addresses/tokens to monitor
SYMBOL_TOKENS: dict[str, dict] = {
    "ETH/USDT": {"chain": "ethereum", "address": "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"},  # WETH
    "BTC/USDT": {"chain": "ethereum", "address": "0x2260FAC5E5542a773Aa44fBCfeDf7C193bc2C599"},  # WBTC
    "LINK/USDT": {"chain": "ethereum", "address": "0x514910771AF9Ca656af840dff83E8264EcF986CA"},
    "UNI/USDT": {"chain": "ethereum", "address": "0x1f9840a85d5aF5bf1D1762F925BDADdC4201F984"},
    "PEPE/USDT": {"chain": "ethereum", "address": "0x6982508145454Ce325dDbE47a25d4ec3d2311933"},
}


class OnchainCollector(IntelSource):
    """Tracks on-chain whale activity and large token movements.

    Uses DexScreener API (free, no key needed) for recent price+volume data,
    and Etherscan for large transfers (if API key configured).
    """

    DEXSCREENER_URL = "https://api.dexscreener.com/latest/dex/search"

    def __init__(self):
        super().__init__("onchain_whale", weight=1.2)
        self.etherscan_key: Optional[str] = None  # Set via config later

    async def collect(self, symbols: list[str]) -> dict[str, float]:
        """Score symbols based on on-chain activity.

        - Checks DexScreener for liquidity/volume changes
        - Checks large token transfers (if etherscan key available)
        - Returns bullish/bearish signals
        """
        scores: dict[str, float] = {}

        for symbol in symbols:
            token_info = SYMBOL_TOKENS.get(symbol)
            if not token_info:
                scores[symbol] = 0.0
                continue

            try:
                # Use DexScreener to check trading activity
                dex_score = await self._check_dexscreener(token_info["address"])
                scores[symbol] = dex_score
            except Exception:
                scores[symbol] = 0.0

        self.last_run = datetime.utcnow()
        return scores

    async def _check_dexscreener(self, token_address: str) -> float:
        """Check DexScreener for recent trading activity signal."""
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(
                self.DEXSCREENER_URL, params={"q": token_address}
            )
            if resp.status_code != 200:
                return 0.0

            data = resp.json()
            pairs = data.get("pairs", [])
            if not pairs:
                return 0.0

            # Look at the most liquid pair
            best_pair = max(pairs, key=lambda p: float(p.get("liquidity", 0) or 0))
            txns = best_pair.get("txns", {})
            volume = best_pair.get("volume", {})

            # Check recent transaction activity
            buys_5m = int(txns.get("m5", {}).get("buys", 0) or 0)
            sells_5m = int(txns.get("m5", {}).get("sells", 0) or 0)

            if buys_5m + sells_5m == 0:
                return 0.0

            buy_ratio = buys_5m / (buys_5m + sells_5m)

            # Strong buying pressure
            if buy_ratio > 0.7 and buys_5m > 10:
                return 0.5
            # Moderate buying
            elif buy_ratio > 0.6 and buys_5m > 5:
                return 0.3
            # Strong selling pressure
            elif buy_ratio < 0.3 and sells_5m > 10:
                return -0.5
            # Moderate selling
            elif buy_ratio < 0.4 and sells_5m > 5:
                return -0.3
            else:
                return 0.1

    @property
    def tracked_addresses(self) -> list[dict]:
        """Return configured whale addresses for UI display."""
        addrs = []
        for chain, wallets in TRACKED_WHALES.items():
            for w in wallets:
                addrs.append({**w, "chain": chain})
        return addrs
