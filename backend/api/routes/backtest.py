"""Backtesting API routes."""

from fastapi import APIRouter, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import Depends

from models.database import get_db
from models.models import Backtest as BacktestModel
from schemas.schemas import BacktestRequest, BacktestResponse
from core.backtest import BacktestEngine

router = APIRouter(tags=["backtesting"], prefix="/backtest")


@router.post("/run")
async def run_backtest(
    req: BacktestRequest,
    db: AsyncSession = Depends(get_db),
):
    """Run a backtest simulation."""
    engine = BacktestEngine()
    result = await engine.run(
        symbol=req.symbol,
        timeframe=req.timeframe,
        start_time=req.start_time,
        end_time=req.end_time,
        initial_balance=req.initial_balance,
        strategy_name=req.params.get("strategy") if req.params else None,
        params=req.params,
    )

    if result.get("status") == "failed":
        raise HTTPException(status_code=400, detail=result.get("error", "Backtest failed"))

    # Save result to DB
    bt = BacktestModel(
        strategy_id=req.strategy_id,
        symbol=req.symbol,
        timeframe=req.timeframe,
        start_time=req.start_time,
        end_time=req.end_time,
        initial_balance=req.initial_balance,
        final_balance=result.get("final_balance"),
        total_return_pct=result.get("total_return_pct"),
        sharpe_ratio=result.get("sharpe_ratio"),
        max_drawdown_pct=result.get("max_drawdown_pct"),
        win_rate=result.get("win_rate"),
        total_trades=result.get("total_trades"),
        winning_trades=result.get("winning_trades"),
        losing_trades=result.get("losing_trades"),
        params=req.params,
        trades_json=result.get("trades", []),
        status="completed",
    )
    db.add(bt)
    await db.commit()
    await db.refresh(bt)

    return {
        "id": bt.id,
        "status": "completed",
        "symbol": req.symbol,
        "timeframe": req.timeframe,
        "initial_balance": req.initial_balance,
        "final_balance": result.get("final_balance"),
        "total_return_pct": result.get("total_return_pct"),
        "sharpe_ratio": result.get("sharpe_ratio"),
        "max_drawdown_pct": result.get("max_drawdown_pct"),
        "win_rate": result.get("win_rate"),
        "total_trades": result.get("total_trades"),
        "trades": result.get("trades", []),
    }


@router.get("/results")
async def get_backtest_results(limit: int = 20, db: AsyncSession = Depends(get_db)):
    """Get recent backtest results."""
    result = await db.execute(
        select(BacktestModel).order_by(BacktestModel.created_at.desc()).limit(limit)
    )
    backtests = result.scalars().all()
    return [
        {
            "id": b.id,
            "symbol": b.symbol,
            "timeframe": b.timeframe,
            "total_return_pct": b.total_return_pct,
            "sharpe_ratio": b.sharpe_ratio,
            "max_drawdown_pct": b.max_drawdown_pct,
            "win_rate": b.win_rate,
            "total_trades": b.total_trades,
            "initial_balance": b.initial_balance,
            "final_balance": b.final_balance,
            "created_at": b.created_at.isoformat() if b.created_at else None,
        }
        for b in backtests
    ]


@router.get("/results/{backtest_id}")
async def get_backtest_detail(backtest_id: int, db: AsyncSession = Depends(get_db)):
    """Get detailed backtest result with trade list."""
    result = await db.execute(
        select(BacktestModel).where(BacktestModel.id == backtest_id)
    )
    bt = result.scalar_one_or_none()
    if not bt:
        raise HTTPException(status_code=404, detail="Backtest not found")
    return {
        "id": bt.id,
        "symbol": bt.symbol,
        "timeframe": bt.timeframe,
        "start_time": bt.start_time.isoformat() if bt.start_time else None,
        "end_time": bt.end_time.isoformat() if bt.end_time else None,
        "initial_balance": bt.initial_balance,
        "final_balance": bt.final_balance,
        "total_return_pct": bt.total_return_pct,
        "sharpe_ratio": bt.sharpe_ratio,
        "max_drawdown_pct": bt.max_drawdown_pct,
        "win_rate": bt.win_rate,
        "total_trades": bt.total_trades,
        "winning_trades": bt.winning_trades,
        "losing_trades": bt.losing_trades,
        "params": bt.params,
        "trades": bt.trades_json or [],
        "created_at": bt.created_at.isoformat() if bt.created_at else None,
    }
