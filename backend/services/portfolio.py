"""Portfolio and position management service."""

from typing import Optional
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_

from core.exchange import ExchangeGateway
from models.models import Position, PositionStatus, Trade, Order, OrderSide


class PortfolioService:
    """Service for portfolio tracking and position management."""

    def __init__(self, exchange_name: str = "binance"):
        self.exchange_name = exchange_name

    async def get_balance(self) -> dict:
        """Get account balance from exchange."""
        try:
            bal = await ExchangeGateway.fetch_balance(self.exchange_name)
        except Exception:
            return {
                "exchange": self.exchange_name,
                "total_equity": 0,
                "wallet_balance": 0,
                "unrealized_pnl": 0,
                "available_balance": 0,
                "margin_used": 0,
                "currency": "USDT",
            }
        total = bal.get("total", {})
        free = bal.get("free", {})
        used = bal.get("used", {})

        usdt_total = total.get("USDT", 0)
        usdt_free = free.get("USDT", 0)
        usdt_used = used.get("USDT", 0)

        return {
            "exchange": self.exchange_name,
            "total_equity": float(usdt_total),
            "wallet_balance": float(usdt_total),
            "unrealized_pnl": float(bal.get("info", {}).get("unrealizedProfit", 0)),
            "available_balance": float(usdt_free),
            "margin_used": float(usdt_used),
            "currency": "USDT",
        }

    async def get_positions(self) -> list[dict]:
        """Get all open positions from exchange (with file fallback)."""
        try:
            positions = await ExchangeGateway.fetch_positions(exchange_name=self.exchange_name)
            result = []
            for p in positions:
                size = float(p.get("contracts", 0) or p.get("size", 0) or 0)
                if abs(size) < 0.0001:
                    continue
                side = "long" if size > 0 else "short"
                result.append({
                    "exchange": self.exchange_name,
                    "symbol": p.get("symbol"),
                    "side": side,
                    "quantity": abs(size),
                    "entry_price": float(p.get("entryPrice", 0) or 0),
                    "current_price": float(p.get("markPrice", 0) or 0),
                    "liquidation_price": float(p.get("liquidationPrice", 0) or 0),
                    "leverage": int(p.get("leverage", 1) or 1),
                    "margin": float(p.get("initialMargin", 0) or 0),
                    "unrealized_pnl": float(p.get("unrealizedPnl", 0) or 0),
                    "realized_pnl": float(p.get("realizedPnl", 0) or 0),
                })
            return result
        except Exception:
            # Fall back to file-based positions from existing system
            return self._get_file_positions()

    def _get_file_positions(self) -> list[dict]:
        """Read positions from the existing system's positions.json."""
        from adapters.existing_strategy import get_positions_from_file
        return get_positions_from_file()

    async def get_trade_history(
        self, db: AsyncSession, symbol: Optional[str] = None,
        limit: int = 50, offset: int = 0,
    ) -> tuple[list[Trade], int]:
        """Get trade history from database."""
        query = select(Trade).where(Trade.exchange == self.exchange_name)
        count_query = select(func.count(Trade.id)).where(Trade.exchange == self.exchange_name)

        if symbol:
            query = query.where(Trade.symbol == symbol)
            count_query = count_query.where(Trade.symbol == symbol)

        query = query.order_by(Trade.trade_timestamp.desc()).offset(offset).limit(limit)

        result = await db.execute(query)
        trades = result.scalars().all()

        count_result = await db.execute(count_query)
        total = count_result.scalar()

        return trades, total

    async def get_portfolio_summary(self, db: AsyncSession) -> dict:
        """Get aggregated portfolio summary."""
        # Get exchange balance
        balance = await self.get_balance()

        # Get open positions count from db
        result = await db.execute(
            select(func.count(Position.id)).where(
                Position.status == PositionStatus.OPEN,
                Position.exchange == self.exchange_name,
            )
        )
        open_count = result.scalar() or 0

        # Get win rate from trades
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        result = await db.execute(
            select(func.count(Trade.id)).where(
                Trade.exchange == self.exchange_name,
                Trade.realized_pnl > 0,
                Trade.trade_timestamp >= today_start,
            )
        )
        winning_trades = result.scalar() or 0

        result = await db.execute(
            select(func.count(Trade.id)).where(
                Trade.exchange == self.exchange_name,
                Trade.realized_pnl < 0,
                Trade.trade_timestamp >= today_start,
            )
        )
        losing_trades = result.scalar() or 0

        # Daily PnL
        result = await db.execute(
            select(func.coalesce(func.sum(Trade.realized_pnl), 0)).where(
                Trade.exchange == self.exchange_name,
                Trade.trade_timestamp >= today_start,
            )
        )
        daily_pnl = float(result.scalar() or 0)
        total_trades = winning_trades + losing_trades
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0

        return {
            "total_equity": balance["total_equity"],
            "total_unrealized_pnl": balance["unrealized_pnl"],
            "total_margin": balance["margin_used"],
            "open_positions_count": open_count,
            "daily_pnl": daily_pnl,
            "win_rate": round(win_rate, 2),
        }

    async def set_stop_loss(self, position_id: int, stop_price: float, db: AsyncSession) -> Optional[Position]:
        """Set stop loss for a position."""
        result = await db.execute(
            select(Position).where(Position.id == position_id, Position.status == PositionStatus.OPEN)
        )
        position = result.scalar_one_or_none()
        if position:
            position.stop_loss = stop_price
            await db.commit()
            await db.refresh(position)
        return position

    async def set_take_profit(self, position_id: int, tp_price: float, db: AsyncSession) -> Optional[Position]:
        """Set take profit for a position."""
        result = await db.execute(
            select(Position).where(Position.id == position_id, Position.status == PositionStatus.OPEN)
        )
        position = result.scalar_one_or_none()
        if position:
            position.take_profit = tp_price
            await db.commit()
            await db.refresh(position)
        return position
