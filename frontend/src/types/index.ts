/* Trading system TypeScript type definitions */

export interface Ticker {
  exchange: string;
  symbol: string;
  last: number;
  bid?: number;
  ask?: number;
  high_24h?: number;
  low_24h?: number;
  volume_24h?: number;
  change_24h_pct?: number;
  funding_rate?: number;
  open_interest?: number;
}

export interface Kline {
  timestamp: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface OrderBookLevel {
  price: number;
  amount: number;
}

export interface OrderBook {
  symbol: string;
  bids: OrderBookLevel[];
  asks: OrderBookLevel[];
}

export interface Position {
  id?: number;
  exchange: string;
  symbol: string;
  side: 'long' | 'short';
  status: string;
  quantity: number;
  entry_price: number;
  current_price?: number;
  liquidation_price?: number;
  leverage: number;
  margin?: number;
  unrealized_pnl?: number;
  realized_pnl?: number;
  stop_loss?: number;
  take_profit?: number;
  opened_at?: string;
}

export interface Order {
  id?: number;
  exchange: string;
  symbol: string;
  order_id: string;
  side: string;
  order_type: string;
  status: string;
  price?: number;
  avg_price?: number;
  quantity: number;
  filled_quantity: number;
  cost?: number;
  fee?: number;
  created_at: string;
}

export interface Balance {
  exchange: string;
  total_equity: number;
  wallet_balance: number;
  unrealized_pnl: number;
  available_balance: number;
  margin_used: number;
  currency: string;
}

export interface TradeHistoryItem {
  id: number;
  exchange: string;
  symbol: string;
  side: string;
  price: number;
  quantity: number;
  cost: number;
  fee?: number;
  realized_pnl?: number;
  trade_timestamp: string;
}

export interface PortfolioSummary {
  total_equity: number;
  total_unrealized_pnl: number;
  total_margin: number;
  open_positions_count: number;
  daily_pnl?: number;
  win_rate?: number;
}

export interface StrategyInfo {
  name: string;
  type: string;
  exchange: string;
}

export interface Signal {
  strategy: string;
  side: string;
  confidence: number;
  reason: string;
  timestamp: string;
}

export interface BacktestResult {
  id: number;
  status: string;
  symbol: string;
  timeframe: string;
  initial_balance?: number;
  final_balance?: number;
  total_return_pct?: number;
  sharpe_ratio?: number;
  max_drawdown_pct?: number;
  win_rate?: number;
  total_trades?: number;
  trades?: any[];
  error?: string;
}

export interface Alert {
  id: number;
  alert_type: string;
  exchange: string;
  symbol?: string;
  condition: string;
  value: number;
  message?: string;
  is_active: boolean;
  last_triggered_at?: string;
  created_at: string;
}

export interface AgentReport {
  filename: string;
  content: string;
}

export interface RiskStatus {
  max_positions: number;
  max_leverage: number;
  max_risk_per_trade_pct: number;
  max_daily_loss_pct: number;
  consecutive_losses: number;
  cooldown_active: boolean;
}

export interface ExistingSystemStatus {
  active_positions: number;
  today_trades: number;
  today_pnl: number;
  total_trades_logged: number;
  total_signals: number;
  funding_snapshot_available: boolean;
}
