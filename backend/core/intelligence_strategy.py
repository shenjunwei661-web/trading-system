"""Intelligence strategy — wraps the multi-source fusion engine as a trading strategy."""

from typing import Optional
from datetime import datetime
from core.strategy import BaseStrategy, Signal
from core.intelligence.fusion_engine import intel_engine, DEFAULT_SYMBOLS


class IntelligenceStrategy(BaseStrategy):
    """Multi-source intelligence strategy.

    Aggregates signals from Binance Square, on-chain data,
    social sentiment, and news sentiment into a fused score.
    Generates trading signals when fused confidence is high.
    """

    def __init__(self, exchange: str = "binance"):
        super().__init__("固始", exchange)
        self.min_confidence = "medium"      # minimum confidence to generate signal
        self.bullish_threshold = 0.15       # fused score above this → bullish
        self.bearish_threshold = -0.15      # fused score below this → bearish
        self.last_fused: dict[str, float] = {}

    async def analyze(self, symbol: str) -> Optional[Signal]:
        """Analyze a symbol using fused intelligence data."""
        try:
            # Collect fresh intelligence data
            signals = await intel_engine.collect_all([symbol])
            signal = signals.get(symbol)
            if not signal:
                return None

            fused = signal.fused_score
            self.last_fused[symbol] = fused

            # Check confidence threshold
            levels = {"high": 0, "medium": 1, "low": 2}
            if levels.get(signal.confidence, 2) > levels.get(self.min_confidence, 1):
                return None

            # Generate trading signal
            direction = signal.direction
            if direction == "bullish" and fused >= self.bullish_threshold:
                # Build a readable reason from source breakdown
                parts = []
                for src, score in signal.source_breakdown.items():
                    label = src
                    if src == "binance_square":
                        label = "广场"
                    elif src == "onchain_whale":
                        label = "链上"
                    elif src == "social_sentiment":
                        label = "社交"
                    elif src == "news_sentiment":
                        label = "新闻"
                    if score != 0:
                        parts.append(f"{label}({score:+.2f})")

                reason = f"多源情报看多 [{', '.join(parts)}] fused={fused:+.3f}"
                return Signal(
                    symbol=symbol,
                    side="long",
                    confidence=min(1.0, fused * 2),
                    strategy_name=self.name,
                    reason=reason,
                    meta={
                        "fused_score": fused,
                        "source_breakdown": signal.source_breakdown,
                        "direction": direction,
                    },
                )

            elif direction == "bearish" and fused <= self.bearish_threshold:
                parts = []
                for src, score in signal.source_breakdown.items():
                    label = src
                    if src == "binance_square":
                        label = "广场"
                    elif src == "onchain_whale":
                        label = "链上"
                    elif src == "social_sentiment":
                        label = "社交"
                    elif src == "news_sentiment":
                        label = "新闻"
                    if score != 0:
                        parts.append(f"{label}({score:+.2f})")

                reason = f"多源情报看空 [{', '.join(parts)}] fused={fused:+.3f}"
                return Signal(
                    symbol=symbol,
                    side="short",
                    confidence=min(1.0, abs(fused) * 2),
                    strategy_name=self.name,
                    reason=reason,
                    meta={
                        "fused_score": fused,
                        "source_breakdown": signal.source_breakdown,
                        "direction": direction,
                    },
                )

            return None

        except Exception:
            return None

    async def get_params(self) -> dict:
        return {
            "min_confidence": self.min_confidence,
            "bullish_threshold": self.bullish_threshold,
            "bearish_threshold": self.bearish_threshold,
            "sources": {
                "Binance Square": {"weight": 0.8, "status": "RSS 关键词匹配"},
                "链上聪明钱": {"weight": 1.2, "status": "DexScreener"},
                "Twitter 交易博主": {"weight": 1.0, "status": "RSS 情感分析"},
                "消息面": {"weight": 1.5, "status": "CoinTelegraph+CoinDesk RSS"},
            },
        }
