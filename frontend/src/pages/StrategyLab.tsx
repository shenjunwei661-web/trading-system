import { useState, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  FlaskConical, Play, BarChart3, Power, PowerOff,
  Settings2, RefreshCw, Search, TrendingUp, TrendingDown,
  Zap, Square, Clock,
} from 'lucide-react';
import { trading as tradingApi, backtest as backtestApi } from '../services/api';
import PriceText from '../components/Common/PriceText';
import Loading from '../components/Common/Loading';

interface Strategy {
  name: string;
  type: string;
  exchange: string;
  enabled: boolean;
  params: Record<string, any>;
}

interface Signal {
  strategy: string;
  side: string;
  confidence: number;
  reason: string;
  timestamp: string;
}

export default function StrategyLab() {
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<'strategies' | 'backtest' | 'results'>('strategies');
  const [editingParams, setEditingParams] = useState<string | null>(null);
  const [editValues, setEditValues] = useState<Record<string, string>>({});
  const [scanResults, setScanResults] = useState<Record<string, Signal[]> | null>(null);
  const [scanning, setScanning] = useState(false);
  const [analyzingSymbol, setAnalyzingSymbol] = useState('BTC/USDT');
  const [singleResult, setSingleResult] = useState<any>(null);

  // Backtest form
  const [btSymbol, setBtSymbol] = useState('BTC/USDT');
  const [btTimeframe, setBtTimeframe] = useState('1h');
  const [btStart, setBtStart] = useState('2026-01-01');
  const [btEnd, setBtEnd] = useState('2026-04-30');
  const [btBalance, setBtBalance] = useState('1000');
  const [btRunning, setBtRunning] = useState(false);
  const [btResult, setBtResult] = useState<any>(null);

  // Auto-Trader
  const [autoStatus, setAutoStatus] = useState<any>(null);
  const [autoTrades, setAutoTrades] = useState<any[]>([]);
  const [autoConfig, setAutoConfig] = useState({
    scan_interval: 300,
    min_confidence: 0.4,
    max_positions: 5,
    max_daily_loss: 1000,
    stop_loss_pct: 5,
    fixed_stop_loss_usd: 200,
  });

  const fetchAutoStatus = async () => {
    try { setAutoStatus(await tradingApi.getAutoStatus()); } catch { /* ignore */ }
  };

  const fetchAutoTrades = async () => {
    try {
      const baseUrl = '/api/v1/trading/auto/trade_log';
      const token = localStorage.getItem('token');
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (token) headers['Authorization'] = `Bearer ${token}`;
      const res = await fetch(baseUrl, { method: 'POST', headers, body: JSON.stringify({ limit: 20 }) });
      if (res.ok) setAutoTrades((await res.json()).trades || []);
    } catch { /* ignore */ }
  };

  const handleAutoStart = async (mode: string) => {
    await fetch(`/api/v1/trading/auto/start?mode=${mode}`, { method: 'POST' });
    await fetchAutoStatus();
  };

  const handleAutoStop = async () => {
    await fetch('/api/v1/trading/auto/stop', { method: 'POST' });
    await fetchAutoStatus();
  };

  const saveAutoConfig = async () => {
    const params = new URLSearchParams(autoConfig as any);
    await fetch(`/api/v1/trading/auto/config?${params.toString()}`, { method: 'POST' });
    await fetchAutoStatus();
  };

  // Data fetching
  const { data: strategiesData, isLoading: strategiesLoading, refetch: refetchStrategies } = useQuery({
    queryKey: ['strategies'],
    queryFn: () => tradingApi.getStrategies(),
    refetchInterval: 30000,
  });

  const { data: backtestResults, isLoading: resultsLoading } = useQuery({
    queryKey: ['backtest-results'],
    queryFn: () => backtestApi.getResults(10),
    refetchInterval: activeTab === 'results' ? 10000 : false,
  });

  const strategies: Strategy[] = (strategiesData as any)?.strategies ?? [];

  const toggleMutation = useMutation({
    mutationFn: (name: string) => tradingApi.toggleStrategy(name),
    onSuccess: () => {
      refetchStrategies();
      queryClient.invalidateQueries({ queryKey: ['strategies'] });
    },
  });

  const startEditParams = (s: Strategy) => {
    setEditingParams(s.name);
    const vals: Record<string, string> = {};
    Object.entries(s.params).forEach(([k, v]) => { vals[k] = String(v); });
    setEditValues(vals);
  };

  const saveParams = async (name: string) => {
    const parsed: Record<string, any> = {};
    Object.entries(editValues).forEach(([k, v]) => {
      const num = parseFloat(v);
      parsed[k] = isNaN(num) ? v : num;
    });
    try {
      await tradingApi.updateStrategyParams(name, parsed);
      setEditingParams(null);
      refetchStrategies();
    } catch (err: any) {
      alert('保存失败: ' + err.message);
    }
  };

  const runAnalysis = async (name: string) => {
    setSingleResult({ loading: true });
    try {
      const res = await tradingApi.analyzeSingleStrategy(name, analyzingSymbol);
      setSingleResult(res);
    } catch (err: any) {
      setSingleResult({ error: err.message });
    }
  };

  const runScan = async () => {
    setScanning(true);
    setScanResults(null);
    try {
      const symbols = ['BTC/USDT', 'ETH/USDT', 'SOL/USDT', 'BNB/USDT', 'DOGE/USDT', 'TON/USDT'];
      const res = await tradingApi.scanMarkets(symbols);
      setScanResults(res.results);
    } catch (err: any) {
      alert('扫描失败: ' + err.message);
    } finally {
      setScanning(false);
    }
  };

  const handleRunBacktest = async () => {
    setBtRunning(true);
    setBtResult(null);
    try {
      const result = await backtestApi.run({
        symbol: btSymbol,
        timeframe: btTimeframe,
        start_time: `${btStart}T00:00:00`,
        end_time: `${btEnd}T23:59:59`,
        initial_balance: parseFloat(btBalance),
      });
      setBtResult(result);
    } catch (err: any) {
      setBtResult({ status: 'failed', error: err.message });
    } finally {
      setBtRunning(false);
    }
  };

  useEffect(() => {
    fetchAutoStatus();
    fetchAutoTrades();
    const interval = setInterval(() => { fetchAutoStatus(); fetchAutoTrades(); }, 10000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <FlaskConical size={24} className="text-accent-blue" />
        <h1 className="text-2xl font-bold">策略实验室</h1>
      </div>

      {/* ── Auto-Trader Panel (拉娜模式) ── */}
      <div className="card border-l-4 border-l-purple-500">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Zap size={18} className="text-purple-400" />
            <span className="font-medium text-primary">拉娜自动交易</span>
            {autoStatus?.running ? (
              <span className="text-xs text-accent-green flex items-center gap-1">
                <span className="w-2 h-2 bg-accent-green rounded-full animate-pulse" />
                运行中 ({autoStatus.mode})
              </span>
            ) : (
              <span className="text-xs text-gray-500">已停止</span>
            )}
          </div>
          <div className="flex items-center gap-2">
            {autoStatus?.running ? (
              <button onClick={handleAutoStop} className="btn-ghost text-xs text-accent-red flex items-center gap-1">
                <Square size={12} /> 停止
              </button>
            ) : (
              <>
                <button onClick={() => handleAutoStart('paper')} className="btn-primary text-xs flex items-center gap-1 py-1.5">
                  <Play size={12} /> 启动(模拟)
                </button>
                <button onClick={() => handleAutoStart('live')} className="btn-danger text-xs flex items-center gap-1 py-1.5">
                  <Zap size={12} /> 启动(实盘)
                </button>
              </>
            )}
            <button onClick={() => { fetchAutoStatus(); fetchAutoTrades(); }} className="btn-ghost text-xs p-1.5">
              <RefreshCw size={12} />
            </button>
          </div>
        </div>

        {/* Status grid */}
        {autoStatus && (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-4">
            <div className="bg-surface-300/50 rounded p-2">
              <div className="text-xs text-gray-500">每日亏损</div>
              <div className={`text-sm font-medium ${autoStatus.daily_loss < -500 ? 'text-accent-red' : 'text-primary'}`}>
                ${autoStatus.daily_loss?.toFixed(2) ?? '0'}
              </div>
            </div>
            <div className="bg-surface-300/50 rounded p-2">
              <div className="text-xs text-gray-500">持仓/上限</div>
              <div className="text-sm font-medium text-primary">{autoStatus.open_trades ?? 0} / {autoStatus.max_open_positions ?? 5}</div>
            </div>
            <div className="bg-surface-300/50 rounded p-2">
              <div className="text-xs text-gray-500">每日亏损上限</div>
              <div className="text-sm font-medium text-primary">${autoStatus.max_daily_loss_usd ?? 1000}</div>
            </div>
            <div className="bg-surface-300/50 rounded p-2">
              <div className="text-xs text-gray-500">扫描间隔</div>
              <div className="text-sm font-medium text-primary">{autoStatus.scan_interval_seconds ?? 300}s</div>
            </div>
          </div>
        )}

        <details className="mb-4">
          <summary className="text-xs text-gray-400 cursor-pointer hover:text-primary">配置参数</summary>
          <div className="grid grid-cols-2 md:grid-cols-3 gap-3 mt-3">
            {Object.entries(autoConfig).map(([key, val]) => (
              <div key={key}>
                <label className="text-xs text-gray-500 block mb-1">{key}</label>
                <input
                  type="number"
                  value={val}
                  onChange={(e) => setAutoConfig((prev) => ({ ...prev, [key]: parseFloat(e.target.value) }))}
                  className="w-full text-xs py-1"
                />
              </div>
            ))}
            <div className="flex items-end">
              <button onClick={saveAutoConfig} className="btn-primary text-xs py-1.5 w-full">保存配置</button>
            </div>
          </div>
        </details>

        <div>
          <div className="text-xs text-gray-500 mb-2">交易记录 ({autoTrades.length})</div>
          {autoTrades.length === 0 ? (
            <div className="text-xs text-gray-600 py-4 text-center">暂无交易记录</div>
          ) : (
            <div className="space-y-1 max-h-40 overflow-y-auto">
              {autoTrades.map((t, i) => (
                <div key={i} className="flex items-center gap-2 text-xs bg-surface-300/30 rounded px-2 py-1">
                  <span className={`${t.side === 'long' || t.side === 'open' ? 'text-accent-green' : 'text-accent-red'} font-medium`}>
                    {t.side.toUpperCase()}
                  </span>
                  <span className="text-primary">{t.symbol}</span>
                  <span className="text-gray-500 truncate flex-1">{t.reason || ''}</span>
                  <span className={`${t.pnl && t.pnl > 0 ? 'text-accent-green' : t.pnl && t.pnl < 0 ? 'text-accent-red' : 'text-gray-500'}`}>
                    {t.pnl ? `${t.pnl > 0 ? '+' : ''}${t.pnl.toFixed(1)}%` : ''}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-2 border-b border-surface-300 pb-2">
        {(['strategies', 'backtest', 'results'] as const).map((tab) => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={`px-4 py-2 text-sm font-medium rounded-t-lg transition-colors ${
              activeTab === tab
                ? 'bg-surface-200 text-primary border-b-2 border-accent-blue'
                : 'text-tertiary hover:text-primary'
            }`}
          >
            {tab === 'strategies' ? '策略管理' : tab === 'backtest' ? '回测' : '回测结果'}
          </button>
        ))}
      </div>

      {/* ─── STRATEGIES TAB ─── */}
      {activeTab === 'strategies' && (
        <div className="space-y-4">
          <div className="flex items-center gap-3 flex-wrap">
            <div className="flex items-center gap-2">
              <span className="text-sm text-gray-400">分析交易对:</span>
              <select
                value={analyzingSymbol}
                onChange={(e) => setAnalyzingSymbol(e.target.value)}
                className="w-32"
              >
                <option>BTC/USDT</option>
                <option>ETH/USDT</option>
                <option>SOL/USDT</option>
                <option>BNB/USDT</option>
                <option>TON/USDT</option>
              </select>
            </div>
            <button onClick={runScan} disabled={scanning} className="btn-primary flex items-center gap-1.5">
              <Search size={14} /> {scanning ? '扫描中...' : '扫描全部市场'}
            </button>
          </div>

          {scanning && <Loading text="正在扫描市场信号..." />}
          {scanResults && Object.keys(scanResults).length > 0 && (
            <div className="card">
              <div className="card-header">扫描结果</div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {Object.entries(scanResults).map(([symbol, signals]) => (
                  <div key={symbol} className="bg-surface-300/50 rounded-lg p-3">
                    <div className="font-medium text-sm mb-2">{symbol}</div>
                    {signals.length === 0 ? (
                      <div className="text-xs text-gray-500">无信号</div>
                    ) : (
                      signals.map((s, i) => (
                        <div key={i} className="flex items-center gap-2 text-xs py-1">
                          <span className={s.side === 'long' ? 'badge-long' : 'badge-short'}>
                            {s.side.toUpperCase()}
                          </span>
                          <span className="text-primary">{s.strategy}</span>
                          <PriceText value={s.confidence} suffix="" decimals={2} />
                          <span className="text-gray-500 truncate">{s.reason}</span>
                        </div>
                      ))
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
          {scanResults && Object.keys(scanResults).length === 0 && (
            <div className="card text-center py-6 text-gray-500 text-sm">所有市场扫描完成，暂无信号</div>
          )}

          {strategiesLoading ? (
            <Loading />
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              {strategies.map((s) => {
                const isEditing = editingParams === s.name;
                return (
                  <div key={s.name} className={`card border-l-4 ${s.enabled ? 'border-l-accent-green' : 'border-l-gray-600'}`}>
                    <div className="flex items-center justify-between mb-3">
                      <div>
                        <h3 className="font-medium text-primary">{s.name}</h3>
                        <span className="text-xs text-gray-500">{s.type} · {s.exchange}</span>
                      </div>
                      <div className="flex items-center gap-2">
                        <button
                          onClick={async () => { await toggleMutation.mutateAsync(s.name); }}
                          className={`p-2 rounded-lg transition-colors ${
                            s.enabled
                              ? 'bg-accent-green/20 text-accent-green hover:bg-accent-green/30'
                              : 'bg-gray-700 text-gray-500 hover:bg-gray-600'
                          }`}
                          title={s.enabled ? '禁用' : '启用'}
                        >
                          {s.enabled ? <Power size={16} /> : <PowerOff size={16} />}
                        </button>
                        <button
                          onClick={() => startEditParams(s)}
                          className="p-2 rounded-lg bg-surface-300 text-gray-400 hover:text-primary transition-colors"
                          title="参数设置"
                        >
                          <Settings2 size={16} />
                        </button>
                      </div>
                    </div>
                    <div className="flex items-center gap-2 mb-3">
                      <span className={`w-2 h-2 rounded-full ${s.enabled ? 'bg-accent-green' : 'bg-gray-600'}`} />
                      <span className="text-xs">{s.enabled ? '已启用' : '已禁用'}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => runAnalysis(s.name)}
                        className="btn-ghost text-xs flex items-center gap-1"
                      >
                        <Play size={12} /> 分析 {analyzingSymbol}
                      </button>
                    </div>
                    {singleResult && singleResult.strategy === s.name && (
                      <div className="mt-2 bg-surface-300/50 rounded p-2 text-xs">
                        {singleResult.loading ? (
                          <span className="text-gray-500">分析中...</span>
                        ) : singleResult.signal ? (
                          <div className="flex items-center gap-2">
                            <span className={singleResult.signal.side === 'long' ? 'badge-long' : 'badge-short'}>
                              {singleResult.signal.side.toUpperCase()}
                            </span>
                            <span className="text-primary">{singleResult.signal.reason}</span>
                            <span className="text-gray-500">
                              信心: <PriceText value={singleResult.signal.confidence} decimals={2} />
                            </span>
                          </div>
                        ) : (
                          <span className="text-gray-500">当前无信号</span>
                        )}
                      </div>
                    )}
                    {isEditing && (
                      <div className="mt-3 border-t border-surface-300 pt-3">
                        <div className="text-xs font-medium text-gray-400 mb-2">参数配置</div>
                        <div className="space-y-2">
                          {Object.keys(s.params).map((key) => (
                            <div key={key} className="flex items-center gap-2">
                              <label className="text-xs text-gray-500 w-28">{key}</label>
                              <input
                                value={editValues[key] ?? ''}
                                onChange={(e) => setEditValues((prev) => ({ ...prev, [key]: e.target.value }))}
                                className="flex-1 text-xs py-1"
                              />
                            </div>
                          ))}
                        </div>
                        <div className="flex gap-2 mt-3">
                          <button onClick={() => saveParams(s.name)} className="btn-primary text-xs py-1.5">保存</button>
                          <button onClick={() => setEditingParams(null)} className="btn-ghost text-xs py-1.5">取消</button>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* ─── BACKTEST TAB ─── */}
      {activeTab === 'backtest' && (
        <div className="grid grid-cols-2 gap-4">
          <div className="card space-y-4">
            <div className="card-header">回测参数</div>
            <div>
              <label className="text-xs text-gray-500 block mb-1">交易对</label>
              <select value={btSymbol} onChange={(e) => setBtSymbol(e.target.value)} className="w-full">
                <option>BTC/USDT</option>
                <option>ETH/USDT</option>
                <option>SOL/USDT</option>
              </select>
            </div>
            <div>
              <label className="text-xs text-gray-500 block mb-1">时间周期</label>
              <select value={btTimeframe} onChange={(e) => setBtTimeframe(e.target.value)} className="w-full">
                <option value="1h">1小时</option>
                <option value="4h">4小时</option>
                <option value="1d">1天</option>
              </select>
            </div>
            <div>
              <label className="text-xs text-gray-500 block mb-1">开始日期</label>
              <input type="date" value={btStart} onChange={(e) => setBtStart(e.target.value)} className="w-full" />
            </div>
            <div>
              <label className="text-xs text-gray-500 block mb-1">结束日期</label>
              <input type="date" value={btEnd} onChange={(e) => setBtEnd(e.target.value)} className="w-full" />
            </div>
            <div>
              <label className="text-xs text-gray-500 block mb-1">初始资金 (USDT)</label>
              <input type="number" value={btBalance} onChange={(e) => setBtBalance(e.target.value)} className="w-full" />
            </div>
            <button
              onClick={handleRunBacktest}
              disabled={btRunning}
              className="btn-primary w-full flex items-center justify-center gap-2"
            >
              <Play size={16} />
              {btRunning ? '运行中...' : '开始回测'}
            </button>
          </div>
          <div className="card">
            <div className="card-header">回测结果</div>
            {btRunning ? (
              <Loading text="回测运行中..." />
            ) : btResult ? (
              btResult.status === 'failed' ? (
                <div className="text-accent-red text-sm">{btResult.error || '回测失败'}</div>
              ) : (
                <div className="space-y-3">
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <div className="text-xs text-gray-500">总收益率</div>
                      <PriceText value={btResult.total_return_pct} suffix="%" decimals={2} />
                    </div>
                    <div>
                      <div className="text-xs text-gray-500">夏普比率</div>
                      <div className="text-sm font-medium tabular-nums">{btResult.sharpe_ratio?.toFixed(2) ?? '-'}</div>
                    </div>
                    <div>
                      <div className="text-xs text-gray-500">最大回撤</div>
                      <div className="text-sm font-medium tabular-nums">{btResult.max_drawdown_pct?.toFixed(2)}%</div>
                    </div>
                    <div>
                      <div className="text-xs text-gray-500">胜率</div>
                      <div className="text-sm font-medium tabular-nums">{btResult.win_rate?.toFixed(2)}%</div>
                    </div>
                    <div>
                      <div className="text-xs text-gray-500">总交易</div>
                      <div className="text-sm font-medium">{btResult.total_trades}</div>
                    </div>
                    <div>
                      <div className="text-xs text-gray-500">最终资金</div>
                      <div className="text-sm font-medium">${btResult.final_balance?.toFixed(2)}</div>
                    </div>
                  </div>
                  <div className="border-t border-surface-300 pt-3 mt-3">
                    <div className="text-xs text-gray-500 mb-1">交易明细</div>
                    <div className="max-h-40 overflow-y-auto text-xs space-y-1">
                      {(btResult.trades ?? []).slice(0, 20).map((t: any, i: number) => (
                        <div key={i} className="flex justify-between text-gray-400">
                          <span>{t.entry_time?.split('T')[0]} {t.side.toUpperCase()}</span>
                          <span>${t.entry_price?.toFixed(2)} → ${t.exit_price?.toFixed(2)}</span>
                          <PriceText value={t.pnl_pct} suffix="%" decimals={2} />
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )
            ) : (
              <div className="text-center py-8 text-gray-500 flex flex-col items-center gap-2">
                <BarChart3 size={32} className="text-gray-600" />
                <span>配置参数开始回测</span>
              </div>
            )}
          </div>
        </div>
      )}

      {/* ─── BACKTEST RESULTS TAB ─── */}
      {activeTab === 'results' && (
        <div className="card">
          <div className="card-header">历史回测记录</div>
          {resultsLoading ? (
            <Loading />
          ) : (backtestResults ?? []).length === 0 ? (
            <div className="text-center py-8 text-gray-500">暂无回测记录</div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-gray-500 border-b border-surface-300">
                    <th className="text-left py-2">交易对</th>
                    <th className="text-left py-2">周期</th>
                    <th className="text-right py-2">收益率</th>
                    <th className="text-right py-2">夏普比率</th>
                    <th className="text-right py-2">最大回撤</th>
                    <th className="text-right py-2">胜率</th>
                    <th className="text-right py-2">交易数</th>
                    <th className="text-right py-2">时间</th>
                  </tr>
                </thead>
                <tbody>
                  {(backtestResults ?? []).map((r: any) => (
                    <tr key={r.id} className="border-b border-surface-300 hover:bg-surface-300/30">
                      <td className="py-2 font-medium">{r.symbol}</td>
                      <td className="py-2">{r.timeframe}</td>
                      <td className="py-2 text-right"><PriceText value={r.total_return_pct} suffix="%" /></td>
                      <td className="py-2 text-right tabular-nums">{r.sharpe_ratio?.toFixed(2) ?? '-'}</td>
                      <td className="py-2 text-right tabular-nums">{r.max_drawdown_pct?.toFixed(2)}%</td>
                      <td className="py-2 text-right tabular-nums">{r.win_rate?.toFixed(1)}%</td>
                      <td className="py-2 text-right">{r.total_trades}</td>
                      <td className="py-2 text-right text-gray-500">{r.created_at?.split('T')[0]}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
