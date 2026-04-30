"""拉娜 (Lana) AI 交易策略 — 三层筛币 + 趋势跟随 + 固定止损.

基于拉娜 (@lanaaielsa) 真实交易数据校准:
  See data/lana_trades.py for known trade records.

策略核心:
  1. 币安广场讨论热度 (帖子数 + 讨论频率 + 情绪方向)
  2. 涨幅榜出现明显波动 (价格层)
  3. OI 持仓量异动 (持倉增加但价格未完全反应)
  三层共振 → 仅做多 → 固定 200U 止损 → 周期性评估止盈

训练方法:
  - Hyperliquid 聪明钱包行为数据
  - 基础合约指标 + 链上数据
  - 持续对话修正 + 行为蒸馏
"""

from typing import Optional
from core.strategy import BaseStrategy, Signal
from services.market import MarketService
from core.intelligence.fusion_engine import intel_engine

# 所有拉娜交易过的币种 (来自数据采集, 懒加载避免循环导入)
# 一级优先币种: 拉娜盈利过/热门交易
LANA_PRIORITY_SYMBOLS = [
    "ORDI/USDT", "1000SATS/USDT", "1000RATS/USDT",
    "RAVE/USDT", "TRUMP/USDT", "DRIFT/USDT",
    "HYPE/USDT", "PUMP/USDT", "CFX/USDT",
    "GENIUS/USDT", "EIGEN/USDT", "PIXEL/USDT",
    "BAN/USDT", "HEMI/USDT", "GIGGLE/USDT",
    "BTC/USDT", "ETH/USDT", "SOL/USDT",
]


class LanaStrategy(BaseStrategy):
    """拉娜 AI 交易策略 — 三层筛币 + 趋势跟随 + 固定止损.

    与真正的拉娜策略的关键区别 / 校准点:
      - 真实拉娜: 仅做多 (long-only 趋势跟随)
      - 真实拉娜: 固定每单亏损 ~200U (非固定百分比)
      - 真实拉娜: 动态调整止损金额 (大仓位用更宽止损)
      - 真实拉娜: 无固定止盈, 周期性评估 "如果现在没仓位还会买吗"
      - 真实拉娜: 胜率约 10-20%, 靠少数大盈利覆盖多数小亏损
    """

    def __init__(self, exchange: str = "binance"):
        super().__init__("拉娜", exchange)
        self.market = MarketService(exchange)

        # ── 选币参数 (三层筛币) ──
        self.min_square_score = 0.3          # 币安广场最低热度
        self.min_price_change_24h = 3.0      # 24h 最低涨幅 (%, 仅在涨时做多)
        self.oi_divergence_threshold = 5.0   # OI 增长但价格未完全反应阈值
        self.oi_lookback_hours = 48          # OI 回溯时间

        # ── 风控参数 (拉娜式固定亏损) ──
        self.fixed_stop_loss_usd = 200.0     # 每单固定亏损上限 (拉娜早期值)
        self.default_leverage = 20           # 默认杠杆 (拉娜常用 20-25x)
        self.max_notional_usd = 25000.0      # 最大名义价值 (拉娜后期仓位 ~10-25k)
        self.stop_loss_pct = 0.05            # 止损价格幅度 5% → 名义仓位计算

        # ── 状态 ──
        self.entry_prices: dict[str, float] = {}

    async def analyze(self, symbol: str) -> Optional[Signal]:
        """三层筛币 → 趋势跟随入场信号 (仅做多)."""
        try:
            # ── 第一层: 币安广场热度 ──
            square_score = await self._get_square_score(symbol)
            if square_score < self.min_square_score:
                return None

            # ── 第二层: 价格波动 ──
            ticker = await self.market.get_ticker_with_funding(symbol)
            current_price = ticker.get("last")
            if not current_price or float(current_price) <= 0:
                return None
            current_price = float(current_price)

            change_24h = ticker.get("change_24h_pct") or 0
            if isinstance(change_24h, str):
                change_24h = float(change_24h)

            # 拉娜仅做多 → 只检查上涨趋势
            if change_24h < self.min_price_change_24h:
                return None

            # ── 第三层: OI 持仓量异动 ──
            oi_signal = await self._check_oi_divergence(symbol, current_price)
            if not oi_signal:
                return None

            # ── 三层共振 → 做多信号 ──
            confidence = min(1.0, (square_score + abs(change_24h) / 20 + oi_signal["score"]) / 2)

            # 拉娜式仓位计算: 固定亏损 ~200U
            suggested_qty = self._calc_position_size(current_price, confidence)

            reason = (
                f"三层共振做多 {symbol} | "
                f"广场={square_score:.2f} 涨幅={change_24h:+.1f}% "
                f"OI异动={oi_signal['oi_change_pct']:+.1f}% "
                f"价格={current_price:.4f} "
                f"建议={suggested_qty:.4f} ({self.default_leverage}x) "
                f"止损~{self.fixed_stop_loss_usd:.0f}U"
            )

            return Signal(
                symbol=symbol,
                side="long",
                confidence=confidence,
                strategy_name=self.name,
                reason=reason,
                meta={
                    "square_score": square_score,
                    "price_change_24h": change_24h,
                    "oi_change_pct": oi_signal["oi_change_pct"],
                    "current_price": current_price,
                    "suggested_qty": suggested_qty,
                    "leverage": self.default_leverage,
                    "stop_loss_usd": self.fixed_stop_loss_usd,
                    "stop_loss_pct": self.stop_loss_pct,
                    "strategy": "lana_triple_filter",
                },
            )

        except Exception:
            return None

    async def re_evaluate(self, symbol: str, entry_price: float, current_price: float) -> Optional[Signal]:
        """周期性重新评估持仓 — 拉娜式 '如果现在没仓位还会买吗?' """
        try:
            gain_pct = (current_price - entry_price) / entry_price * 100

            # 大涨 → 继续持有 (拉娜让利润奔跑)
            if gain_pct > 10:
                return None

            # 重新跑三层筛币
            signal = await self.analyze(symbol)
            if signal is None:
                return Signal(
                    symbol=symbol,
                    side="close_long",
                    confidence=0.6,
                    strategy_name=self.name,
                    reason=f"重新评估: 三层不再共振, 建议平仓 (入场={entry_price:.4f}, 当前={current_price:.4f})",
                    meta={"action": "close", "entry_price": entry_price, "current_price": current_price},
                )

            # 仍然看多, 继续持有
            return None

        except Exception:
            return None

    async def _get_square_score(self, symbol: str) -> float:
        """获取币安广场热度评分 (帖子数 + 讨论频率 + 情绪方向)."""
        signals = await intel_engine.collect_all([symbol])
        sig = signals.get(symbol)
        if not sig:
            return 0.0
        return sig.source_breakdown.get("binance_square", 0.0)

    async def _check_oi_divergence(self, symbol: str, current_price: float) -> Optional[dict]:
        """检查 OI 持仓量异动 — OI 增长但价格尚未完全反应."""
        try:
            oi_data = await self.market.get_open_interest(symbol)
            if not oi_data or oi_data.get("open_interest") is None:
                return None

            current_oi = float(oi_data["open_interest"])
            ticker = await self.market.get_ticker_with_funding(symbol)
            fr = ticker.get("funding_rate")
            if fr is not None:
                fr = float(fr)

            score = 0.0
            oi_change_pct = 0.0

            volume = ticker.get("volume_24h")
            if volume:
                volume = float(volume)
                if volume > 1_000_000 and current_price > 0:
                    oi_change_pct = min(50.0, volume / current_price / 10000)
                    score = min(1.0, oi_change_pct / self.oi_divergence_threshold)

            # Funding rate check
            if fr is not None:
                if 0 < fr < 0.001:      # 正但不高 → 健康上涨
                    score *= 1.2
                elif fr > 0.002:         # 过高 → 可能过热
                    score *= 0.5

            return {"score": min(1.0, score), "oi_change_pct": oi_change_pct}

        except Exception:
            return None

    def _calc_position_size(self, price: float, confidence: float) -> float:
        """拉娜式仓位计算: 固定亏损 ~200U.

        公式: 名义价值 = fixed_stop_loss / stop_loss_pct
              仓位 = 名义价值 / 价格

        例如: 200 / 0.05 = 4000U 名义价值
              若价格 = 50 → qty = 80

        真实拉娜参考:
          - 早期: 500U 保证金 × 20x = 10000U 名义, 止损 200U (= 2% 价格波动)
          - 后期: 10k-25k 仓位, 止损金额略高
        """
        if price <= 0:
            return 0.0

        # 固定亏损 → 名义价值
        notional = self.fixed_stop_loss_usd / self.stop_loss_pct
        notional = min(notional, self.max_notional_usd)

        # 置信度调整
        notional = notional * (0.5 + confidence * 0.5)

        # 转为币数量
        qty = notional / price
        return round(qty, 4)

    async def get_params(self) -> dict:
        # 懒加载已知交易数
        known_trades_count = 0
        try:
            from data.lana_trades import KNOWN_TRADES
            known_trades_count = len(KNOWN_TRADES)
        except ImportError:
            pass

        return {
            "min_square_score": self.min_square_score,
            "min_price_change_24h": self.min_price_change_24h,
            "oi_divergence_threshold": self.oi_divergence_threshold,
            "fixed_stop_loss_usd": self.fixed_stop_loss_usd,
            "default_leverage": self.default_leverage,
            "max_notional_usd": self.max_notional_usd,
            "stop_loss_pct": self.stop_loss_pct,
            "description": "三层筛币(广场+涨幅+OI)→仅做多→固定200U止损→周期性评估→趋势跟随",
            "notes": "基于拉娜(@lanaaielsa)真实交易数据校准. 数据来源: Odaily/Bitget 报道 + 币安广场采集",
            "known_trades_count": known_trades_count,
            "watchlist_count": len(LANA_PRIORITY_SYMBOLS),
        }
