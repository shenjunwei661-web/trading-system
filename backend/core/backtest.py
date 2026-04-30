"""Backtesting engine — simulates trading on historical data."""

from datetime import datetime
from typing import Optional, Any
import math

from core.exchange import ExchangeGateway
from core.strategy import StrategyEngine, Signal
from models.models import Backtest


class BacktestTrade:
    """Simulated trade in a backtest."""

    def __init__(
        self, symbol: str, side: str, entry_price: float, quantity: float,
        entry_time: datetime, reason: str = "",
    ):
        self.symbol = symbol
        self.side = side
        self.entry_price = entry_price
        self.quantity = quantity
        self.entry_time = entry_time
        self.reason = reason
        self.exit_price: Optional[float] = None
        self.exit_time: Optional[datetime] = None
        self.pnl: Optional[float] = None
        self.pnl_pct: Optional[float] = None
        self.closed = False

    def close(self, exit_price: float, exit_time: datetime):
        self.exit_price = exit_price
        self.exit_time = exit_time
        direction = 1 if self.side == "long" else -1
        self.pnl = direction * (exit_price - self.entry_price) * self.quantity
        self.pnl_pct = direction * (exit_price - self.entry_price) / self.entry_price * 100
        self.closed = True

    @property
    def is_winning(self) -> bool:
        return self.pnl is not None and self.pnl > 0

    def to_dict(self) -> dict:
        return {
            "symbol": self.symbol,
            "side": self.side,
            "entry_price": self.entry_price,
            "exit_price": self.exit_price,
            "entry_time": self.entry_time.isoformat() if self.entry_time else None,
            "exit_time": self.exit_time.isoformat() if self.exit_time else None,
            "quantity": self.quantity,
            "pnl": self.pnl,
            "pnl_pct": self.pnl_pct,
            "reason": self.reason,
            "closed": self.closed,
            "is_winning": self.is_winning,
        }


class BacktestEngine:
    """
    Backtesting engine that replays historical OHLCV data and
    executes strategies to produce simulated trades.
    """

    def __init__(self):
        self.strategy_engine = strategy_engine

    async def run(
        self,
        symbol: str,
        timeframe: str,
        start_time: datetime,
        end_time: datetime,
        initial_balance: float = 1000.0,
        strategy_name: Optional[str] = None,
        params: Optional[dict] = None,
    ) -> dict:
        """
        Run a backtest for a symbol over a date range.

        Returns performance metrics and trade list.
        """
        # Fetch historical data
        all_klines = await ExchangeGateway.fetch_ohlcv(
            symbol, timeframe, limit=1000, exchange_name="binance"
        )

        if not all_klines:
            return {"error": "No historical data returned", "status": "failed"}

        # Filter by date range
        klines = []
        for k in all_klines:
            ts = datetime.fromtimestamp(k[0] / 1000)
            if start_time <= ts <= end_time:
                klines.append({
                    "timestamp": k[0],
                    "open": k[1],
                    "high": k[2],
                    "low": k[3],
                    "close": k[4],
                    "volume": k[5],
                })

        if len(klines) < 20:
            return {"error": f"Not enough data: {len(klines)} candles", "status": "failed"}

        # Walk through candles and generate signals
        balance = initial_balance
        trades: list[BacktestTrade] = []
        active_trade: Optional[BacktestTrade] = None
        fees_paid = 0.0

        # Simple strategy: buy at close when price is lower than N-period MA
        period = 14
        for i in range(period, len(klines)):
            candle = klines[i]
            current_price = candle["close"]
            current_time = datetime.fromtimestamp(candle["timestamp"] / 1000)

            # Calculate simple moving average
            ma = sum(k["close"] for k in klines[i - period:i]) / period

            # Determine trade signal
            signal: Optional[Signal] = None

            if active_trade is None:
                # Check for entry
                if current_price < ma * 0.98:  # 2% below MA → buy
                    quantity = (balance * 0.95) / current_price  # Use 95% of balance
                    active_trade = BacktestTrade(
                        symbol=symbol, side="long", entry_price=current_price,
                        quantity=quantity, entry_time=current_time,
                        reason=f"Price {current_price:.2f} below MA {ma:.2f}",
                    )
            else:
                # Check for exit (take profit / stop loss)
                entry = active_trade.entry_price
                pnl_pct = (current_price - entry) / entry * 100

                if pnl_pct >= 3.0:  # Take profit at 3%
                    active_trade.close(current_price, current_time)
                    trade = active_trade
                    balance += trade.pnl or 0
                    fees_paid += trade.quantity * current_price * 0.0004  # 0.04% fee
                    trades.append(trade)
                    active_trade = None
                elif pnl_pct <= -4.0:  # Stop loss at 4%
                    active_trade.close(current_price, current_time)
                    trade = active_trade
                    balance += trade.pnl or 0
                    fees_paid += trade.quantity * current_price * 0.0004
                    trades.append(trade)
                    active_trade = None

        # Close any remaining active trade at last price
        if active_trade:
            active_trade.close(klines[-1]["close"], datetime.fromtimestamp(klines[-1]["timestamp"] / 1000))
            trade = active_trade
            balance += trade.pnl or 0
            trades.append(trade)
            active_trade = None

        # Calculate performance metrics
        total_return = ((balance - initial_balance) / initial_balance) * 100
        winning = [t for t in trades if t.is_winning]
        losing = [t for t in trades if not t.is_winning]
        win_rate = (len(winning) / len(trades) * 100) if trades else 0

        # Calculate max drawdown
        peak = initial_balance
        max_dd = 0.0
        running_balance = initial_balance
        for t in trades:
            running_balance += (t.pnl or 0)
            if running_balance > peak:
                peak = running_balance
            dd = (peak - running_balance) / peak * 100
            max_dd = max(max_dd, dd)

        # Calculate Sharpe ratio (simplified)
        returns = [t.pnl_pct or 0 for t in trades]
        avg_return = sum(returns) / len(returns) if returns else 0
        std_return = math.sqrt(sum((r - avg_return) ** 2 for r in returns) / len(returns)) if len(returns) > 1 else 1
        sharpe = (avg_return / std_return * math.sqrt(365)) if std_return > 0 else 0

        return {
            "status": "completed",
            "symbol": symbol,
            "timeframe": timeframe,
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat(),
            "initial_balance": initial_balance,
            "final_balance": round(balance, 2),
            "total_return_pct": round(total_return, 2),
            "sharpe_ratio": round(sharpe, 2),
            "max_drawdown_pct": round(max_dd, 2),
            "win_rate": round(win_rate, 2),
            "total_trades": len(trades),
            "winning_trades": len(winning),
            "losing_trades": len(losing),
            "total_fees": round(fees_paid, 4),
            "trades": [t.to_dict() for t in trades],
        }


# Import at bottom to avoid circular imports
from core.strategy import strategy_engine
