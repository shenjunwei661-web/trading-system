"""Market data service — fetches and caches real-time market data."""

from typing import Optional
from core.exchange import ExchangeGateway


class MarketService:
    """Service for fetching market data with optional caching."""

    def __init__(self, exchange_name: str = "binance"):
        self.exchange_name = exchange_name

    async def get_ticker(self, symbol: str) -> dict:
        """Get real-time ticker for a symbol."""
        ticker = await ExchangeGateway.fetch_ticker(symbol, self.exchange_name)
        return {
            "exchange": self.exchange_name,
            "symbol": ticker.get("symbol", symbol),
            "last": ticker.get("last"),
            "bid": ticker.get("bid"),
            "ask": ticker.get("ask"),
            "high_24h": ticker.get("high"),
            "low_24h": ticker.get("low"),
            "volume_24h": ticker.get("baseVolume"),
            "change_24h_pct": ticker.get("percentage"),
            "funding_rate": None,
            "open_interest": None,
        }

    async def get_tickers(self) -> list[dict]:
        """Get tickers for all active symbols."""
        tickers = await ExchangeGateway.fetch_tickers(self.exchange_name)
        result = []
        for symbol, t in tickers.items():
            if t.get("last") is not None:
                result.append({
                    "exchange": self.exchange_name,
                    "symbol": symbol,
                    "last": t.get("last"),
                    "bid": t.get("bid"),
                    "ask": t.get("ask"),
                    "high_24h": t.get("high"),
                    "low_24h": t.get("low"),
                    "volume_24h": t.get("baseVolume"),
                    "change_24h_pct": t.get("percentage"),
                })
        return result

    async def get_klines(self, symbol: str, timeframe: str = "1h", limit: int = 100) -> list[dict]:
        """Get OHLCV candlestick data."""
        klines = await ExchangeGateway.fetch_ohlcv(symbol, timeframe, limit, self.exchange_name)
        return [
            {
                "timestamp": k[0],
                "open": k[1],
                "high": k[2],
                "low": k[3],
                "close": k[4],
                "volume": k[5],
            }
            for k in klines
        ]

    async def get_order_book(self, symbol: str, limit: int = 50) -> dict:
        """Get order book for a symbol."""
        ob = await ExchangeGateway.fetch_order_book(symbol, limit, self.exchange_name)
        return {
            "symbol": symbol,
            "bids": [{"price": p, "amount": a} for p, a in ob.get("bids", [])],
            "asks": [{"price": p, "amount": a} for p, a in ob.get("asks", [])],
        }

    async def get_funding_rate(self, symbol: str) -> Optional[dict]:
        """Get current funding rate for a perpetual symbol."""
        try:
            fr = await ExchangeGateway.fetch_funding_rate(symbol, self.exchange_name)
            return {
                "exchange": self.exchange_name,
                "symbol": fr.get("symbol", symbol),
                "funding_rate": fr.get("fundingRate"),
                "next_funding_time": fr.get("nextFundingTime"),
            }
        except Exception:
            return None

    async def get_funding_rates(self) -> list[dict]:
        """Get funding rates for all active perpetuals."""
        try:
            rates = await ExchangeGateway.fetch_funding_rates(self.exchange_name)
            result = []
            for symbol, fr in rates.items():
                if fr.get("fundingRate") is not None:
                    result.append({
                        "exchange": self.exchange_name,
                        "symbol": symbol,
                        "funding_rate": fr.get("fundingRate"),
                        "next_funding_time": fr.get("nextFundingTimestamp"),
                    })
            return result
        except Exception:
            return []

    async def get_open_interest(self, symbol: str) -> Optional[dict]:
        """Get open interest for a symbol."""
        try:
            oi = await ExchangeGateway.fetch_open_interest(symbol, self.exchange_name)
            return {
                "symbol": oi.get("symbol", symbol),
                "open_interest": oi.get("openInterest"),
            }
        except Exception:
            return None

    async def get_ticker_with_funding(self, symbol: str) -> dict:
        """Combined ticker + funding rate + open interest."""
        ticker = await self.get_ticker(symbol)
        fr = await self.get_funding_rate(symbol)
        oi = await self.get_open_interest(symbol)
        if fr:
            ticker["funding_rate"] = fr["funding_rate"]
        if oi:
            ticker["open_interest"] = oi["open_interest"]
        return ticker
