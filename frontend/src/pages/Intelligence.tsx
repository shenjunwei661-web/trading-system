import { useState, useEffect, useCallback } from 'react';
import {
  Brain, RefreshCw, TrendingUp, TrendingDown, Minus,
  Twitter, Newspaper, Radio, Shield,
  AlertTriangle, CheckCircle, Info, Search, Activity,
} from 'lucide-react';
import { intelligence } from '../services/api';

interface SourceStatus {
  name: string;
  weight: number;
  last_run: string | null;
  last_error: string | null;
}

interface Signal {
  fused_score: number;
  confidence: string;
  direction: string;
  source_breakdown: Record<string, number>;
  timestamp: string;
}

export default function Intelligence() {
  const [collectors, setCollectors] = useState<SourceStatus[]>([]);
  const [signals, setSignals] = useState<Record<string, Signal>>({});
  const [loading, setLoading] = useState(false);
  const [collecting, setCollecting] = useState(false);
  const [statusMsg, setStatusMsg] = useState('');
  const [lanaTrades, setLanaTrades] = useState<any[]>([]);
  const [lanaSummary, setLanaSummary] = useState<any>(null);
  const [lanaScanning, setLanaScanning] = useState(false);

  const fetchStatus = useCallback(async () => {
    try {
      const data = await intelligence.getStatus();
      setCollectors(data.collectors || []);
    } catch { /* ignore */ }
  }, []);

  const fetchSignals = useCallback(async () => {
    try {
      const data = await intelligence.getSignals();
      setSignals(data.signals || {});
    } catch { /* ignore */ }
  }, []);

  const fetchLanaData = useCallback(async () => {
    try {
      const [trades, summary] = await Promise.all([
        intelligence.getLanaTrades(50),
        intelligence.getLanaSummary(),
      ]);
      setLanaTrades(trades.trades || []);
      setLanaSummary(summary);
    } catch { /* ignore */ }
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    await Promise.all([fetchStatus(), fetchSignals(), fetchLanaData()]);
    setLoading(false);
  }, [fetchStatus, fetchSignals, fetchLanaData]);

  useEffect(() => { load(); }, [load]);

  const handleCollect = async () => {
    setCollecting(true);
    setStatusMsg('正在收集多源情报数据...');
    try {
      const data = await intelligence.collectAll();
      setSignals(data.signals || {});
      setStatusMsg('情报收集完成');
      setTimeout(() => setStatusMsg(''), 3000);
    } catch (e: any) {
      setStatusMsg(`收集失败: ${e.message}`);
    } finally {
      setCollecting(false);
    }
  };

  const sourceIcons: Record<string, React.ReactNode> = {
    binance_square: <Radio size={16} />,
    onchain_whale: <Shield size={16} />,
    social_sentiment: <Twitter size={16} />,
    news_sentiment: <Newspaper size={16} />,
  };

  const sourceColors: Record<string, string> = {
    binance_square: 'text-yellow-400',
    onchain_whale: 'text-cyan-400',
    social_sentiment: 'text-blue-400',
    news_sentiment: 'text-purple-400',
  };

  const sourceLabels: Record<string, string> = {
    binance_square: '币安广场',
    onchain_whale: '链上聪明钱',
    social_sentiment: 'Twitter 交易博主',
    news_sentiment: '消息面',
  };

  const sourceBgColors: Record<string, string> = {
    binance_square: 'bg-yellow-500/10 border-yellow-500/20',
    onchain_whale: 'bg-cyan-500/10 border-cyan-500/20',
    social_sentiment: 'bg-blue-500/10 border-blue-500/20',
    news_sentiment: 'bg-purple-500/10 border-purple-500/20',
  };

  const formatScore = (score: number) => {
    const abs = Math.abs(score);
    if (abs < 0.01) return '0.00';
    return score > 0 ? `+${score.toFixed(2)}` : score.toFixed(2);
  };

  const getScoreColor = (score: number) => {
    if (score > 0.3) return 'text-green-400';
    if (score > 0.1) return 'text-green-500';
    if (score < -0.3) return 'text-red-400';
    if (score < -0.1) return 'text-red-500';
    return 'text-gray-400';
  };

  const getDirectionBadge = (direction: string) => {
    switch (direction) {
      case 'bullish':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-green-500/20 text-green-400 border border-green-500/30">
            <TrendingUp size={12} /> 看多
          </span>
        );
      case 'bearish':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-red-500/20 text-red-400 border border-red-500/30">
            <TrendingDown size={12} /> 看空
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-gray-500/20 text-gray-400 border border-gray-500/30">
            <Minus size={12} /> 中性
          </span>
        );
    }
  };

  const getConfidenceBadge = (confidence: string) => {
    switch (confidence) {
      case 'high':
        return (
          <span className="inline-flex items-center gap-1 text-xs text-green-400">
            <CheckCircle size={12} /> 高置信度
          </span>
        );
      case 'medium':
        return (
          <span className="inline-flex items-center gap-1 text-xs text-yellow-400">
            <Info size={12} /> 中等置信度
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1 text-xs text-gray-500">
            <AlertTriangle size={12} /> 低置信度
          </span>
        );
    }
  };

  const handleScanLana = async () => {
    setLanaScanning(true);
    try {
      const data = await intelligence.scanLanaTrades();
      setStatusMsg(`拉娜采集: 发现 ${data.new_trades} 条新交易`);
      setLanaTrades(data.trades || []);
      setTimeout(() => setStatusMsg(''), 5000);
    } catch (e: any) {
      setStatusMsg(`扫描失败: ${e.message}`);
    } finally {
      setLanaScanning(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Brain className="text-purple-400" size={28} />
          <div>
            <h1 className="text-xl font-bold text-primary">多源情报聚合</h1>
            <p className="text-sm text-gray-400">
              整合币安广场、链上数据、Twitter 交易博主、消息面 → 融合信号
            </p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          {statusMsg && (
            <span className="text-sm text-gray-400">{statusMsg}</span>
          )}
          <button
            onClick={handleCollect}
            disabled={collecting}
            className="flex items-center gap-2 px-4 py-2 bg-purple-600 hover:bg-purple-500 disabled:bg-purple-800 disabled:cursor-not-allowed text-white rounded-lg text-sm font-medium transition-colors"
          >
            <RefreshCw size={16} className={collecting ? 'animate-spin' : ''} />
            {collecting ? '收集中...' : '收集全部数据'}
          </button>
        </div>
      </div>

      {/* Loading state */}
      {loading && (
        <div className="flex items-center justify-center py-20 text-gray-500">
          <RefreshCw size={24} className="animate-spin mr-3" />
          加载中...
        </div>
      )}

      {/* Collector status cards */}
      {!loading && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {collectors.map((c) => (
            <div
              key={c.name}
              className={`rounded-lg border p-4 ${sourceBgColors[c.name] || 'bg-surface-200 border-surface-300'}`}
            >
              <div className="flex items-center gap-2 mb-3">
                <span className={sourceColors[c.name] || 'text-gray-400'}>
                  {sourceIcons[c.name] || <Info size={16} />}
                </span>
                <span className="text-sm font-medium text-primary">
                  {sourceLabels[c.name] || c.name}
                </span>
                <span className="text-xs text-gray-500 ml-auto">x{c.weight}</span>
              </div>
              <div className="flex items-center gap-2 text-xs">
                {c.last_run ? (
                  <span className="text-green-500 flex items-center gap-1">
                    <CheckCircle size={10} /> 已运行
                  </span>
                ) : (
                  <span className="text-gray-500 flex items-center gap-1">
                    <Minus size={10} /> 未运行
                  </span>
                )}
                {c.last_error && (
                  <span className="text-red-400 truncate" title={c.last_error}>
                    {c.last_error}
                  </span>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Empty state */}
      {!loading && Object.keys(signals).length === 0 && (
        <div className="flex flex-col items-center justify-center py-20 text-gray-500">
          <Brain size={48} className="mb-4 opacity-30" />
          <p className="text-lg font-medium mb-1">还没有信号数据</p>
          <p className="text-sm mb-6">点击「收集全部数据」获取最新情报</p>
        </div>
      )}

      {/* Signal table */}
      {!loading && Object.keys(signals).length > 0 && (
        <div className="bg-surface-200 rounded-lg border border-surface-300 overflow-hidden">
          <div className="p-4 border-b border-surface-300">
            <h2 className="text-sm font-semibold text-primary">融合信号</h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-surface-300 text-gray-400 text-xs uppercase">
                  <th className="text-left px-4 py-3 font-medium">币种</th>
                  <th className="text-left px-4 py-3 font-medium">方向</th>
                  <th className="text-right px-4 py-3 font-medium">融合评分</th>
                  <th className="text-center px-4 py-3 font-medium">置信度</th>
                  {collectors.map((c) => (
                    <th key={c.name} className="text-right px-4 py-3 font-medium">
                      {sourceLabels[c.name] || c.name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-300">
                {Object.entries(signals).map(([symbol, sig]) => (
                  <tr key={symbol} className="hover:bg-surface-300/50 transition-colors">
                    <td className="px-4 py-3 font-medium text-primary">{symbol}</td>
                    <td className="px-4 py-3">{getDirectionBadge(sig.direction)}</td>
                    <td className={`px-4 py-3 text-right font-mono font-bold ${getScoreColor(sig.fused_score)}`}>
                      {formatScore(sig.fused_score)}
                    </td>
                    <td className="px-4 py-3 text-center">
                      {getConfidenceBadge(sig.confidence)}
                    </td>
                    {collectors.map((c) => {
                      const s = sig.source_breakdown[c.name];
                      return (
                        <td
                          key={c.name}
                          className={`px-4 py-3 text-right font-mono ${s !== undefined ? getScoreColor(s) : 'text-gray-600'}`}
                        >
                          {s !== undefined ? formatScore(s) : '—'}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* 拉娜实盘交易数据 */}
      <div className="bg-surface-200 rounded-lg border border-surface-300 overflow-hidden">
        <div className="p-4 border-b border-surface-300 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Activity className="text-pink-400" size={18} />
            <h2 className="text-sm font-semibold text-primary">拉娜 (@lanaaielsa) 实盘交易记录</h2>
          </div>
          <div className="flex items-center gap-3">
            {lanaSummary && (
              <span className="text-xs text-gray-400">
                共 {lanaSummary.total_known_trades || lanaSummary.total_trades} 条记录
                {lanaSummary.new_trades_from_scraper > 0 && (
                  <span className="text-green-400 ml-1">
                    (+{lanaSummary.new_trades_from_scraper} 新)
                  </span>
                )}
              </span>
            )}
            <button
              onClick={handleScanLana}
              disabled={lanaScanning}
              className="flex items-center gap-1.5 px-3 py-1.5 bg-pink-600 hover:bg-pink-500 disabled:bg-pink-800 disabled:cursor-not-allowed text-white rounded-lg text-xs font-medium transition-colors"
            >
              <Search size={12} className={lanaScanning ? 'animate-pulse' : ''} />
              {lanaScanning ? '扫描中...' : '扫描币安广场'}
            </button>
          </div>
        </div>

        {lanaSummary && (
          <div className="grid grid-cols-2 md:grid-cols-5 gap-4 p-4 bg-surface-300/30 border-b border-surface-300">
            <div className="text-center">
              <div className="text-lg font-bold text-pink-400">{lanaSummary.all_symbols_count || '—'}</div>
              <div className="text-xs text-gray-500">交易币种</div>
            </div>
            <div className="text-center">
              <div className="text-lg font-bold text-green-400">{lanaSummary.profitable_trades || '—'}</div>
              <div className="text-xs text-gray-500">盈利笔数</div>
            </div>
            <div className="text-center">
              <div className="text-lg font-bold text-red-400">{lanaSummary.losing_trades || '—'}</div>
              <div className="text-xs text-gray-500">亏损笔数</div>
            </div>
            <div className="text-center">
              <div className="text-lg font-bold text-yellow-400">{lanaSummary.start_capital || '—'}U</div>
              <div className="text-xs text-gray-500">起始资金</div>
            </div>
            <div className="text-center">
              <div className="text-lg font-bold text-green-400">{lanaSummary.peak_value || '—'}U</div>
              <div className="text-xs text-gray-500">{lanaSummary.days_to_peak || '—'}天峰值</div>
            </div>
          </div>
        )}

        <div className="overflow-x-auto max-h-80 overflow-y-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-surface-300 text-gray-400 text-xs uppercase sticky top-0 bg-surface-200">
                <th className="text-left px-4 py-2 font-medium">币种</th>
                <th className="text-left px-4 py-2 font-medium">方向</th>
                <th className="text-right px-4 py-2 font-medium">入场价</th>
                <th className="text-right px-4 py-2 font-medium">杠杆</th>
                <th className="text-right px-4 py-2 font-medium">盈亏 (U)</th>
                <th className="text-right px-4 py-2 font-medium">收益率</th>
                <th className="text-left px-4 py-2 font-medium">来源</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-surface-300">
              {lanaTrades.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-gray-500">
                    {lanaScanning ? '扫描中...' : '暂无交易数据，点击「扫描币安广场」获取'}
                  </td>
                </tr>
              ) : (
                lanaTrades.slice(0, 30).map((t: any, i: number) => {
                  const symbol = Array.isArray(t.symbol) ? t.symbol[0] : t.symbol;
                  const profit = t.profit_usd;
                  return (
                    <tr key={i} className="hover:bg-surface-300/50 transition-colors">
                      <td className="px-4 py-2 font-medium text-primary">{symbol || '—'}</td>
                      <td className="px-4 py-2">
                        {t.side === 'long' ? (
                          <span className="text-green-400 text-xs font-medium">做多</span>
                        ) : t.side === 'short' ? (
                          <span className="text-red-400 text-xs font-medium">做空</span>
                        ) : (
                          <span className="text-gray-500 text-xs">未知</span>
                        )}
                      </td>
                      <td className="px-4 py-2 text-right font-mono text-xs text-primary">
                        {t.entry_price || '—'}
                      </td>
                      <td className="px-4 py-2 text-right font-mono text-xs text-primary">
                        {t.leverage ? `${t.leverage}x` : '—'}
                      </td>
                      <td className={`px-4 py-2 text-right font-mono text-xs ${profit && profit > 0 ? 'text-green-400' : profit && profit < 0 ? 'text-red-400' : 'text-gray-500'}`}>
                        {profit ? `${profit > 0 ? '+' : ''}${profit}` : '—'}
                      </td>
                      <td className={`px-4 py-2 text-right font-mono text-xs ${t.profit_pct ? (t.profit_pct > 0 ? 'text-green-400' : 'text-red-400') : 'text-gray-500'}`}>
                        {t.profit_pct ? `${t.profit_pct > 0 ? '+' : ''}${t.profit_pct}%` : '—'}
                      </td>
                      <td className="px-4 py-2 text-xs text-gray-500 truncate max-w-[120px]" title={t.source || t.source_tag || ''}>
                        {t.scraped_at ? '币安广场' : t.source || '—'}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
        {lanaTrades.length > 30 && (
          <div className="p-2 text-center text-xs text-gray-500 border-t border-surface-300">
            仅显示最近 30 条，共 {lanaTrades.length} 条
          </div>
        )}
      </div>
    </div>
  );
}
