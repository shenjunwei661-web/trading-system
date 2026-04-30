"""
Adapter for the existing live_trading.py strategy logic.

Rather than rewriting the proven strategy, this adapter provides access
to the existing signals, positions, and state from the file-based system
via the new API.
"""

import sys
import os
import json
from datetime import datetime
from typing import Optional

EXISTING_DIR = "/Users/mac/trading-scanner"


def _read_json(filename: str) -> Optional[dict]:
    """Read a JSON file from the existing trading system."""
    path = os.path.join(EXISTING_DIR, filename)
    try:
        with open(path) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def _read_csv_lines(filename: str, max_lines: int = 50):
    """Read recent lines from a CSV file."""
    path = os.path.join(EXISTING_DIR, filename)
    try:
        with open(path) as f:
            lines = f.readlines()
        return [l.strip() for l in lines[-max_lines:]]
    except FileNotFoundError:
        return []


def get_positions_from_file() -> list[dict]:
    """Read current open positions from the existing system's positions.json."""
    data = _read_json("positions.json")
    if not data:
        return []
    if isinstance(data, list):
        return data
    return []


def get_trade_log() -> list[dict]:
    """Read trade history from the existing system's trade_log.json."""
    data = _read_json("trade_log.json")
    if not data:
        return []
    if isinstance(data, list):
        return data[-100:]  # Last 100 trades
    return []


def get_signals() -> list[dict]:
    """Read latest signals from signals.json."""
    data = _read_json("signals.json")
    if not data:
        return []
    if isinstance(data, list):
        return data[-50:]
    return []


def get_funding_snapshot() -> Optional[dict]:
    """Read latest funding rate snapshot."""
    return _read_json("fr_snapshot.json")


def get_instinct_adjustments() -> Optional[dict]:
    """Read instinct engine adjustments."""
    return _read_json("instinct_adjustments.json")


def get_recent_trades_csv(n: int = 20) -> list[dict]:
    """Parse recent trades from trades.csv."""
    lines = _read_csv_lines("trades.csv", n)
    trades = []
    for line in lines[1:]:  # Skip header
        parts = line.split(",")
        if len(parts) >= 5:
            trades.append({
                "time": parts[0],
                "symbol": parts[1],
                "side": parts[2],
                "price": parts[3],
                "pnl": parts[4] if len(parts) > 4 else "",
            })
    return trades


def get_scanner_log_tail(n: int = 50) -> list[str]:
    """Read last N lines from scanner.log."""
    path = os.path.join(EXISTING_DIR, "scanner.log")
    try:
        with open(path) as f:
            lines = f.readlines()
        return [l.strip() for l in lines[-n:]]
    except FileNotFoundError:
        return []


def get_system_status() -> dict:
    """Get combined status from the existing system."""
    positions = get_positions_from_file()
    trade_log = get_trade_log()
    signals = get_signals()
    fr = get_funding_snapshot()

    # Count today's trades
    today = datetime.utcnow().date()
    today_trades = [t for t in trade_log if isinstance(t, dict) and
                    t.get("time", "").startswith(today.strftime("%Y-%m-%d"))]
    today_pnl = sum(float(t.get("pnl", 0)) for t in today_trades if t.get("pnl"))

    return {
        "active_positions": len(positions),
        "today_trades": len(today_trades),
        "today_pnl": round(today_pnl, 2),
        "total_trades_logged": len(trade_log),
        "total_signals": len(signals),
        "funding_snapshot_available": fr is not None,
    }


def get_agent_reports() -> list[dict]:
    """Read Agent Corps reports from the reports/ directory."""
    reports_dir = os.path.join(EXISTING_DIR, "agent_corps", "reports")
    reports = []
    try:
        for fname in sorted(os.listdir(reports_dir), reverse=True)[:20]:
            path = os.path.join(reports_dir, fname)
            try:
                with open(path) as f:
                    reports.append({
                        "filename": fname,
                        "content": f.read()[:2000],
                    })
            except Exception:
                continue
    except FileNotFoundError:
        pass
    return reports
