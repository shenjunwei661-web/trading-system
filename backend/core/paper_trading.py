"""Paper trading engine — simulates trading with virtual balance."""

from datetime import datetime
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from models.models import Position, PositionStatus, PositionSide, Order, OrderStatus, OrderSide, OrderType, Trade


class PaperTradingService:
    """
    Paper trading service that maintains a virtual balance
    and simulates trade execution.
    """

    def __init__(self):
        self._virtual_balance: float = 10000.0
        self._initial_balance: float = 10000.0
        self._trades_count = 0

    async def get_balance(self) -> dict:
        return {
            "exchange": "paper",
            "total_equity": self._virtual_balance,
            "wallet_balance": self._virtual_balance,
            "unrealized_pnl": 0,
            "available_balance": self._virtual_balance,
            "margin_used": 0,
            "currency": "USDT",
        }

    async def open_position(
        self,
        symbol: str,
        side: str,
        quantity: float,
        entry_price: float,
        leverage: int = 1,
        db: Optional[AsyncSession] = None,
    ) -> Optional[Position]:
        """Open a paper position."""
        margin = (quantity * entry_price) / leverage

        if margin > self._virtual_balance:
            return None

        self._virtual_balance -= margin

        if db:
            position = Position(
                exchange="paper",
                symbol=symbol,
                side=PositionSide(side),
                status=PositionStatus.OPEN,
                quantity=quantity,
                entry_price=entry_price,
                current_price=entry_price,
                leverage=leverage,
                margin=margin,
                opened_at=datetime.utcnow(),
            )
            db.add(position)
            await db.commit()
            await db.refresh(position)
            return position
        return None

    async def close_position(
        self,
        position: Position,
        exit_price: float,
        reason: str = "manual",
        db: Optional[AsyncSession] = None,
    ) -> Optional[Position]:
        """Close a paper position and calculate PnL."""
        direction = 1 if position.side.value == "long" else -1
        pnl = direction * (exit_price - position.entry_price) * position.quantity
        pnl_pct = direction * (exit_price - position.entry_price) / position.entry_price * 100

        # Return margin + profit
        self._virtual_balance += position.margin + pnl

        if db:
            position.status = PositionStatus.CLOSED
            position.current_price = exit_price
            position.realized_pnl = pnl
            position.closed_at = datetime.utcnow()
            position.close_reason = reason
            await db.commit()
            await db.refresh(position)

        return position

    async def get_positions(self, db: AsyncSession) -> list[Position]:
        result = await db.execute(
            select(Position).where(
                Position.exchange == "paper",
                Position.status == PositionStatus.OPEN,
            )
        )
        return result.scalars().all()

    async def reset(self, new_balance: float = 10000.0):
        self._virtual_balance = new_balance
        self._initial_balance = new_balance

    @property
    def pnl(self) -> float:
        return self._virtual_balance - self._initial_balance

    @property
    def return_pct(self) -> float:
        if self._initial_balance <= 0:
            return 0
        return ((self._virtual_balance - self._initial_balance) / self._initial_balance) * 100


# Singleton
paper_trading = PaperTradingService()
