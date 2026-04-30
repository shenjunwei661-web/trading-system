import { useQuery } from '@tanstack/react-query';
import { portfolio as portfolioApi } from '../services/api';
import PriceText from '../components/Common/PriceText';
import Loading from '../components/Common/Loading';
import { useMarketStore } from '../store/market';
import type { Position, TradeHistoryItem, PortfolioSummary } from '../types';

export default function Portfolio() {
  const { summary } = useMarketStore();

  const { data: balance, isLoading: balLoading } = useQuery({
    queryKey: ['portfolio-balance'],
    queryFn: () => portfolioApi.getBalance(),
    refetchInterval: 30000,
  });

  const { data: positionsData, isLoading: posLoading } = useQuery({
    queryKey: ['portfolio-positions'],
    queryFn: () => portfolioApi.getPositions(),
    refetchInterval: 15000,
  });

  const { data: historyData, isLoading: histLoading } = useQuery({
    queryKey: ['portfolio-existing-trades'],
    queryFn: () => portfolioApi.getExistingTrades(),
    refetchInterval: 30000,
  });

  const { data: existingPositions } = useQuery({
    queryKey: ['portfolio-existing-positions'],
    queryFn: () => portfolioApi.getExistingPositions(),
    refetchInterval: 30000,
  });

  const positions = (positionsData ?? []) as Position[];
  const openTrades = ((historyData ?? []) as any[]).map((t: any) => ({
    id: t.id || 0,
    exchange: 'binance',
    symbol: t.symbol,
    side: t.action === 'OPEN' ? (t.side || 'buy').toLowerCase() : 'sell',
    price: t.price,
    quantity: t.qty,
    cost: (t.qty || 0) * (t.price || 0),
    fee: 0,
    realized_pnl: 0,
    trade_timestamp: t.time,
  })) as TradeHistoryItem[];

  // Merge closed positions as trade history entries with real PnL
  const closedPositions = ((existingPositions ?? []) as any[]).filter((p: any) => p.status === 'closed');
  const closedTrades = closedPositions.map((p: any) => ({
    id: -(p.symbol?.charCodeAt(0) || 0), // negative id so sorted last among same-timestamp
    exchange: 'binance',
    symbol: p.symbol,
    side: (p.side || '').toLowerCase() === 'long' ? 'sell' : 'buy',
    price: p.exit_price || 0,
    quantity: p.qty || 0,
    cost: (p.qty || 0) * (p.exit_price || 0),
    fee: 0,
    realized_pnl: p.pnl || 0,
    trade_timestamp: p.closed_at || p.opened_at,
  })) as TradeHistoryItem[];

  // Show both trade opens and closed positions, sorted newest first
  const trades = [...openTrades, ...closedTrades].sort(
    (a, b) => new Date(b.trade_timestamp).getTime() - new Date(a.trade_timestamp).getTime()
  );
  const totalUnrealized = positions.reduce((s, p) => s + (p.unrealized_pnl ?? 0), 0);
  const totalRealized = trades.reduce((s, t) => s + (t.realized_pnl ?? 0), 0);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">投资组合</h1>

      {/* Summary */}
      <div className="grid grid-cols-4 gap-4">
        <div className="card">
          <div className="text-xs text-gray-500 mb-1">账户权益</div>
          <div className="text-2xl font-bold">${balance?.total_equity?.toFixed(2) ?? '-'}</div>
        </div>
        <div className="card">
          <div className="text-xs text-gray-500 mb-1">未实现盈亏</div>
          <PriceText value={totalUnrealized} prefix="$" decimals={2} />
        </div>
        <div className="card">
          <div className="text-xs text-gray-500 mb-1">已实现盈亏</div>
          <PriceText value={totalRealized} prefix="$" decimals={2} />
        </div>
        <div className="card">
          <div className="text-xs text-gray-500 mb-1">可用余额</div>
          <div className="text-2xl font-bold">${balance?.available_balance?.toFixed(2) ?? '-'}</div>
        </div>
      </div>

      {/* Positions */}
      <div className="card">
        <div className="card-header">持仓 ({positions.length})</div>
        {posLoading ? <Loading /> : positions.length === 0 ? (
          <div className="text-center py-8 text-gray-500">暂无持仓</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-gray-500 border-b border-surface-300">
                  <th className="text-left py-2">交易对</th>
                  <th className="text-left py-2">方向</th>
                  <th className="text-right py-2">数量</th>
                  <th className="text-right py-2">开仓价</th>
                  <th className="text-right py-2">标记价</th>
                  <th className="text-right py-2">杠杆</th>
                  <th className="text-right py-2">保证金</th>
                  <th className="text-right py-2">未实现 PnL</th>
                  <th className="text-right py-2">ROE</th>
                </tr>
              </thead>
              <tbody>
                {positions.map((p, i) => {
                  const roe = p.margin && p.margin > 0
                    ? ((p.unrealized_pnl ?? 0) / p.margin) * 100
                    : 0;
                  return (
                    <tr key={i} className="border-b border-surface-300 hover:bg-surface-300/30">
                      <td className="py-2 font-medium">{p.symbol}</td>
                      <td className="py-2">
                        <span className={p.side === 'long' ? 'badge-long' : 'badge-short'}>{p.side.toUpperCase()}</span>
                      </td>
                      <td className="py-2 text-right tabular-nums">{p.quantity?.toFixed(4)}</td>
                      <td className="py-2 text-right tabular-nums">${p.entry_price?.toFixed(4)}</td>
                      <td className="py-2 text-right tabular-nums">${p.current_price?.toFixed(4)}</td>
                      <td className="py-2 text-right">{p.leverage}x</td>
                      <td className="py-2 text-right tabular-nums">${p.margin?.toFixed(2)}</td>
                      <td className="py-2 text-right">
                        <PriceText value={p.unrealized_pnl} prefix="$" />
                      </td>
                      <td className="py-2 text-right">
                        <PriceText value={roe} suffix="%" decimals={2} />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Trade History */}
      <div className="card">
        <div className="card-header">交易历史</div>
        {histLoading ? <Loading /> : trades.length === 0 ? (
          <div className="text-center py-8 text-gray-500">暂无交易记录</div>
        ) : (
          <div className="overflow-x-auto max-h-96 overflow-y-auto">
            <table className="w-full text-sm">
              <thead className="sticky top-0 bg-surface-200">
                <tr className="text-gray-500 border-b border-surface-300">
                  <th className="text-left py-2">时间</th>
                  <th className="text-left py-2">交易对</th>
                  <th className="text-left py-2">方向</th>
                  <th className="text-right py-2">价格</th>
                  <th className="text-right py-2">数量</th>
                  <th className="text-right py-2">成交额</th>
                  <th className="text-right py-2">手续费</th>
                  <th className="text-right py-2">PnL</th>
                </tr>
              </thead>
              <tbody>
                {trades.map((t, i) => (
                  <tr key={i} className="border-b border-surface-300 hover:bg-surface-300/30">
                    <td className="py-2 text-gray-500 text-xs">{t.trade_timestamp?.split('T')[0]}</td>
                    <td className="py-2 font-medium">{t.symbol}</td>
                    <td className="py-2">
                      <span className={t.side === 'long' || t.side === 'buy' ? 'badge-long' : 'badge-short'}>
                        {t.side.toUpperCase()}
                      </span>
                    </td>
                    <td className="py-2 text-right tabular-nums">${t.price?.toFixed(4)}</td>
                    <td className="py-2 text-right tabular-nums">{t.quantity?.toFixed(4)}</td>
                    <td className="py-2 text-right tabular-nums">${t.cost?.toFixed(2)}</td>
                    <td className="py-2 text-right tabular-nums">${t.fee?.toFixed(4) ?? '-'}</td>
                    <td className="py-2 text-right">
                      <PriceText value={t.realized_pnl} prefix="$" />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
