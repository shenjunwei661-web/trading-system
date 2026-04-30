"""Trading API routes — order placement and strategy management."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from models.database import get_db
from schemas.schemas import OrderRequest, OrderResponse, StrategyCreate, StrategyResponse, CancelOrderRequest
from services.order import OrderService
from core.strategy import strategy_engine, StrategyEngine
from core.risk import risk_engine
from core.paper_trading import paper_trading
from core.auto_trader import auto_trader

router = APIRouter(tags=["trading"], prefix="/trading")


@router.post("/order")
async def place_order(order: OrderRequest, db: AsyncSession = Depends(get_db)):
    """Place an order on the exchange."""
    svc = OrderService(order.exchange)
    try:
        result = await svc.place_order(
            symbol=order.symbol,
            side=order.side,
            order_type=order.order_type,
            quantity=order.quantity,
            price=order.price,
            leverage=order.leverage,
            reduce_only=order.reduce_only,
            db=db,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/order")
async def cancel_order(req: CancelOrderRequest, db: AsyncSession = Depends(get_db)):
    """Cancel an open order."""
    svc = OrderService(req.exchange)
    try:
        return await svc.cancel_order(req.symbol, req.order_id, db)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/orders")
async def get_open_orders(symbol: Optional[str] = None, exchange: str = "binance"):
    """Get open orders."""
    svc = OrderService(exchange)
    return await svc.get_open_orders(symbol)


# ── Strategy Management ──

@router.get("/strategies")
async def list_strategies():
    """List all available trading strategies."""
    return {"strategies": strategy_engine.list_strategies()}


@router.post("/strategies/analyze")
async def analyze_strategy(symbol: str = "BTC/USDT"):
    """Run all strategies on a symbol and return signals."""
    signals = await strategy_engine.analyze_symbol(symbol)
    return {
        "symbol": symbol,
        "signals": [
            {
                "strategy": s.strategy_name,
                "side": s.side,
                "confidence": s.confidence,
                "reason": s.reason,
                "timestamp": s.timestamp.isoformat(),
            }
            for s in signals
        ],
    }


@router.post("/strategies/{name}/toggle")
async def toggle_strategy(name: str):
    """Enable or disable a strategy."""
    new_state = strategy_engine.toggle(name)
    if new_state is None:
        raise HTTPException(status_code=404, detail=f"Strategy '{name}' not found")
    return {"name": name, "enabled": new_state}


@router.get("/strategies/{name}")
async def get_strategy(name: str):
    """Get strategy details."""
    s = strategy_engine.get_strategy(name)
    if not s:
        raise HTTPException(status_code=404, detail=f"Strategy '{name}' not found")
    return {
        "name": s.name,
        "type": s.__class__.__name__,
        "exchange": s.exchange,
        "enabled": strategy_engine.enabled.get(name, False),
        "params": strategy_engine.params.get(name, {}).to_dict(),
    }


@router.put("/strategies/{name}/params")
async def update_strategy_params(name: str, params: dict):
    """Update strategy parameters."""
    result = strategy_engine.update_params(name, params)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Strategy '{name}' not found")
    return {"name": name, "params": result}


@router.post("/strategies/{name}/analyze")
async def analyze_single_strategy(name: str, symbol: str = "BTC/USDT"):
    """Run a single strategy on a symbol."""
    signal = await strategy_engine.analyze_symbol_single(symbol, name)
    if signal is None:
        return {"symbol": symbol, "strategy": name, "signal": None}
    return {
        "symbol": symbol,
        "strategy": name,
        "signal": {
            "side": signal.side,
            "confidence": signal.confidence,
            "reason": signal.reason,
            "timestamp": signal.timestamp.isoformat(),
        },
    }


@router.post("/strategies/scan")
async def scan_markets(symbols: list[str] = ["BTC/USDT", "ETH/USDT", "SOL/USDT"]):
    """Scan multiple symbols with all enabled strategies."""
    results = await strategy_engine.scan_markets(symbols)
    formatted = {}
    for symbol, signals in results.items():
        formatted[symbol] = [
            {
                "strategy": s.strategy_name,
                "side": s.side,
                "confidence": s.confidence,
                "reason": s.reason,
                "timestamp": s.timestamp.isoformat(),
            }
            for s in signals
        ]
    return {"results": formatted}


# ── Risk ──

@router.get("/risk/status")
async def get_risk_status():
    """Get current risk engine status."""
    return risk_engine.get_status()


# ── Paper Trading ──

@router.get("/paper/balance")
async def get_paper_balance():
    """Get paper trading virtual balance."""
    return await paper_trading.get_balance()


@router.get("/paper/positions")
async def get_paper_positions(db: AsyncSession = Depends(get_db)):
    """Get paper trading open positions."""
    positions = await paper_trading.get_positions(db)
    return [
        {
            "id": p.id,
            "symbol": p.symbol,
            "side": p.side.value,
            "quantity": p.quantity,
            "entry_price": p.entry_price,
            "current_price": p.current_price,
            "leverage": p.leverage,
            "margin": p.margin,
            "opened_at": p.opened_at.isoformat() if p.opened_at else None,
        }
        for p in positions
    ]


@router.post("/paper/reset")
async def reset_paper_trading(balance: float = 10000.0):
    """Reset paper trading balance."""
    await paper_trading.reset(balance)
    return {"status": "reset", "balance": balance}


# ── Auto-Trader (拉娜模式 24h 自动交易) ──

@router.get("/auto/status")
async def auto_trader_status():
    """Get auto-trader status."""
    return auto_trader.get_status()


@router.post("/auto/trade_log")
async def auto_trader_log(limit: int = 50):
    """Get recent auto-trader trades."""
    return {"trades": auto_trader.get_trade_log(limit)}


@router.post("/auto/start")
async def auto_trader_start(mode: str = "paper"):
    """Start auto-trader in paper or live mode."""
    if mode not in ("paper", "live"):
        return {"status": "error", "detail": "mode must be 'paper' or 'live'"}
    auto_trader.mode = mode
    auto_trader.start()
    return {"status": "started", "mode": mode}


@router.post("/auto/stop")
async def auto_trader_stop():
    """Stop auto-trader."""
    await auto_trader.stop()
    return {"status": "stopped"}


@router.post("/auto/config")
async def auto_trader_config(
    scan_interval: int = 300,
    min_confidence: float = 0.4,
    max_positions: int = 5,
    max_daily_loss: float = 1000.0,
    stop_loss_pct: float = 5.0,
    fixed_stop_loss_usd: float = 200.0,
):
    """Configure auto-trader parameters."""
    auto_trader.scan_interval_seconds = scan_interval
    auto_trader.min_confidence_to_trade = min_confidence
    auto_trader.max_open_positions = max_positions
    auto_trader.max_daily_loss_usd = max_daily_loss
    auto_trader.stop_loss_pct = stop_loss_pct / 100
    auto_trader.fixed_stop_loss_usd = fixed_stop_loss_usd
    return {"status": "configured", "config": auto_trader.get_status()}
