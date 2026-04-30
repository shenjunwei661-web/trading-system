"""Intelligence API routes — multi-source sentiment & signal endpoints."""

from fastapi import APIRouter, HTTPException, Query
from core.intelligence.fusion_engine import intel_engine, DEFAULT_SYMBOLS

router = APIRouter(prefix="/intelligence", tags=["intelligence"])


@router.get("/status")
async def get_intel_status():
    """Return status of all intelligence collectors."""
    collectors = intel_engine.get_status()
    # Check if signal fusion has ever run
    has_signals = len(intel_engine.last_signals) > 0
    return {"collectors": collectors, "has_signals": has_signals}


@router.get("/symbols")
async def get_symbols():
    """Return default symbol list the engine scans."""
    return {"symbols": DEFAULT_SYMBOLS}


@router.post("/collect")
async def collect_all():
    """Trigger collection from all sources and return fused signals."""
    try:
        signals = await intel_engine.collect_all()
        return {
            "signals": {
                sym: {
                    "fused_score": sig.fused_score,
                    "confidence": sig.confidence,
                    "direction": sig.direction,
                    "source_breakdown": sig.source_breakdown,
                    "timestamp": sig.timestamp.isoformat(),
                }
                for sym, sig in signals.items()
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/signals")
async def get_signals(min_confidence: str = "low"):
    """Return latest fused signals, optionally filtered by confidence."""
    if min_confidence not in ("high", "medium", "low"):
        raise HTTPException(status_code=400, detail="confidence must be high/medium/low")

    if not intel_engine.last_signals:
        return {"signals": {}, "message": "No signals yet — call POST /collect first"}

    strong = intel_engine.get_strong_signals(min_confidence)
    return {
        "signals": {
            sig.symbol: {
                "fused_score": sig.fused_score,
                "confidence": sig.confidence,
                "direction": sig.direction,
                "source_breakdown": sig.source_breakdown,
                "timestamp": sig.timestamp.isoformat(),
            }
            for sig in strong
        }
    }


@router.get("/scores")
async def get_scores():
    """Return latest raw scores per symbol from each source."""
    if not intel_engine.last_signals:
        return {"scores": {}, "message": "No data yet — call POST /collect first"}

    scores: dict[str, dict] = {}
    for symbol, signal in intel_engine.last_signals.items():
        scores[symbol] = {
            **signal.source_breakdown,
            "fused": signal.fused_score,
            "direction": signal.direction,
        }
    return {"scores": scores}


# ---- Social / Twitter account config ----

@router.get("/social/accounts")
async def get_tracked_accounts():
    """Return tracked Twitter trader accounts."""
    social = intel_engine.get_source("social_sentiment")
    if not social:
        return {"accounts": []}
    return {"accounts": social.get_accounts()}


@router.put("/social/accounts")
async def update_tracked_accounts(accounts: list[dict]):
    """Update tracked Twitter trader accounts."""
    social = intel_engine.get_source("social_sentiment")
    if not social:
        raise HTTPException(status_code=404, detail="Social collector not available")
    social.set_accounts(accounts)
    return {"status": "ok", "accounts": accounts}


# ---- 拉娜实盘交易数据 ----

@router.get("/lana/trades")
async def get_lana_trades(limit: int = Query(default=50, ge=1, le=200)):
    """Get all known 拉娜 trading records from public sources."""
    from core.lana_scraper import lana_scraper
    trades = lana_scraper.get_all_trades()
    return {"trades": trades[-limit:], "total": len(trades)}


@router.get("/lana/summary")
async def get_lana_summary():
    """Get 拉娜 trading summary and strategy statistics."""
    from data.lana_trades import get_summary
    from core.lana_scraper import lana_scraper

    trade_summary = get_summary()
    scraper_stats = lana_scraper.get_stats()
    return {**trade_summary, **scraper_stats}


@router.post("/lana/scan")
async def scan_lana_trades():
    """Scan Binance Square for new 拉娜 trade mentions."""
    from core.lana_scraper import lana_scraper
    new_trades = await lana_scraper.scan_binance_square()
    return {
        "new_trades": len(new_trades),
        "trades": new_trades[-20:],
        "total_known": len(lana_scraper.get_all_trades()),
    }
