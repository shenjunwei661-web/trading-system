"""Risk engine — validates orders and monitors portfolio risk."""

from typing import Optional
from datetime import datetime, timedelta
from config import settings


class RiskCheck:
    """Result of a risk check."""

    def __init__(self, passed: bool, reason: str = ""):
        self.passed = passed
        self.reason = reason

    def __bool__(self):
        return self.passed


class RiskEngine:
    """
    Risk management engine.
    Validates orders, monitors exposure, enforces limits.
    """

    def __init__(self):
        self.max_positions = settings.MAX_POSITIONS
        self.max_leverage = 10
        self.max_risk_per_trade_pct = settings.RISK_PER_TRADE_PCT
        self.max_daily_loss_pct = 10.0
        self.max_concentration_pct = 40.0  # max % of portfolio in one symbol
        self.consecutive_loss_cooldown_hours = 4
        self.min_interval_between_trades_minutes = 5

        # Track recent trades for cooldown
        self._recent_trades: list[datetime] = []
        self._consecutive_losses = 0

    async def validate_order(
        self,
        symbol: str,
        side: str,
        quantity: float,
        leverage: int,
        position_value: float,
        account_equity: float,
        current_positions: list[dict],
    ) -> RiskCheck:
        """Validate an order against risk rules."""
        # Leverage check
        if leverage > self.max_leverage:
            return RiskCheck(False, f"Leverage {leverage}x exceeds max {self.max_leverage}x")

        # Position count check
        if len(current_positions) >= self.max_positions:
            return RiskCheck(False, f"Max positions ({self.max_positions}) reached")

        # Risk per trade check
        risk_amount = position_value / leverage
        risk_pct = (risk_amount / account_equity * 100) if account_equity > 0 else 0
        if risk_pct > self.max_risk_per_trade_pct:
            return RiskCheck(
                False,
                f"Risk per trade {risk_pct:.2f}% exceeds max {self.max_risk_per_trade_pct}%"
            )

        # Concentration check
        total_exposure = sum(
            abs(p.get("positionAmt", 0) * p.get("markPrice", 0))
            for p in current_positions
        )
        trade_exposure = quantity * position_value
        new_total = total_exposure + trade_exposure
        concentration_pct = (trade_exposure / account_equity * 100) if account_equity > 0 else 0
        if concentration_pct > self.max_concentration_pct:
            return RiskCheck(
                False,
                f"Concentration {concentration_pct:.2f}% exceeds max {self.max_concentration_pct}%"
            )

        # Cooldown check
        if self._consecutive_losses >= 3:
            last_trade_time = self._recent_trades[-1] if self._recent_trades else None
            if last_trade_time:
                hours_since = (datetime.utcnow() - last_trade_time).total_seconds() / 3600
                if hours_since < self.consecutive_loss_cooldown_hours:
                    return RiskCheck(
                        False,
                        f"Cooldown active: {hours_since:.1f}h since last loss "
                        f"(need {self.consecutive_loss_cooldown_hours}h)"
                    )

        return RiskCheck(True)

    async def check_daily_loss(self, daily_pnl: float, account_equity: float) -> RiskCheck:
        """Check if daily loss limit has been hit."""
        if account_equity <= 0:
            return RiskCheck(True)
        loss_pct = abs(daily_pnl) / account_equity * 100
        if daily_pnl < 0 and loss_pct >= self.max_daily_loss_pct:
            return RiskCheck(
                False,
                f"Daily loss {loss_pct:.2f}% exceeds max {self.max_daily_loss_pct}%"
            )
        return RiskCheck(True)

    def record_trade_result(self, won: bool):
        """Record trade outcome for cooldown tracking."""
        self._recent_trades.append(datetime.utcnow())
        if len(self._recent_trades) > 50:
            self._recent_trades = self._recent_trades[-50:]
        if not won:
            self._consecutive_losses += 1
        else:
            self._consecutive_losses = 0

    def get_status(self) -> dict:
        """Get current risk status summary."""
        return {
            "max_positions": self.max_positions,
            "max_leverage": self.max_leverage,
            "max_risk_per_trade_pct": self.max_risk_per_trade_pct,
            "max_daily_loss_pct": self.max_daily_loss_pct,
            "consecutive_losses": self._consecutive_losses,
            "cooldown_active": self._consecutive_losses >= 3,
        }


# Singleton
risk_engine = RiskEngine()
