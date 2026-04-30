"""SQLAlchemy ORM models for the trading system."""

import enum
from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Text, Enum, JSON, ForeignKey, DECIMAL
)
from sqlalchemy.orm import relationship
from models.database import Base


class OrderSide(str, enum.Enum):
    LONG = "long"
    SHORT = "short"


class OrderType(str, enum.Enum):
    MARKET = "market"
    LIMIT = "limit"
    STOP = "stop"
    STOP_LIMIT = "stop_limit"


class OrderStatus(str, enum.Enum):
    PENDING = "pending"
    OPEN = "open"
    FILLED = "filled"
    PARTIALLY_FILLED = "partially_filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"
    EXPIRED = "expired"


class PositionSide(str, enum.Enum):
    LONG = "long"
    SHORT = "short"


class PositionStatus(str, enum.Enum):
    OPEN = "open"
    CLOSED = "closed"
    LIQUIDATED = "liquidated"


class AlertType(str, enum.Enum):
    PRICE = "price"
    FUNDING = "funding"
    VOLUME = "volume"
    OI = "open_interest"
    RISK = "risk"
    SYSTEM = "system"


class AgentStatus(str, enum.Enum):
    RUNNING = "running"
    IDLE = "idle"
    ERROR = "error"
    STOPPED = "stopped"


# ----------------------------------------------------------------
# User / Auth
# ----------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    hashed_password = Column(String(256), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    exchanges = relationship("Exchange", back_populates="user", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="user", cascade="all, delete-orphan")


# ----------------------------------------------------------------
# Exchanges
# ----------------------------------------------------------------

class Exchange(Base):
    __tablename__ = "exchanges"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String(32), nullable=False)  # binance, okx, bybit
    api_key_encrypted = Column(Text, nullable=False)
    api_secret_encrypted = Column(Text, nullable=False)
    passphrase_encrypted = Column(Text, nullable=True)  # for OKX
    is_testnet = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="exchanges")


# ----------------------------------------------------------------
# Symbols / Markets
# ----------------------------------------------------------------

class Symbol(Base):
    __tablename__ = "symbols"

    id = Column(Integer, primary_key=True, autoincrement=True)
    exchange = Column(String(32), nullable=False)
    symbol = Column(String(32), nullable=False, index=True)  # BTC/USDT
    base_asset = Column(String(16), nullable=False)
    quote_asset = Column(String(16), nullable=False)
    contract_type = Column(String(16), default="swap")  # spot, swap, future
    active = Column(Boolean, default=True)
    min_qty = Column(Float, default=0.0)
    tick_size = Column(Float, default=0.0)
    step_size = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)


# ----------------------------------------------------------------
# Positions
# ----------------------------------------------------------------

class Position(Base):
    __tablename__ = "positions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    exchange = Column(String(32), nullable=False)
    symbol = Column(String(32), nullable=False, index=True)
    side = Column(Enum(PositionSide), nullable=False)
    status = Column(Enum(PositionStatus), default=PositionStatus.OPEN)
    quantity = Column(Float, nullable=False)
    entry_price = Column(Float, nullable=False)
    current_price = Column(Float, nullable=True)
    liquidation_price = Column(Float, nullable=True)
    leverage = Column(Integer, default=1)
    margin = Column(Float, nullable=True)
    unrealized_pnl = Column(Float, nullable=True)
    realized_pnl = Column(Float, nullable=True)
    stop_loss = Column(Float, nullable=True)
    take_profit = Column(Float, nullable=True)
    trailing_stop_activated = Column(Boolean, default=False)
    trailing_stop_pct = Column(Float, nullable=True)
    opened_at = Column(DateTime, default=datetime.utcnow)
    closed_at = Column(DateTime, nullable=True)
    close_reason = Column(String(64), nullable=True)  # stop_loss, take_profit, manual, liquidation

    orders = relationship("Order", back_populates="position", cascade="all, delete-orphan")


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    position_id = Column(Integer, ForeignKey("positions.id"), nullable=True)
    exchange = Column(String(32), nullable=False)
    symbol = Column(String(32), nullable=False, index=True)
    order_id = Column(String(64), nullable=False)  # exchange order ID
    client_order_id = Column(String(64), nullable=True)
    side = Column(Enum(OrderSide), nullable=False)
    order_type = Column(Enum(OrderType), nullable=False)
    status = Column(Enum(OrderStatus), default=OrderStatus.PENDING)
    price = Column(Float, nullable=True)
    avg_price = Column(Float, nullable=True)
    quantity = Column(Float, nullable=False)
    filled_quantity = Column(Float, default=0.0)
    cost = Column(Float, nullable=True)
    fee = Column(Float, nullable=True)
    fee_asset = Column(String(16), nullable=True)
    reduce_only = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    position = relationship("Position", back_populates="orders")


class Trade(Base):
    """Individual fills / trade records."""
    __tablename__ = "trades"

    id = Column(Integer, primary_key=True, autoincrement=True)
    exchange = Column(String(32), nullable=False)
    symbol = Column(String(32), nullable=False, index=True)
    order_id = Column(String(64), nullable=True)
    side = Column(Enum(OrderSide), nullable=False)
    price = Column(Float, nullable=False)
    quantity = Column(Float, nullable=False)
    cost = Column(Float, nullable=False)
    fee = Column(Float, nullable=True)
    fee_asset = Column(String(16), nullable=True)
    realized_pnl = Column(Float, nullable=True)
    trade_timestamp = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


# ----------------------------------------------------------------
# Strategies
# ----------------------------------------------------------------

class Strategy(Base):
    __tablename__ = "strategies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(64), nullable=False)
    description = Column(Text, nullable=True)
    strategy_type = Column(String(64), nullable=False)  # funding_reversal, btc_dip, grid, custom
    exchange = Column(String(32), nullable=False)
    symbols = Column(JSON, nullable=True)  # list of trading pairs
    params = Column(JSON, nullable=True)  # strategy-specific parameters
    is_active = Column(Boolean, default=False)
    is_paper_trading = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    backtests = relationship("Backtest", back_populates="strategy", cascade="all, delete-orphan")


# ----------------------------------------------------------------
# Backtests
# ----------------------------------------------------------------

class Backtest(Base):
    __tablename__ = "backtests"

    id = Column(Integer, primary_key=True, autoincrement=True)
    strategy_id = Column(Integer, ForeignKey("strategies.id"), nullable=True)
    symbol = Column(String(32), nullable=False)
    timeframe = Column(String(8), default="1h")
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)
    initial_balance = Column(Float, default=1000.0)
    final_balance = Column(Float, nullable=True)
    total_return_pct = Column(Float, nullable=True)
    sharpe_ratio = Column(Float, nullable=True)
    max_drawdown_pct = Column(Float, nullable=True)
    win_rate = Column(Float, nullable=True)
    total_trades = Column(Integer, nullable=True)
    winning_trades = Column(Integer, nullable=True)
    losing_trades = Column(Integer, nullable=True)
    params = Column(JSON, nullable=True)  # parameters used for this run
    trades_json = Column(JSON, nullable=True)  # detailed trade list
    status = Column(String(16), default="pending")  # pending, running, completed, failed
    created_at = Column(DateTime, default=datetime.utcnow)

    strategy = relationship("Strategy", back_populates="backtests")


# ----------------------------------------------------------------
# Alerts
# ----------------------------------------------------------------

class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    alert_type = Column(Enum(AlertType), nullable=False)
    exchange = Column(String(32), default="binance")
    symbol = Column(String(32), nullable=True)
    condition = Column(String(16), nullable=False)  # above, below, cross, change_pct
    value = Column(Float, nullable=False)
    message = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)
    last_triggered_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="alerts")


# ----------------------------------------------------------------
# Agent Corps Reports
# ----------------------------------------------------------------

class AgentReport(Base):
    __tablename__ = "agent_reports"

    id = Column(Integer, primary_key=True, autoincrement=True)
    agent_name = Column(String(64), nullable=False, index=True)
    status = Column(Enum(AgentStatus), nullable=False)
    summary = Column(Text, nullable=True)
    details = Column(JSON, nullable=True)
    run_duration_ms = Column(Integer, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
