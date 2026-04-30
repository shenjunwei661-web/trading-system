"""Exchange gateway — wraps ccxt for multi-exchange support."""

import ccxt.async_support as ccxt
from typing import Optional, Any
from config import settings


def _get_credentials(exchange_name: str, api_key: Optional[str], api_secret: Optional[str]) -> tuple:
    """Get API credentials, falling back to env config."""
    if api_key and api_secret:
        return api_key, api_secret
    # Fall back to configured keys
    if exchange_name == "binance":
        return settings.BINANCE_API_KEY or "", settings.BINANCE_API_SECRET or ""
    return "", ""


class ExchangeGateway:
    """Unified interface to crypto exchanges via ccxt."""

    _instances: dict[str, ccxt.Exchange] = {}

    SUPPORTED_EXCHANGES = {
        "binance": ccxt.binance,
        "binanceusdm": ccxt.binanceusdm,
        "okx": ccxt.okx,
        "bybit": ccxt.bybit,
        "coinbase": ccxt.coinbase,
        "kucoin": ccxt.kucoin,
        "gate": ccxt.gate,
    }

    @classmethod
    def get_default_options(cls, exchange_name: str) -> dict:
        """Get sensible default options for each exchange."""
        common = {
            "enableRateLimit": True,
            "options": {"defaultType": "future" if exchange_name in ("binanceusdm",) else "swap"},
        }
        if exchange_name == "binance":
            common["options"] = {"defaultType": "future"}
        elif exchange_name == "okx":
            common["options"] = {"defaultType": "swap"}
        elif exchange_name == "bybit":
            common["options"] = {"defaultType": "linear"}
        if settings.PROXY:
            common["proxies"] = {"http": settings.PROXY, "https": settings.PROXY}
            common["aiohttp_proxy"] = settings.PROXY
        return common

    @classmethod
    async def get_exchange(
        cls,
        exchange_name: str = "binance",
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        testnet: bool = False,
    ) -> ccxt.Exchange:
        """Get or create a cached exchange instance."""
        cache_key = f"{exchange_name}:{testnet}"
        if cache_key in cls._instances:
            return cls._instances[cache_key]

        exchange_class = cls.SUPPORTED_EXCHANGES.get(exchange_name)
        if not exchange_class:
            raise ValueError(f"Unsupported exchange: {exchange_name}. Supported: {list(cls.SUPPORTED_EXCHANGES.keys())}")

        opts = cls.get_default_options(exchange_name)
        key, secret = _get_credentials(exchange_name, api_key, api_secret)
        exchange = exchange_class({
            **opts,
            "apiKey": key,
            "secret": secret,
        })

        # Configure testnet
        if testnet:
            if exchange_name == "binance":
                exchange.urls["api"] = exchange.urls["test"]
            elif exchange_name == "bybit":
                exchange.set_sandbox_mode(True)

        cls._instances[cache_key] = exchange
        return exchange

    @classmethod
    async def load_markets(cls, exchange_name: str = "binance") -> dict:
        """Load and cache market data for an exchange."""
        exchange = await cls.get_exchange(exchange_name)
        return await exchange.load_markets()

    # ── Market Data ──

    @classmethod
    async def fetch_ticker(cls, symbol: str, exchange_name: str = "binance") -> dict:
        exchange = await cls.get_exchange(exchange_name)
        return await exchange.fetch_ticker(symbol)

    @classmethod
    async def fetch_tickers(cls, exchange_name: str = "binance") -> dict[str, Any]:
        exchange = await cls.get_exchange(exchange_name)
        return await exchange.fetch_tickers()

    @classmethod
    async def fetch_ohlcv(
        cls, symbol: str, timeframe: str = "1h", limit: int = 100,
        exchange_name: str = "binance",
    ) -> list[list]:
        exchange = await cls.get_exchange(exchange_name)
        return await exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)

    @classmethod
    async def fetch_order_book(cls, symbol: str, limit: int = 50, exchange_name: str = "binance") -> dict:
        exchange = await cls.get_exchange(exchange_name)
        return await exchange.fetch_order_book(symbol, limit=limit)

    @classmethod
    async def fetch_funding_rate(cls, symbol: str, exchange_name: str = "binance") -> dict:
        exchange = await cls.get_exchange(exchange_name)
        return await exchange.fetch_funding_rate(symbol)

    @classmethod
    async def fetch_funding_rates(cls, exchange_name: str = "binance") -> dict[str, Any]:
        exchange = await cls.get_exchange(exchange_name)
        return await exchange.fetch_funding_rates()

    @classmethod
    async def fetch_open_interest(cls, symbol: str, exchange_name: str = "binance") -> dict:
        exchange = await cls.get_exchange(exchange_name)
        return await exchange.fetch_open_interest(symbol)

    @classmethod
    async def fetch_balance(cls, exchange_name: str = "binance") -> dict:
        exchange = await cls.get_exchange(exchange_name)
        return await exchange.fetch_balance()

    # ── Trading ──

    @classmethod
    async def create_order(
        cls,
        symbol: str,
        order_type: str,
        side: str,
        amount: float,
        price: Optional[float] = None,
        params: Optional[dict] = None,
        exchange_name: str = "binance",
    ) -> dict:
        exchange = await cls.get_exchange(exchange_name)
        return await exchange.create_order(symbol, order_type, side, amount, price, params or {})

    @classmethod
    async def cancel_order(
        cls, order_id: str, symbol: str, exchange_name: str = "binance",
    ) -> dict:
        exchange = await cls.get_exchange(exchange_name)
        return await exchange.cancel_order(order_id, symbol)

    @classmethod
    async def fetch_open_orders(cls, symbol: Optional[str] = None, exchange_name: str = "binance") -> list:
        exchange = await cls.get_exchange(exchange_name)
        return await exchange.fetch_open_orders(symbol)

    @classmethod
    async def fetch_positions(cls, symbols: Optional[list[str]] = None, exchange_name: str = "binance") -> list:
        exchange = await cls.get_exchange(exchange_name)
        return await exchange.fetch_positions(symbols)

    @classmethod
    async def set_leverage(cls, leverage: int, symbol: str, exchange_name: str = "binance"):
        exchange = await cls.get_exchange(exchange_name)
        return await exchange.set_leverage(leverage, symbol)

    # ── Cleanup ──

    @classmethod
    async def close_all(cls):
        for key, inst in cls._instances.items():
            await inst.close()
        cls._instances.clear()
