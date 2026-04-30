import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { TrendingUp, TrendingDown, Wallet, Activity, AlertTriangle } from 'lucide-react';
import { market as marketApi, portfolio as portfolioApi } from '../services/api';
import { useMarketStore } from '../store/market';
import KlineChart from '../components/Charts/KlineChart';
import PriceText from '../components/Common/PriceText';
import Loading from '../components/Common/Loading';
import type { Ticker, Kline, Position, Balance } from '../types';

export default function Dashboard() {
  const { selectedSymbol, setSelectedSymbol } = useMarketStore();
  const [tickers, setTickers] = useState<Ticker[]>([]);
  const [positions, setPositions] = useState<Position[]>([]);
  const [balance, setBalance] = useState<Balance | null>(null);
  const [klines, setKlines] = useState<Kline[]>([]);

  const { isLoading: tickersLoading } = useQuery({
    queryKey: ['tickers'],
    queryFn: () => marketApi.getTickers().then(setTickers),
    refetchInterval: 15000,
  });

  const { isLoading: klinesLoading } = useQuery({
    queryKey: ['klines', selectedSymbol],
    queryFn: () => marketApi.getKlines(selectedSymbol, '1h', 100).then(setKlines),
    refetchInterval: 60000,
  });

  const { isLoading: posLoading } = useQuery({
    queryKey: ['positions'],
    queryFn: () => portfolioApi.getPositions().then(setPositions),
    refetchInterval: 15000,
  });

  const { isLoading: balLoading } = useQuery({
    queryKey: ['balance'],
    queryFn: () => portfolioApi.getBalance().then(setBalance),
    refetchInterval: 30000,
  });

  const topGainers = tickers
    .filter((t) => t.change_24h_pct != null)
    .sort((a, b) => (b.change_24h_pct ?? 0) - (a.change_24h_pct ?? 0))
    .slice(0, 5);

  const topLosers = tickers
    .filter((t) => t.change_24h_pct != null)
    .sort((a, b) => (a.change_24h_pct ?? 0) - (b.change_24h_pct ?? 0))
    .slice(0, 5);

  const totalUnrealizedPnl = positions.reduce((sum, p) => sum + (p.unrealized_pnl ?? 0), 0);

  return (
    <div className="space-y-3 md:space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2">
        <h1 className="text-lg md:text-2xl font-bold">交易仪表盘</h1>
        <select
          value={selectedSymbol}
          onChange={(e) => setSelectedSymbol(e.target.value)}
          className="w-full sm:w-40"
        >
          <option>BTC/USDT</option>
          <option>ETH/USDT</option>
          <option>SOL/USDT</option>
          <option>BNB/USDT</option>
          <option>DOGE/USDT</option>
        </select>
      </div>

      {/* Summary Cards - Mobile: 2x2 stacked */}
      <div className="grid grid-cols-2 gap-2 md:gap-4">
        <div className="card">
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs md:text-sm text-secondary">账户权益</span>
            <Wallet size={16} className="text-accent-blue shrink-0" />
          </div>
          <div className="text-base md:text-2xl font-bold truncate">
            ${balance?.total_equity?.toFixed(2) ?? '-'}
          </div>
          <div className="text-[10px] md:text-xs text-tertiary mt-0.5">
            可用: ${balance?.available_balance?.toFixed(2) ?? '-'}
          </div>
        </div>

        <div className="card">
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs md:text-sm text-secondary">未实现盈亏</span>
            <Activity size={16} className={totalUnrealizedPnl >= 0 ? 'text-accent-green shrink-0' : 'text-accent-red shrink-0'} />
          </div>
          <div className="text-base md:text-2xl font-bold">
            <PriceText value={totalUnrealizedPnl} prefix="$" decimals={2} />
          </div>
        </div>

        <div className="card">
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs md:text-sm text-secondary">持仓数量</span>
            <TrendingUp size={16} className="text-accent-yellow shrink-0" />
          </div>
          <div className="text-base md:text-2xl font-bold">{positions.length}</div>
          <div className="text-[10px] md:text-xs text-tertiary mt-0.5">
            杠杆: {positions[0]?.leverage ?? '-'}x
          </div>
        </div>

        <div className="card">
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs md:text-sm text-secondary">已用保证金</span>
            <AlertTriangle size={16} className="text-accent-yellow shrink-0" />
          </div>
          <div className="text-base md:text-2xl font-bold truncate">
            ${balance?.margin_used?.toFixed(2) ?? '-'}
          </div>
        </div>
      </div>

      {/* Chart */}
      <div className="card">
        <div className="card-header">K线图 - {selectedSymbol}</div>
        {klinesLoading ? (
          <Loading text="加载K线数据..." />
        ) : (
          <KlineChart data={klines} height={260} />
        )}
      </div>

      {/* Top Movers */}
      <div className="grid grid-cols-2 gap-2 md:gap-4">
        <div className="card">
          <div className="card-header flex items-center gap-1">
            <TrendingUp size={14} /> 涨幅榜
          </div>
          <div className="space-y-2">
            {topGainers.map((t) => (
              <div key={t.symbol} className="flex justify-between items-center text-xs md:text-sm">
                <span className="text-primary">{t.symbol.replace('/USDT', '')}</span>
                <span className="tabular-nums">${t.last?.toFixed(4) ?? '-'}</span>
                <PriceText value={t.change_24h_pct} suffix="%" />
              </div>
            ))}
            {topGainers.length === 0 && <div className="text-tertiary text-xs">暂无数据</div>}
          </div>
        </div>

        <div className="card">
          <div className="card-header flex items-center gap-1">
            <TrendingDown size={14} /> 跌幅榜
          </div>
          <div className="space-y-2">
            {topLosers.map((t) => (
              <div key={t.symbol} className="flex justify-between items-center text-xs md:text-sm">
                <span className="text-primary">{t.symbol.replace('/USDT', '')}</span>
                <span className="tabular-nums">${t.last?.toFixed(4) ?? '-'}</span>
                <PriceText value={t.change_24h_pct} suffix="%" />
              </div>
            ))}
            {topLosers.length === 0 && <div className="text-tertiary text-xs">暂无数据</div>}
          </div>
        </div>
      </div>

      {/* Positions Table */}
      <div className="card">
        <div className="card-header">当前持仓</div>
        {posLoading ? (
          <Loading text="加载持仓..." />
        ) : positions.length === 0 ? (
          <div className="text-center py-8 text-tertiary">暂无持仓</div>
        ) : (
          <div className="overflow-x-auto -mx-1">
            <table className="w-full text-xs md:text-sm">
              <thead>
                <tr className="text-tertiary border-b border-surface-300">
                  <th className="text-left py-2 pr-2">交易对</th>
                  <th className="text-left py-2 pr-2">方向</th>
                  <th className="text-right py-2 pr-2">数量</th>
                  <th className="text-right py-2 pr-2">开仓价</th>
                  <th className="text-right py-2 pr-2">当前价</th>
                  <th className="text-right py-2 pr-2">杠杆</th>
                  <th className="text-right py-2">盈亏</th>
                </tr>
              </thead>
              <tbody>
                {positions.map((p, i) => (
                  <tr key={i} className="border-b border-surface-300 hover:bg-surface-300/30">
                    <td className="py-2 pr-2 font-medium whitespace-nowrap">{p.symbol}</td>
                    <td className="py-2 pr-2">
                      <span className={p.side === 'long' ? 'badge-long' : 'badge-short'}>
                        {p.side === 'long' ? '多' : '空'}
                      </span>
                    </td>
                    <td className="py-2 pr-2 text-right tabular-nums">{p.quantity}</td>
                    <td className="py-2 pr-2 text-right tabular-nums">{p.entry_price?.toFixed(2)}</td>
                    <td className="py-2 pr-2 text-right tabular-nums">{p.current_price?.toFixed(2)}</td>
                    <td className="py-2 pr-2 text-right">{p.leverage}x</td>
                    <td className="py-2 text-right">
                      <PriceText value={p.unrealized_pnl} prefix="$" decimals={2} />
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
