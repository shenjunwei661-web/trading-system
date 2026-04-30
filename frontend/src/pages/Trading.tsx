import { useState, useEffect } from 'react';
import { useQuery } from '@tanstack/react-query';
import { market as marketApi, trading as tradingApi, portfolio as portfolioApi } from '../services/api';
import KlineChart from '../components/Charts/KlineChart';
import OrderBookChart from '../components/Charts/OrderBookChart';
import PriceText from '../components/Common/PriceText';
import Loading from '../components/Common/Loading';
import type { Kline, OrderBookLevel, Position, Order } from '../types';

export default function Trading() {
  const [symbol, setSymbol] = useState('BTC/USDT');
  const [orderSide, setOrderSide] = useState<'long' | 'short'>('long');
  const [orderType, setOrderType] = useState('market');
  const [quantity, setQuantity] = useState('');
  const [price, setPrice] = useState('');
  const [leverage, setLeverage] = useState('3');
  const [orderResult, setOrderResult] = useState<string | null>(null);
  const [klines, setKlines] = useState<Kline[]>([]);
  const [bids, setBids] = useState<OrderBookLevel[]>([]);
  const [asks, setAsks] = useState<OrderBookLevel[]>([]);
  const [positions, setPositions] = useState<Position[]>([]);
  const [openOrders, setOpenOrders] = useState<any[]>([]);
  const [fundingRate, setFundingRate] = useState<number | null>(null);
  const [ticker, setTicker] = useState<any>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const { isLoading: klinesLoading } = useQuery({
    queryKey: ['trading-klines', symbol],
    queryFn: async () => {
      const data = await marketApi.getKlines(symbol, '15m', 150);
      setKlines(data);
      return data;
    },
    refetchInterval: 30000,
  });

  const { isLoading: depthLoading } = useQuery({
    queryKey: ['depth', symbol],
    queryFn: async () => {
      const data = await marketApi.getDepth(symbol);
      setBids(data.bids || []);
      setAsks(data.asks || []);
      return data;
    },
    refetchInterval: 10000,
  });

  const { isLoading: positionsLoading } = useQuery({
    queryKey: ['trading-positions'],
    queryFn: () => portfolioApi.getPositions().then(setPositions),
    refetchInterval: 10000,
  });

  const { isLoading: ordersLoading } = useQuery({
    queryKey: ['open-orders'],
    queryFn: () => tradingApi.cancelOrder('binance', symbol, '').catch(() => []),
  });

  // Fetch ticker + funding
  useEffect(() => {
    const fetchData = async () => {
      try {
        const t = await marketApi.getTicker(symbol);
        setTicker(t);
        const fr = await marketApi.getFundingRate(symbol);
        setFundingRate(fr?.funding_rate ?? null);
      } catch {}
    };
    fetchData();
    const interval = setInterval(fetchData, 10000);
    return () => clearInterval(interval);
  }, [symbol]);

  const handlePlaceOrder = async () => {
    setIsSubmitting(true);
    setOrderResult(null);
    try {
      const result = await tradingApi.placeOrder({
        exchange: 'binance',
        symbol,
        side: orderSide,
        order_type: orderType,
        quantity: parseFloat(quantity),
        price: orderType === 'limit' ? parseFloat(price) : undefined,
        leverage: parseInt(leverage),
      });
      setOrderResult(`✅ 订单已提交: ${result.order_id}`);
      setQuantity('');
      setPrice('');
    } catch (err: any) {
      setOrderResult(`❌ 下单失败: ${err.message}`);
    } finally {
      setIsSubmitting(false);
    }
  };

  const currentPrice = ticker?.last ?? 0;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">交易</h1>
        <div className="flex items-center gap-3">
          <select value={symbol} onChange={(e) => setSymbol(e.target.value)} className="w-40">
            <option>BTC/USDT</option>
            <option>ETH/USDT</option>
            <option>SOL/USDT</option>
            <option>BNB/USDT</option>
            <option>DOGE/USDT</option>
          </select>
          <div className="text-right">
            <div className="text-xs text-gray-500">当前价格</div>
            <div className="text-xl font-bold">${currentPrice.toFixed(2)}</div>
          </div>
          {fundingRate != null && (
            <div className="text-right">
              <div className="text-xs text-gray-500">资金费率</div>
              <PriceText value={fundingRate * 100} suffix="%" decimals={4} />
            </div>
          )}
        </div>
      </div>

      <div className="grid grid-cols-3 gap-4">
        {/* Chart */}
        <div className="col-span-2">
          {klinesLoading ? <Loading text="加载K线..." /> : <KlineChart data={klines} height={500} />}
        </div>

        {/* Order Form */}
        <div className="card">
          <div className="card-header">下单</div>

          {/* Side toggle */}
          <div className="flex rounded-lg overflow-hidden mb-4">
            <button
              onClick={() => setOrderSide('long')}
              className={`flex-1 py-2 text-sm font-medium transition-colors ${
                orderSide === 'long' ? 'bg-accent-green text-white' : 'bg-surface-300 text-gray-400'
              }`}
            >开多</button>
            <button
              onClick={() => setOrderSide('short')}
              className={`flex-1 py-2 text-sm font-medium transition-colors ${
                orderSide === 'short' ? 'bg-accent-red text-white' : 'bg-surface-300 text-gray-400'
              }`}
            >开空</button>
          </div>

          {/* Order type */}
          <div className="space-y-3">
            <div>
              <label className="text-xs text-gray-500 block mb-1">订单类型</label>
              <select value={orderType} onChange={(e) => setOrderType(e.target.value)}>
                <option value="market">市价单</option>
                <option value="limit">限价单</option>
              </select>
            </div>

            <div>
              <label className="text-xs text-gray-500 block mb-1">数量</label>
              <input
                type="number"
                value={quantity}
                onChange={(e) => setQuantity(e.target.value)}
                placeholder="0.001"
                step="0.001"
              />
            </div>

            {orderType === 'limit' && (
              <div>
                <label className="text-xs text-gray-500 block mb-1">价格</label>
                <input
                  type="number"
                  value={price}
                  onChange={(e) => setPrice(e.target.value)}
                  placeholder={currentPrice.toString()}
                  step="0.01"
                />
              </div>
            )}

            <div>
              <label className="text-xs text-gray-500 block mb-1">杠杆</label>
              <select value={leverage} onChange={(e) => setLeverage(e.target.value)}>
                {[1, 2, 3, 5, 10].map((l) => (
                  <option key={l} value={l}>{l}x</option>
                ))}
              </select>
            </div>

            {quantity && currentPrice > 0 && (
              <div className="text-xs text-gray-500 py-2 border-t border-surface-300">
                预估价值: ${(parseFloat(quantity || '0') * currentPrice).toFixed(2)}
              </div>
            )}

            <button
              onClick={handlePlaceOrder}
              disabled={isSubmitting || !quantity}
              className={`w-full py-3 rounded-lg font-medium text-white transition-colors ${
                orderSide === 'long'
                  ? 'bg-accent-green hover:bg-green-600 disabled:bg-gray-600'
                  : 'bg-accent-red hover:bg-red-600 disabled:bg-gray-600'
              }`}
            >
              {isSubmitting ? '提交中...' : `${orderSide === 'long' ? '买入' : '卖出'} / 开${orderSide === 'long' ? '多' : '空'}`}
            </button>

            {orderResult && (
              <div className={`text-xs p-2 rounded ${orderResult.startsWith('✅') ? 'bg-green-900/30 text-accent-green' : 'bg-red-900/30 text-accent-red'}`}>
                {orderResult}
              </div>
            )}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Order Book */}
        <div>
          {depthLoading ? <Loading text="加载订单簿..." /> : (
            <div className="card">
              <div className="card-header">订单簿 - {symbol}</div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <div className="text-xs text-accent-green font-medium mb-1">买盘 (Bids)</div>
                  <div className="space-y-0.5">
                    {bids.slice(0, 10).map((b, i) => (
                      <div key={i} className="flex justify-between text-xs">
                        <span className="text-accent-green">${b.price.toFixed(2)}</span>
                        <span className="text-gray-400">{b.amount.toFixed(4)}</span>
                      </div>
                    ))}
                  </div>
                </div>
                <div>
                  <div className="text-xs text-accent-red font-medium mb-1">卖盘 (Asks)</div>
                  <div className="space-y-0.5">
                    {asks.slice(0, 10).map((a, i) => (
                      <div key={i} className="flex justify-between text-xs">
                        <span className="text-accent-red">${a.price.toFixed(2)}</span>
                        <span className="text-gray-400">{a.amount.toFixed(4)}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Positions */}
        <div className="card">
          <div className="card-header">当前持仓</div>
          {positions.length === 0 ? (
            <div className="text-center py-6 text-gray-500 text-sm">暂无持仓</div>
          ) : (
            <div className="space-y-2">
              {positions.map((p, i) => (
                <div key={i} className="flex justify-between items-center py-2 border-b border-surface-300 last:border-0">
                  <div>
                    <div className="font-medium text-sm">{p.symbol}</div>
                    <div className="flex gap-2 text-xs text-gray-500">
                      <span className={p.side === 'long' ? 'badge-long' : 'badge-short'}>{p.side.toUpperCase()}</span>
                      <span>{p.leverage}x</span>
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-sm">{p.quantity}</div>
                    <PriceText value={p.unrealized_pnl} prefix="$" />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
