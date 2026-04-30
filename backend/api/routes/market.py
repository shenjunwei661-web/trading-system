"""Market data API routes."""

from typing import Optional
from fastapi import APIRouter, Query

from services.market import MarketService
from core.exchange import ExchangeGateway
from adapters import existing_strategy

router = APIRouter(tags=["market"], prefix="/market")


@router.get("/ticker")
async def get_ticker(symbol: str = "BTC/USDT", exchange: str = "binance"):
    """Get real-time ticker for a symbol."""
    svc = MarketService(exchange)
    ticker = await svc.get_ticker_with_funding(symbol)
    return ticker


@router.get("/tickers")
async def get_tickers(exchange: str = "binance"):
    """Get tickers for all active symbols."""
    svc = MarketService(exchange)
    return await svc.get_tickers()


@router.get("/klines")
async def get_klines(
    symbol: str = "BTC/USDT",
    timeframe: str = "1h",
    limit: int = 100,
    exchange: str = "binance",
):
    """Get OHLCV candlestick data."""
    svc = MarketService(exchange)
    return await svc.get_klines(symbol, timeframe, limit)


@router.get("/depth")
async def get_depth(symbol: str = "BTC/USDT", limit: int = 50, exchange: str = "binance"):
    """Get order book depth."""
    svc = MarketService(exchange)
    return await svc.get_order_book(symbol, limit)


@router.get("/funding")
async def get_funding_rates(exchange: str = "binance"):
    """Get all funding rates."""
    svc = MarketService(exchange)
    return await svc.get_funding_rates()


@router.get("/funding/{symbol}")
async def get_funding_rate(symbol: str, exchange: str = "binance"):
    """Get funding rate for a symbol."""
    svc = MarketService(exchange)
    result = await svc.get_funding_rate(symbol)
    if result is None:
        return {"symbol": symbol, "funding_rate": None}
    return result


@router.get("/open-interest/{symbol}")
async def get_open_interest(symbol: str, exchange: str = "binance"):
    """Get open interest for a symbol."""
    svc = MarketService(exchange)
    result = await svc.get_open_interest(symbol)
    if result is None:
        return {"symbol": symbol, "open_interest": None}
    return result


@router.get("/exchanges")
async def list_exchanges():
    """List supported exchanges."""
    return {"exchanges": list(ExchangeGateway.SUPPORTED_EXCHANGES.keys())}


# ── Existing system integration routes ──

@router.get("/existing/status")
async def get_existing_system_status():
    """Get status from the existing trading-scanner system."""
    return existing_strategy.get_system_status()


@router.get("/existing/funding-snapshot")
async def get_existing_funding_snapshot():
    """Get funding rate snapshot from existing system."""
    return existing_strategy.get_funding_snapshot() or {}


@router.get("/existing/signals")
async def get_existing_signals():
    """Get signals from existing system."""
    return existing_strategy.get_signals()
