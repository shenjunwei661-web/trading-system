"""Auto-trader — 自动执行策略信号，管理持仓和风控.

模仿 拉娜 的交易模式:
  - 定时扫描策略信号
  - 强信号自动开仓
  - 固定止损管理
  - 周期性重新评估持仓
"""

import asyncio
import logging
from datetime import datetime
from typing import Optional, Callable
from sqlalchemy.ext.asyncio import AsyncSession

from core.strategy import strategy_engine, Signal
from core.paper_trading import paper_trading
from models.database import get_db
from models.models import Position

logger = logging.getLogger(__name__)


class AutoTrader:
    """Background auto-trading service.

    Modes:
      - paper: simulated trades (default, safe)
      - live: real orders via exchange API (opt-in only)
    """

    def __init__(self):
        self._running = False
        self._mode: str = "paper"  # "paper" or "live"
        self._task: Optional[asyncio.Task] = None
        self._stop_event = asyncio.Event()

        # ── 扫描参数 ──
        self.scan_interval_seconds = 300       # 5 min 扫描一次
        self.min_confidence_to_trade = 0.25    # 拉娜式低阈值
        self.stop_loss_pct = 0.05              # 5% 价格止损
        self.fixed_stop_loss_usd = 10.0        # 根据 $66 资本: 每单亏 ~10U

        # ── 风控 ──
        self.max_open_positions = 3            # $66 资本最多 3 个仓位
        self.max_daily_loss_usd = 20.0         # 每日最大亏损 ~30% 资本
        self.daily_loss: float = 0.0
        self.last_reset_date: Optional[str] = None

        # ── 状态 ──
        self.trade_log: list[dict] = []
        self.last_scan_time: Optional[datetime] = None
        self.on_signal_callback: Optional[Callable] = None

    @property
    def mode(self) -> str:
        return self._mode

    @mode.setter
    def mode(self, value: str):
        if value not in ("paper", "live"):
            raise ValueError("mode must be 'paper' or 'live'")
        self._mode = value

    @property
    def running(self) -> bool:
        return self._running

    def start(self):
        """Start the auto-trader background loop."""
        if self._running:
            logger.warning("AutoTrader already running")
            return
        self._running = True
        self._stop_event.clear()
        self._task = asyncio.create_task(self._run_loop())
        logger.info(f"AutoTrader started in {self._mode} mode")

    async def stop(self):
        """Stop the auto-trader background loop."""
        self._running = False
        self._stop_event.set()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        logger.info("AutoTrader stopped")

    async def _run_loop(self):
        """Main loop: scan strategies → execute signals → manage positions."""
        while self._running and not self._stop_event.is_set():
            try:
                await self._scan_and_execute()

                # Manage open positions (stop-loss, re-evaluation)
                await self._manage_positions()

                self.last_scan_time = datetime.utcnow()
            except Exception as e:
                logger.error(f"AutoTrader scan error: {e}")

            # Wait for next interval (check stop event every second)
            for _ in range(self.scan_interval_seconds):
                if self._stop_event.is_set():
                    return
                await asyncio.sleep(1)

    async def _scan_and_execute(self):
        """Scan all enabled strategies and execute strong signals."""
        # Reset daily loss counter if new day
        today = datetime.utcnow().strftime("%Y-%m-%d")
        if self.last_reset_date != today:
            self.daily_loss = 0.0
            self.last_reset_date = today

        # Check daily loss limit
        if self.daily_loss <= -self.max_daily_loss_usd:
            logger.warning(f"Daily loss limit reached ({self.daily_loss:.2f} USD), skipping scan")
            return

        # Get enabled strategies
        enabled = [s for s in strategy_engine.strategies.values()
                   if strategy_engine.enabled.get(s.name, False)]

        for strategy in enabled:
            try:
                # Run on Lana's watchlist for 拉娜 strategy, default list for others
                from core.lana_strategy import LANA_WATCHLIST
                symbols_to_scan = LANA_WATCHLIST if isinstance(strategy, type(
                    __import__("core.lana_strategy", fromlist=["LanaStrategy"]).LanaStrategy
                )) else ["BTC/USDT", "ETH/USDT", "SOL/USDT"]

                # HACK: check name instead for simplicity
                if "拉娜" in strategy.name or "固始" in strategy.name:
                    symbols_to_scan = ["BTC/USDT", "ETH/USDT", "SOL/USDT", "ORDI/USDT",
                                       "DOGE/USDT", "PEPE/USDT", "WIF/USDT",
                                       "BNB/USDT", "XRP/USDT", "ADA/USDT"]

                for symbol in symbols_to_scan:
                    signal = await strategy_engine.analyze_symbol_single(symbol, strategy.name)
                    if signal and signal.confidence >= self.min_confidence_to_trade:
                        await self._execute_signal(signal)
            except Exception:
                continue

    async def _execute_signal(self, signal: Signal):
        """Execute a trading signal — open position on paper or live."""
        symbol = signal.symbol
        side = signal.side
        confidence = signal.confidence

        if side not in ("long", "short"):
            return

        # Skip close_long / close_short signals here (handled in _manage_positions)
        if side.startswith("close_"):
            return

        # Check max positions
        if self._mode == "paper":
            pos_count = len([p for p in self.trade_log
                           if p.get("status") == "open"])
            if pos_count >= self.max_open_positions:
                return

        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "symbol": symbol,
            "side": side,
            "confidence": confidence,
            "reason": signal.reason,
            "strategy": signal.strategy_name,
            "status": "open",
            "mode": self._mode,
            "entry_price": 0,
            "quantity": 0,
        }

        if self._mode == "paper":
            # Get current price from market
            from services.market import MarketService
            market = MarketService()
            try:
                ticker = await market.get_ticker(symbol)
                price = float(ticker.get("last", 0))
                if price <= 0:
                    return

                # Calculate quantity based on fixed stop-loss
                # Formula: notional = fixed_stop_loss / stop_loss_pct
                # Example: 200 / 0.05 = 4000 notional, at 20x leverage = 200 margin
                stop_loss_pct = self.stop_loss_pct  # e.g. 0.05 = 5%
                max_notional = self.fixed_stop_loss_usd / stop_loss_pct
                qty = round(max_notional / price, 4)

                if qty <= 0:
                    return

                # Open paper position
                paper_position = await paper_trading.open_position(
                    symbol=symbol,
                    side=side,
                    quantity=qty,
                    entry_price=price,
                    leverage=20,  # 拉娜式 20x
                )

                if paper_position:
                    log_entry["entry_price"] = price
                    log_entry["quantity"] = qty
                    log_entry["paper_position_id"] = paper_position.id
                    logger.info(f"[AUTO] Paper {side} {symbol} @ {price} qty={qty} ({signal.reason})")

            except Exception as e:
                logger.error(f"[AUTO] Failed to execute {symbol}: {e}")
                log_entry["status"] = "failed"
                log_entry["error"] = str(e)

        self.trade_log.append(log_entry)

    async def _manage_positions(self):
        """Check open positions for stop-loss and re-evaluation."""
        # For paper mode, check positions from DB
        if self._mode == "paper":
            try:
                from models.database import async_session_factory
                async with async_session_factory() as db:
                    positions = await paper_trading.get_positions(db)
                    for pos in positions:
                        await self._check_position(pos, db)
            except Exception as e:
                logger.error(f"[AUTO] Position management error: {e}")

    async def _check_position(self, position: Position, db: AsyncSession):
        """Check a single position for stop-loss or re-evaluation trigger."""
        from services.market import MarketService
        market = MarketService()
        try:
            ticker = await market.get_ticker(position.symbol)
            current_price = float(ticker.get("last", 0))
            if current_price <= 0:
                return

            direction = 1 if position.side.value == "long" else -1
            change_pct = direction * (current_price - position.entry_price) / position.entry_price * 100

            # ── 固定止损 ──
            if change_pct <= -(self.stop_loss_pct * 100):
                await paper_trading.close_position(
                    position, current_price,
                    reason=f"auto_stop_loss ({change_pct:.1f}%)",
                    db=db,
                )
                self.daily_loss -= self.fixed_stop_loss_usd
                logger.info(f"[AUTO] Stop-loss closed {position.symbol} @ {current_price} ({change_pct:.1f}%)")
                self.trade_log.append({
                    "timestamp": datetime.utcnow().isoformat(),
                    "symbol": position.symbol,
                    "side": "close_" + position.side.value,
                    "confidence": 1.0,
                    "reason": f"止损: {change_pct:.1f}%",
                    "strategy": "auto_trader",
                    "status": "closed",
                    "mode": self._mode,
                    "pnl": change_pct,
                })
                return

            # ── 拉娜式重新评估: 如果涨幅大, 检查三层共振是否还在 ──
            if change_pct > 10:
                # 对 拉娜 策略做重新评估
                lana = strategy_engine.get_strategy("拉娜")
                if lana and hasattr(lana, "re_evaluate"):
                    eval_signal = await lana.re_evaluate(
                        position.symbol,
                        position.entry_price,
                        current_price,
                    )
                    if eval_signal and eval_signal.side == "close_long":
                        await paper_trading.close_position(
                            position, current_price,
                            reason=f"重新评估: 三层不再共振",
                            db=db,
                        )
                        logger.info(f"[AUTO] Re-evaluation closed {position.symbol} @ {current_price}")

        except Exception:
            pass

    def get_status(self) -> dict:
        return {
            "running": self._running,
            "mode": self._mode,
            "scan_interval_seconds": self.scan_interval_seconds,
            "min_confidence_to_trade": self.min_confidence_to_trade,
            "max_open_positions": self.max_open_positions,
            "max_daily_loss_usd": self.max_daily_loss_usd,
            "daily_loss": round(self.daily_loss, 2),
            "last_scan": self.last_scan_time.isoformat() if self.last_scan_time else None,
            "trades_count": len(self.trade_log),
            "open_trades": len([t for t in self.trade_log if t.get("status") == "open"]),
        }

    def get_trade_log(self, limit: int = 50) -> list[dict]:
        return self.trade_log[-limit:]


# Singleton
auto_trader = AutoTrader()
