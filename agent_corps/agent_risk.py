#!/usr/bin/env python3
"""
🛡️ 风控兵 - 持仓风险评估、资金管理
"""
import json
from datetime import datetime, timedelta
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent.parent
POSITIONS_FILE = SCRIPT_DIR / "positions.json"
TRADE_LOG_FILE = SCRIPT_DIR / "trade_log.json"
RISK_REPORT_FILE = SCRIPT_DIR / "agent_corps" / "risk_report.json"
ALERTS_FILE = SCRIPT_DIR / "oi_funding_alerts.json"

def load_positions():
    if POSITIONS_FILE.exists():
        try:
            return json.loads(POSITIONS_FILE.read_text())
        except:
            return []
    return []

def load_trade_log():
    if TRADE_LOG_FILE.exists():
        try:
            return json.loads(TRADE_LOG_FILE.read_text())
        except:
            return []
    return []

def calculate_drawdown(trades):
    """计算回撤"""
    if not trades:
        return {"max_drawdown": 0, "current_drawdown": 0, "total_pnl": 0}
    # 简化计算 - 从trade_log估算
    return {"max_drawdown": 0, "current_drawdown": 0, "total_pnl": 0}

def assess_risk():
    positions = load_positions()
    trades = load_trade_log()
    open_positions = [p for p in positions if p.get('status') == 'open']
    
    alerts = {}
    if ALERTS_FILE.exists():
        try:
            alerts = json.loads(ALERTS_FILE.read_text())
        except:
            pass
    
    # 风险评估
    risk_level = "LOW"
    warnings = []
    exposures = []
    
    # 仓位集中度
    if len(open_positions) >= 3:
        risk_level = "HIGH"
        warnings.append(f"持仓集中: {len(open_positions)} 个同时持仓")
    
    # 检查最近是否有连续亏损
    recent_trades = [t for t in trades if t.get('action') == 'CLOSE']
    if len(recent_trades) >= 3:
        recent_pnls = [t.get('pnl', 0) for t in recent_trades[-3:]]
        if all(p < 0 for p in recent_pnls):
            risk_level = "HIGH"
            warnings.append(f"连续亏损: 最近3笔均为负")
    
    # 单个仓位盈亏估算
    for p in open_positions:
        entry = float(p.get('entry_price', 0))
        stop = float(p.get('stop_loss', 0))
        if entry > 0:
            risk_pct = abs(entry - stop) / entry * 100
            exposures.append({"symbol": p['symbol'], "entry": entry, "stop": stop, "risk_pct": round(risk_pct, 2)})
    
    summary = {
        "timestamp": datetime.now().isoformat(),
        "risk_level": risk_level,
        "open_positions": len(open_positions),
        "total_trades": len(trades),
        "recent_alerts": len(alerts),
        "warnings": warnings,
        "exposures": exposures,
    }
    
    RISK_REPORT_FILE.parent.mkdir(exist_ok=True)
    RISK_REPORT_FILE.write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    
    # 打印
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 🛡️ 风控兵出动...")
    print(f"  风险等级: {risk_level}")
    if open_positions:
        print(f"  当前持仓: {len(open_positions)} 个")
        for p in open_positions:
            print(f"    {p['symbol']} @ {p.get('entry_price', '?')}")
    else:
        print(f"  当前无持仓 ✅")
    if warnings:
        print(f"  ⚠️ 告警: {'; '.join(warnings)}")
    else:
        print(f"  无风险警告 ✅")

if __name__ == "__main__":
    assess_risk()
