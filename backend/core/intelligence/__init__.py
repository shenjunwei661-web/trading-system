"""Multi-source intelligence engine for trading signals.

Collects data from Binance Square, on-chain whales, Twitter/X, and news
sentiment, then fuses them into actionable trading signals.
"""

from core.intelligence.fusion_engine import FusionEngine, IntelligenceSignal

intel_engine = FusionEngine()
