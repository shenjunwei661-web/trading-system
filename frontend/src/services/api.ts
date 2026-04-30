/* REST API client */

const API_BASE = '/api/v1';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const token = localStorage.getItem('token');
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options?.headers as Record<string, string>),
  };
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `HTTP ${res.status}`);
  }
  return res.json();
}

// ── Auth ──

export const auth = {
  login: (username: string, password: string) =>
    request<{ access_token: string; token_type: string }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  register: (username: string, password: string) =>
    request<any>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
};

// ── Market ──

export const market = {
  getTicker: (symbol = 'BTC/USDT', exchange = 'binance') =>
    request<any>(`/market/ticker?symbol=${encodeURIComponent(symbol)}&exchange=${exchange}`),
  getTickers: (exchange = 'binance') =>
    request<any[]>(`/market/tickers?exchange=${exchange}`),
  getKlines: (symbol = 'BTC/USDT', timeframe = '1h', limit = 100, exchange = 'binance') =>
    request<any[]>(`/market/klines?symbol=${encodeURIComponent(symbol)}&timeframe=${timeframe}&limit=${limit}&exchange=${exchange}`),
  getDepth: (symbol = 'BTC/USDT', limit = 50, exchange = 'binance') =>
    request<any>(`/market/depth?symbol=${encodeURIComponent(symbol)}&limit=${limit}&exchange=${exchange}`),
  getFundingRates: (exchange = 'binance') =>
    request<any[]>(`/market/funding?exchange=${exchange}`),
  getFundingRate: (symbol: string, exchange = 'binance') =>
    request<any>(`/market/funding/${encodeURIComponent(symbol)}?exchange=${exchange}`),
  getExistingStatus: () =>
    request<any>('/market/existing/status'),
  getExistingSignals: () =>
    request<any[]>('/market/existing/signals'),
};

// ── Trading ──

export const trading = {
  placeOrder: (order: {
    exchange: string; symbol: string; side: string;
    order_type: string; quantity: number; price?: number; leverage?: number; reduce_only?: boolean;
  }) =>
    request<any>('/trading/order', { method: 'POST', body: JSON.stringify(order) }),
  cancelOrder: (exchange: string, symbol: string, order_id: string) =>
    request<any>('/trading/order', {
      method: 'DELETE',
      body: JSON.stringify({ exchange, symbol, order_id }),
    }),
  getStrategies: () =>
    request<any[]>('/trading/strategies'),
  getStrategy: (name: string) =>
    request<any>(`/trading/strategies/${encodeURIComponent(name)}`),
  toggleStrategy: (name: string) =>
    request<any>(`/trading/strategies/${encodeURIComponent(name)}/toggle`, { method: 'POST' }),
  updateStrategyParams: (name: string, params: any) =>
    request<any>(`/trading/strategies/${encodeURIComponent(name)}/params`, {
      method: 'PUT', body: JSON.stringify(params),
    }),
  analyzeStrategy: (symbol: string) =>
    request<any>(`/trading/strategies/analyze?symbol=${encodeURIComponent(symbol)}`),
  analyzeSingleStrategy: (name: string, symbol: string) =>
    request<any>(`/trading/strategies/${encodeURIComponent(name)}/analyze?symbol=${encodeURIComponent(symbol)}`, { method: 'POST' }),
  scanMarkets: (symbols: string[]) =>
    request<any>('/trading/strategies/scan', {
      method: 'POST', body: JSON.stringify(symbols),
    }),
  getRiskStatus: () =>
    request<any>('/trading/risk/status'),
  getPaperBalance: () =>
    request<any>('/trading/paper/balance'),
  getPaperPositions: () =>
    request<any[]>('/trading/paper/positions'),
  resetPaper: (balance = 10000) =>
    request<any>(`/trading/paper/reset?balance=${balance}`, { method: 'POST' }),
  getAutoStatus: () =>
    request<any>('/trading/auto/status'),
};

// ── Portfolio ──

export const portfolio = {
  getBalance: (exchange = 'binance') =>
    request<any>(`/portfolio/balance?exchange=${exchange}`),
  getPositions: (exchange = 'binance') =>
    request<any[]>(`/portfolio/positions?exchange=${exchange}`),
  getHistory: (symbol?: string, limit = 50, offset = 0, exchange = 'binance') =>
    request<any>(`/portfolio/history?limit=${limit}&offset=${offset}&exchange=${exchange}${symbol ? `&symbol=${encodeURIComponent(symbol)}` : ''}`),
  getSummary: (exchange = 'binance') =>
    request<any>(`/portfolio/summary?exchange=${exchange}`),
  setStopLoss: (positionId: number, stopPrice: number, exchange = 'binance') =>
    request<any>(`/portfolio/positions/${positionId}/stop-loss?stop_price=${stopPrice}&exchange=${exchange}`, { method: 'POST' }),
  setTakeProfit: (positionId: number, tpPrice: number, exchange = 'binance') =>
    request<any>(`/portfolio/positions/${positionId}/take-profit?tp_price=${tpPrice}&exchange=${exchange}`, { method: 'POST' }),
  getExistingPositions: () =>
    request<any[]>('/portfolio/existing/positions'),
  getExistingTrades: () =>
    request<any[]>('/portfolio/existing/trades'),
};

// ── Backtest ──

export const backtest = {
  run: (req: {
    symbol: string; timeframe: string; start_time: string;
    end_time: string; initial_balance?: number; params?: any;
  }) =>
    request<any>('/backtest/run', { method: 'POST', body: JSON.stringify(req) }),
  getResults: (limit = 20) =>
    request<any[]>(`/backtest/results?limit=${limit}`),
  getDetail: (id: number) =>
    request<any>(`/backtest/results/${id}`),
};

// ── Exchanges ──

export const exchanges = {
  list: () =>
    request<any[]>('/exchanges/'),
  add: (name: string, apiKey: string, apiSecret: string, passphrase?: string, isTestnet?: boolean) => {
    const params = new URLSearchParams({ name, api_key: apiKey, api_secret: apiSecret });
    if (passphrase) params.set('passphrase', passphrase);
    if (isTestnet) params.set('is_testnet', 'true');
    return request<any>(`/exchanges/?${params.toString()}`, { method: 'POST' });
  },
  remove: (id: number) =>
    request<any>(`/exchanges/${id}`, { method: 'DELETE' }),
  test: (id: number) =>
    request<any>(`/exchanges/${id}/test`, { method: 'POST' }),
};

// ── Alerts ──

export const alerts = {
  create: (alert: {
    alert_type: string; exchange: string; symbol?: string;
    condition: string; value: number; message?: string;
  }) =>
    request<any>('/alerts/', { method: 'POST', body: JSON.stringify(alert) }),
  list: (activeOnly = false) =>
    request<any[]>(`/alerts/?active_only=${activeOnly}`),
  toggle: (id: number) =>
    request<any>(`/alerts/${id}/toggle`, { method: 'POST' }),
  delete: (id: number) =>
    request<any>(`/alerts/${id}`, { method: 'DELETE' }),
};

// ── Intelligence ──

export const intelligence = {
  getStatus: () =>
    request<any>('/intelligence/status'),
  getSymbols: () =>
    request<any>('/intelligence/symbols'),
  collectAll: () =>
    request<any>('/intelligence/collect', { method: 'POST' }),
  getSignals: (minConfidence = 'low') =>
    request<any>(`/intelligence/signals?min_confidence=${minConfidence}`),
  getScores: () =>
    request<any>('/intelligence/scores'),
  getSocialAccounts: () =>
    request<any>('/intelligence/social/accounts'),
  updateSocialAccounts: (accounts: any[]) =>
    request<any>('/intelligence/social/accounts', {
      method: 'PUT', body: JSON.stringify(accounts),
    }),

  // 拉娜实盘交易数据
  getLanaTrades: (limit = 50) =>
    request<any>(`/intelligence/lana/trades?limit=${limit}`),
  getLanaSummary: () =>
    request<any>('/intelligence/lana/summary'),
  scanLanaTrades: () =>
    request<any>('/intelligence/lana/scan', { method: 'POST' }),
};

// ── Agents ──

export const agents = {
  getReports: () =>
    request<any>('/agents/reports'),
  getStatus: () =>
    request<any>('/agents/status'),
  getLogs: (lines = 50) =>
    request<any>(`/agents/logs?lines=${lines}`),
};
