"""Pydantic schemas for API request/response validation."""

from datetime import datetime
from typing import Optional, Any
from pydantic import BaseModel, Field


# ── Auth ──

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    username: str
    password: str


class UserCreate(BaseModel):
    username: str
    password: str


class UserResponse(BaseModel):
    id: int
    username: str
    is_active: bool

    class Config:
        from_attributes = True


# ── Exchange ──

class ExchangeConfig(BaseModel):
    name: str = Field(..., description="binance, okx, bybit")
    api_key: str
    api_secret: str
    passphrase: Optional[str] = None
    is_testnet: bool = False


class ExchangeResponse(BaseModel):
    id: int
    name: str
    is_testnet: bool
    is_active: bool

    class Config:
        from_attributes = True


# ── Market ──

class Ticker(BaseModel):
    exchange: str
    symbol: str
    last: float
    bid: Optional[float] = None
    ask: Optional[float] = None
    high_24h: Optional[float] = None
    low_24h: Optional[float] = None
    volume_24h: Optional[float] = None
    change_24h_pct: Optional[float] = None
    funding_rate: Optional[float] = None
    open_interest: Optional[float] = None


class Kline(BaseModel):
    timestamp: int
    open: float
    high: float
    low: float
    close: float
    volume: float


class OrderBookLevel(BaseModel):
    price: float
    amount: float


class OrderBook(BaseModel):
    symbol: str
    bids: list[OrderBookLevel]
    asks: list[OrderBookLevel]


class FundingRate(BaseModel):
    exchange: str
    symbol: str
    funding_rate: float
    next_funding_time: Optional[datetime] = None


# ── Trading ──

class OrderRequest(BaseModel):
    exchange: str = "binance"
    symbol: str
    side: str = Field(..., pattern="^(long|short)$")
    order_type: str = Field(default="market", pattern="^(market|limit)$")
    quantity: float
    price: Optional[float] = None
    leverage: Optional[int] = None
    reduce_only: bool = False


class OrderResponse(BaseModel):
    id: Optional[int] = None
    exchange: str
    symbol: str
    order_id: str
    side: str
    order_type: str
    status: str
    price: Optional[float] = None
    avg_price: Optional[float] = None
    quantity: float
    filled_quantity: float
    cost: Optional[float] = None
    fee: Optional[float] = None
    created_at: datetime

    class Config:
        from_attributes = True


class CancelOrderRequest(BaseModel):
    exchange: str = "binance"
    symbol: str
    order_id: str


# ── Portfolio ──

class PositionResponse(BaseModel):
    id: Optional[int] = None
    exchange: str
    symbol: str
    side: str
    status: str
    quantity: float
    entry_price: float
    current_price: Optional[float] = None
    unrealized_pnl: Optional[float] = None
    realized_pnl: Optional[float] = None
    leverage: int
    margin: Optional[float] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    opened_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class BalanceResponse(BaseModel):
    exchange: str
    total_equity: float
    wallet_balance: float
    unrealized_pnl: float
    available_balance: float
    margin_used: float
    currency: str = "USDT"


class TradeHistoryItem(BaseModel):
    id: int
    exchange: str
    symbol: str
    side: str
    price: float
    quantity: float
    cost: float
    fee: Optional[float] = None
    realized_pnl: Optional[float] = None
    trade_timestamp: datetime

    class Config:
        from_attributes = True


class PortfolioSummary(BaseModel):
    total_equity: float
    total_unrealized_pnl: float
    total_realized_pnl: float
    total_margin: float
    open_positions_count: int
    daily_pnl: Optional[float] = None
    win_rate: Optional[float] = None


# ── Strategy / Backtest ──

class StrategyCreate(BaseModel):
    name: str
    description: Optional[str] = None
    strategy_type: str
    exchange: str = "binance"
    symbols: list[str]
    params: Optional[dict[str, Any]] = None
    is_paper_trading: bool = True


class StrategyResponse(BaseModel):
    id: int
    name: str
    strategy_type: str
    exchange: str
    symbols: Optional[list] = None
    is_active: bool
    is_paper_trading: bool
    created_at: datetime

    class Config:
        from_attributes = True


class BacktestRequest(BaseModel):
    strategy_id: Optional[int] = None
    symbol: str
    timeframe: str = "1h"
    start_time: datetime
    end_time: datetime
    initial_balance: float = 1000.0
    params: Optional[dict[str, Any]] = None


class BacktestResponse(BaseModel):
    id: int
    strategy_id: Optional[int] = None
    symbol: str
    timeframe: str
    status: str
    total_return_pct: Optional[float] = None
    sharpe_ratio: Optional[float] = None
    max_drawdown_pct: Optional[float] = None
    win_rate: Optional[float] = None
    total_trades: Optional[int] = None
    initial_balance: Optional[float] = None
    final_balance: Optional[float] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ── Alerts ──

class AlertCreate(BaseModel):
    alert_type: str = Field(..., pattern="^(price|funding|volume|open_interest|risk|system)$")
    exchange: str = "binance"
    symbol: Optional[str] = None
    condition: str = Field(..., pattern="^(above|below|cross|change_pct)$")
    value: float
    message: Optional[str] = None


class AlertResponse(BaseModel):
    id: int
    alert_type: str
    exchange: str
    symbol: Optional[str] = None
    condition: str
    value: float
    message: Optional[str] = None
    is_active: bool
    last_triggered_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ── Agents ──

class AgentReportResponse(BaseModel):
    id: int
    agent_name: str
    status: str
    summary: Optional[str] = None
    details: Optional[Any] = None
    run_duration_ms: Optional[int] = None
    error_message: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ── Generic Pagination ──

class PaginatedResponse(BaseModel):
    items: list[Any]
    total: int
    page: int
    page_size: int
