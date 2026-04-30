import { useEffect, useState } from 'react';
import { useMarketStore } from '../../store/market';
import { market as marketApi } from '../../services/api';

export default function StatusBar() {
  const { setExistingStatus, existingStatus } = useMarketStore();
  const [marketTickers, setMarketTickers] = useState<any[]>([]);

  useEffect(() => {
    marketApi.getExistingStatus().then(setExistingStatus).catch(() => {});
    const interval = setInterval(() => {
      marketApi.getExistingStatus().then(setExistingStatus).catch(() => {});
    }, 30000);
    return () => clearInterval(interval);
  }, [setExistingStatus]);

  useEffect(() => {
    const fetchTickers = async () => {
      try {
        const tickers = await marketApi.getTickers();
        const majors = tickers.filter((t: any) =>
          ['BTC/USDT', 'ETH/USDT', 'SOL/USDT', 'BNB/USDT'].includes(t.symbol)
        );
        setMarketTickers(majors);
      } catch {}
    };
    fetchTickers();
    const interval = setInterval(fetchTickers, 10000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="border-t border-surface-300 bg-surface-200 px-4 py-1.5 flex items-center justify-between text-xs text-gray-500">
      <div className="flex items-center gap-4 overflow-hidden">
        {marketTickers.map((t) => {
          const change = t.change_24h_pct ?? 0;
          const isUp = change >= 0;
          return (
            <span key={t.symbol} className="flex items-center gap-1 whitespace-nowrap">
              <span className="font-medium text-primary">{t.symbol.replace('/USDT', '')}</span>
              <span className="tabular-nums">${t.last?.toFixed(2) ?? '-'}</span>
              <span className={isUp ? 'text-accent-green' : 'text-accent-red'}>
                {isUp ? '+' : ''}{change.toFixed(2)}%
              </span>
            </span>
          );
        })}
      </div>
      <div className="flex items-center gap-3 whitespace-nowrap">
        {existingStatus && (
          <>
            <span>持仓: {existingStatus.active_positions}</span>
            <span>今日盈亏: <span className={existingStatus.today_pnl >= 0 ? 'text-accent-green' : 'text-accent-red'}>
              ${existingStatus.today_pnl?.toFixed(2) ?? '0.00'}
            </span></span>
          </>
        )}
      </div>
    </div>
  );
}
