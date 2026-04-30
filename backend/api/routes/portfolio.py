"""Portfolio API routes."""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from models.database import get_db
from services.portfolio import PortfolioService

router = APIRouter(tags=["portfolio"], prefix="/portfolio")


@router.get("/balance")
async def get_balance(exchange: str = "binance"):
    """Get account balance."""
    svc = PortfolioService(exchange)
    return await svc.get_balance()


@router.get("/positions")
async def get_positions(exchange: str = "binance"):
    """Get all open positions."""
    svc = PortfolioService(exchange)
    return await svc.get_positions()


@router.get("/history")
async def get_trade_history(
    symbol: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    exchange: str = "binance",
    db: AsyncSession = Depends(get_db),
):
    """Get trade history."""
    svc = PortfolioService(exchange)
    trades, total = await svc.get_trade_history(db, symbol, limit, offset)
    return {
        "items": [
            {
                "id": t.id,
                "exchange": t.exchange,
                "symbol": t.symbol,
                "side": t.side.value,
                "price": t.price,
                "quantity": t.quantity,
                "cost": t.cost,
                "fee": t.fee,
                "realized_pnl": t.realized_pnl,
                "trade_timestamp": t.trade_timestamp.isoformat() if t.trade_timestamp else None,
            }
            for t in trades
        ],
        "total": total,
        "page": offset // limit + 1 if limit > 0 else 1,
        "page_size": limit,
    }


@router.get("/summary")
async def get_portfolio_summary(exchange: str = "binance", db: AsyncSession = Depends(get_db)):
    """Get aggregated portfolio summary."""
    svc = PortfolioService(exchange)
    return await svc.get_portfolio_summary(db)


# ── Position Management ──

@router.post("/positions/{position_id}/stop-loss")
async def set_stop_loss(position_id: int, stop_price: float, exchange: str = "binance", db: AsyncSession = Depends(get_db)):
    """Set stop loss for a position."""
    svc = PortfolioService(exchange)
    position = await svc.set_stop_loss(position_id, stop_price, db)
    if not position:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Position not found")
    return {"status": "ok", "stop_loss": stop_price}


@router.post("/positions/{position_id}/take-profit")
async def set_take_profit(position_id: int, tp_price: float, exchange: str = "binance", db: AsyncSession = Depends(get_db)):
    """Set take profit for a position."""
    svc = PortfolioService(exchange)
    position = await svc.set_take_profit(position_id, tp_price, db)
    if not position:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Position not found")
    return {"status": "ok", "take_profit": tp_price}


# ── Existing system data ──

@router.get("/existing/positions")
async def get_existing_positions():
    """Get positions from the existing trading system."""
    from adapters import existing_strategy
    return existing_strategy.get_positions_from_file()


@router.get("/existing/trades")
async def get_existing_trades():
    """Get trade log from the existing system."""
    from adapters import existing_strategy
    return existing_strategy.get_trade_log()
