import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Settings as SettingsIcon, Key, Bell, RefreshCw, AlertTriangle,
  Plus, Trash2, CheckCircle, XCircle, Globe,
} from 'lucide-react';
import { alerts as alertsApi, trading as tradingApi, exchanges as exchangesApi } from '../services/api';
import Loading from '../components/Common/Loading';
import type { Alert, RiskStatus } from '../types';

export default function Settings() {
  const queryClient = useQueryClient();
  const [activeSection, setActiveSection] = useState<'exchanges' | 'alerts' | 'risk'>('exchanges');

  // ── Exchange form state ──
  const [showAddExchange, setShowAddExchange] = useState(false);
  const [exchangeForm, setExchangeForm] = useState({
    name: 'binance',
    api_key: '',
    api_secret: '',
    passphrase: '',
    is_testnet: false,
  });
  const [exchangeMsg, setExchangeMsg] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  // ── Alert form state ──
  const [alertType, setAlertType] = useState('price');
  const [alertSymbol, setAlertSymbol] = useState('BTC/USDT');
  const [alertCondition, setAlertCondition] = useState('above');
  const [alertValue, setAlertValue] = useState('');
  const [alertMessage, setAlertMessage] = useState('');

  // ── Data ──
  const { data: riskStatus, isLoading: riskLoading } = useQuery({
    queryKey: ['risk-status'],
    queryFn: () => tradingApi.getRiskStatus(),
    refetchInterval: 30000,
  });

  const { data: alertList, isLoading: alertsLoading, refetch: refetchAlerts } = useQuery({
    queryKey: ['alerts'],
    queryFn: () => alertsApi.list(),
  });

  const { data: exchangeList, isLoading: exchangesLoading, refetch: refetchExchanges } = useQuery({
    queryKey: ['exchanges'],
    queryFn: () => exchangesApi.list(),
    refetchInterval: 15000,
  });

  const risk = riskStatus as RiskStatus | undefined;
  const alerts = (alertList ?? []) as Alert[];
  const exchangeData = (exchangeList ?? []) as any[];

  // ── Mutations ──
  const testMutation = useMutation({
    mutationFn: (id: number) => exchangesApi.test(id),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => exchangesApi.remove(id),
    onSuccess: () => refetchExchanges(),
  });

  // ── Handlers ──
  const handleAddExchange = async () => {
    setExchangeMsg(null);
    try {
      await exchangesApi.add(
        exchangeForm.name,
        exchangeForm.api_key,
        exchangeForm.api_secret,
        exchangeForm.passphrase || undefined,
        exchangeForm.is_testnet,
      );
      setExchangeMsg({ type: 'success', text: `${exchangeForm.name} 添加成功！` });
      setShowAddExchange(false);
      setExchangeForm({ name: 'binance', api_key: '', api_secret: '', passphrase: '', is_testnet: false });
      refetchExchanges();
    } catch (err: any) {
      setExchangeMsg({ type: 'error', text: err.message });
    }
  };

  const handleTestExchange = async (id: number) => {
    try {
      const result = await exchangesApi.test(id);
      const balStr = Object.entries(result.balances || {})
        .map(([k, v]) => `${k}: ${v}`)
        .join(', ');
      setExchangeMsg({ type: 'success', text: `连接成功！余额: ${balStr}` });
    } catch (err: any) {
      setExchangeMsg({ type: 'error', text: err.message });
    }
  };

  const handleCreateAlert = async () => {
    try {
      await alertsApi.create({
        alert_type: alertType,
        exchange: 'binance',
        symbol: alertSymbol,
        condition: alertCondition,
        value: parseFloat(alertValue),
        message: alertMessage || undefined,
      });
      refetchAlerts();
      setAlertValue('');
      setAlertMessage('');
    } catch (err: any) {
      alert('创建告警失败: ' + err.message);
    }
  };

  const handleToggleAlert = async (id: number) => {
    await alertsApi.toggle(id);
    refetchAlerts();
  };

  const handleDeleteAlert = async (id: number) => {
    await alertsApi.delete(id);
    refetchAlerts();
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <SettingsIcon size={24} className="text-accent-blue" />
        <h1 className="text-2xl font-bold">系统设置</h1>
      </div>

      {/* Section Tabs */}
      <div className="flex gap-2 border-b border-surface-300 pb-2">
        {(['exchanges', 'alerts', 'risk'] as const).map((section) => (
          <button
            key={section}
            onClick={() => setActiveSection(section)}
            className={`px-4 py-2 text-sm font-medium rounded-t-lg transition-colors ${
              activeSection === section
                ? 'bg-surface-200 text-primary border-b-2 border-accent-blue'
                : 'text-tertiary hover:text-primary'
            }`}
          >
            {section === 'exchanges' ? '交易所 API' : section === 'alerts' ? '告警规则' : '风控参数'}
          </button>
        ))}
      </div>

      {/* ─── EXCHANGES ─── */}
      {activeSection === 'exchanges' && (
        <div className="space-y-4">
          {/* Status message */}
          {exchangeMsg && (
            <div className={`p-3 rounded-lg text-sm flex items-center gap-2 ${
              exchangeMsg.type === 'success' ? 'bg-green-900/30 text-accent-green' : 'bg-red-900/30 text-accent-red'
            }`}>
              {exchangeMsg.type === 'success' ? <CheckCircle size={16} /> : <XCircle size={16} />}
              {exchangeMsg.text}
            </div>
          )}

          {/* Action bar */}
          <div className="flex justify-between items-center">
            <h2 className="text-lg font-medium">已配置的交易所</h2>
            <button onClick={() => setShowAddExchange(!showAddExchange)} className="btn-primary flex items-center gap-1.5">
              <Plus size={16} /> 添加交易所
            </button>
          </div>

          {/* Add exchange form */}
          {showAddExchange && (
            <div className="card border border-accent-blue/30">
              <div className="card-header">添加交易所 API</div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="text-xs text-gray-500 block mb-1">交易所</label>
                  <select
                    value={exchangeForm.name}
                    onChange={(e) => setExchangeForm({ ...exchangeForm, name: e.target.value })}
                    className="w-full"
                  >
                    <option value="binance">Binance</option>
                    <option value="binanceusdm">Binance USDⓈ-M</option>
                    <option value="okx">OKX</option>
                    <option value="bybit">Bybit</option>
                    <option value="coinbase">Coinbase</option>
                    <option value="kucoin">KuCoin</option>
                    <option value="gate">Gate.io</option>
                  </select>
                </div>
                <div className="flex items-end">
                  <label className="flex items-center gap-2 text-sm text-gray-400 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={exchangeForm.is_testnet}
                      onChange={(e) => setExchangeForm({ ...exchangeForm, is_testnet: e.target.checked })}
                      className="rounded"
                    />
                    测试网 (Testnet)
                  </label>
                </div>
                <div>
                  <label className="text-xs text-gray-500 block mb-1">API Key</label>
                  <input
                    value={exchangeForm.api_key}
                    onChange={(e) => setExchangeForm({ ...exchangeForm, api_key: e.target.value })}
                    className="w-full font-mono text-xs"
                    placeholder="输入 API Key"
                  />
                </div>
                <div>
                  <label className="text-xs text-gray-500 block mb-1">Secret Key</label>
                  <input
                    type="password"
                    value={exchangeForm.api_secret}
                    onChange={(e) => setExchangeForm({ ...exchangeForm, api_secret: e.target.value })}
                    className="w-full font-mono text-xs"
                    placeholder="输入 Secret Key"
                  />
                </div>
                {exchangeForm.name === 'okx' && (
                  <div>
                    <label className="text-xs text-gray-500 block mb-1">Passphrase (OKX)</label>
                    <input
                      value={exchangeForm.passphrase}
                      onChange={(e) => setExchangeForm({ ...exchangeForm, passphrase: e.target.value })}
                      className="w-full font-mono text-xs"
                      placeholder="输入 API Passphrase"
                    />
                  </div>
                )}
              </div>
              <div className="flex gap-2 mt-4">
                <button onClick={handleAddExchange} className="btn-primary">保存并测试连接</button>
                <button onClick={() => setShowAddExchange(false)} className="btn-ghost">取消</button>
              </div>
            </div>
          )}

          {/* Exchange list */}
          {exchangesLoading ? (
            <Loading />
          ) : exchangeData.length === 0 ? (
            <div className="card text-center py-8 text-gray-500">
              <Globe size={32} className="mx-auto mb-2 text-gray-600" />
              <p>暂无配置的交易所</p>
              <p className="text-xs mt-1">点击上方「添加交易所」按钮添加</p>
            </div>
          ) : (
            <div className="space-y-3">
              {exchangeData.map((ex) => (
                <div key={ex.id} className="card flex items-center justify-between">
                  <div className="flex items-center gap-4">
                    <div className="w-10 h-10 rounded-full bg-surface-300 flex items-center justify-center">
                      <Key size={20} className="text-accent-yellow" />
                    </div>
                    <div>
                      <div className="font-medium flex items-center gap-2">
                        {ex.name}
                        {ex.is_testnet && <span className="badge-active text-xs">Testnet</span>}
                        <span className="text-xs text-gray-500">
                          {ex.has_api_key ? '✅ 已配置 Key' : '❌ 未配置'}
                        </span>
                      </div>
                      <div className="text-xs text-gray-500">
                        ID: {ex.id} · 添加于 {ex.created_at?.split('T')[0] || '未知'}
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => handleTestExchange(ex.id)}
                      disabled={testMutation.isPending}
                      className="btn-ghost text-xs flex items-center gap-1"
                    >
                      <RefreshCw size={12} /> 测试
                    </button>
                    <button
                      onClick={() => {
                        if (confirm('确定删除该交易所配置？')) deleteMutation.mutate(ex.id);
                      }}
                      className="p-2 text-tertiary hover:text-accent-red transition-colors"
                    >
                      <Trash2 size={16} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Env info */}
          <div className="card bg-surface-300/30">
            <div className="flex items-center gap-2 text-xs text-gray-400">
              <Globe size={14} />
              <span>也支持通过 .env.oi 文件配置 Binance 密钥，系统启动时自动读取</span>
            </div>
          </div>
        </div>
      )}

      {/* ─── ALERTS ─── */}
      {activeSection === 'alerts' && (
        <div className="grid grid-cols-2 gap-4">
          {/* Create Alert */}
          <div className="card space-y-3">
            <div className="card-header flex items-center gap-2">
              <Bell size={14} /> 新建告警
            </div>
            <div>
              <label className="text-xs text-gray-500 block mb-1">类型</label>
              <select value={alertType} onChange={(e) => setAlertType(e.target.value)} className="w-full">
                <option value="price">价格</option>
                <option value="funding">资金费率</option>
                <option value="volume">成交量</option>
                <option value="open_interest">持仓量</option>
              </select>
            </div>
            <div>
              <label className="text-xs text-gray-500 block mb-1">交易对</label>
              <input value={alertSymbol} onChange={(e) => setAlertSymbol(e.target.value)} className="w-full" />
            </div>
            <div>
              <label className="text-xs text-gray-500 block mb-1">条件</label>
              <select value={alertCondition} onChange={(e) => setAlertCondition(e.target.value)} className="w-full">
                <option value="above">高于</option>
                <option value="below">低于</option>
                <option value="change_pct">变化百分比</option>
              </select>
            </div>
            <div>
              <label className="text-xs text-gray-500 block mb-1">阈值</label>
              <input type="number" value={alertValue} onChange={(e) => setAlertValue(e.target.value)} className="w-full" placeholder="10000" />
            </div>
            <div>
              <label className="text-xs text-gray-500 block mb-1">消息（可选）</label>
              <input value={alertMessage} onChange={(e) => setAlertMessage(e.target.value)} className="w-full" placeholder="价格已突破..." />
            </div>
            <button onClick={handleCreateAlert} className="btn-primary w-full" disabled={!alertValue}>
              创建告警
            </button>
          </div>

          {/* Alert List */}
          <div className="card">
            <div className="card-header">告警列表 ({alerts.length})</div>
            {alerts.length === 0 ? (
              <div className="text-center py-8 text-gray-500">暂无告警</div>
            ) : (
              <div className="space-y-2 max-h-96 overflow-y-auto">
                {alerts.map((a) => (
                  <div key={a.id} className="flex items-center justify-between py-2 border-b border-surface-300 last:border-0">
                    <div>
                      <div className="text-sm">
                        <span className="badge-active text-xs mr-2">{a.alert_type}</span>
                        {a.symbol}
                      </div>
                      <div className="text-xs text-gray-500">
                        {a.condition} {a.value}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => handleToggleAlert(a.id)}
                        className={`text-xs px-2 py-1 rounded ${a.is_active ? 'bg-accent-green/20 text-accent-green' : 'bg-gray-700 text-gray-400'}`}
                      >
                        {a.is_active ? '开启' : '关闭'}
                      </button>
                      <button onClick={() => handleDeleteAlert(a.id)} className="text-accent-red text-xs hover:underline">
                        删除
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* ─── RISK ─── */}
      {activeSection === 'risk' && (
        <div className="card">
          <div className="card-header flex items-center gap-2">
            <AlertTriangle size={14} /> 风控参数
          </div>
          {riskLoading ? <Loading /> : (
            <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
              <div>
                <div className="text-xs text-gray-500">最大持仓数</div>
                <div className="text-lg font-medium">{risk?.max_positions}</div>
              </div>
              <div>
                <div className="text-xs text-gray-500">最大杠杆</div>
                <div className="text-lg font-medium">{risk?.max_leverage}x</div>
              </div>
              <div>
                <div className="text-xs text-gray-500">单笔风险</div>
                <div className="text-lg font-medium">{risk?.max_risk_per_trade_pct}%</div>
              </div>
              <div>
                <div className="text-xs text-gray-500">每日最大亏损</div>
                <div className="text-lg font-medium">{risk?.max_daily_loss_pct}%</div>
              </div>
              <div>
                <div className="text-xs text-gray-500">连续亏损</div>
                <div className="text-lg font-medium">{risk?.consecutive_losses}</div>
              </div>
              <div>
                <div className="text-xs text-gray-500">冷却状态</div>
                <span className={risk?.cooldown_active ? 'badge-short' : 'badge-long'}>
                  {risk?.cooldown_active ? '冷却中' : '正常'}
                </span>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
