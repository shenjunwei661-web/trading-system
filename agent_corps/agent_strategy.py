#!/usr/bin/env python3
"""
💡 策略研究兵 - 策略评估、参数优化建议
"""
import json
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent.parent
STRATEGY_FILE = SCRIPT_DIR / "agent_corps" / "strategy_report.json"
TRADE_LOG_FILE = SCRIPT_DIR / "trade_log.json"
POSITIONS_FILE = SCRIPT_DIR / "positions.json"

def evaluate_current_strategy():
    """评估当前策略参数"""
    live_trading_py = SCRIPT_DIR / "live_trading.py"
    params = {}
    if live_trading_py.exists():
        content = live_trading_py.read_text()
        import re
        for var in ["LEVERAGE", "MAX_POSITIONS", "POSITION_USDT", "STOP_LOSS_PCT", 
                     "TAKE_PROFIT_PCT", "MIN_OI_CHANGE_PCT", "MIN_VOLUME_USDT", "DEDUP_HOURS"]:
            m = re.search(rf"{var}\s*=\s*([\d.]+)", content)
            if m:
                params[var] = float(m.group(1))
    
    # 分析交易历史
    trades = []
    if TRADE_LOG_FILE.exists():
        try:
            trades = json.loads(TRADE_LOG_FILE.read_text())
        except:
            pass
    
    positions = []
    if POSITIONS_FILE.exists():
        try:
            positions = json.loads(POSITIONS_FILE.read_text())
        except:
            pass
    
    open_positions = [p for p in positions if p.get('status') == 'open']
    
    # 建议
    suggestions = []
    if not trades:
        suggestions.append("暂无交易记录，建议先观察信号触发频率")
    
    if params.get("MIN_OI_CHANGE_PCT", 8) > 5:
        suggestions.append(f"当前OI阈值 {params.get('MIN_OI_CHANGE_PCT', 8)}% 偏高，可考虑降至5%增加信号")
    
    if params.get("MIN_VOLUME_USDT", 5_000_000) > 1_000_000:
        suggestions.append(f"成交量门槛较高(${int(params.get('MIN_VOLUME_USDT', 0))/1e6:.0f}M)，小币机会被过滤")
    
    if params.get("MAX_POSITIONS", 2) == 2:
        suggestions.append("最大持仓2个，风险较分散，可考虑增至3个提高利用率")
    
    report = {
        "timestamp": datetime.now().isoformat(),
        "current_params": params,
        "total_trades_history": len(trades),
        "open_positions": len(open_positions),
        "suggestions": suggestions,
    }
    
    STRATEGY_FILE.parent.mkdir(exist_ok=True)
    STRATEGY_FILE.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    
    # 打印
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 💡 策略研究兵出动...")
    print(f"  当前参数: 杠杆{int(params.get('LEVERAGE', 3))}x | 仓位${int(params.get('POSITION_USDT', 15))} | 止损{params.get('STOP_LOSS_PCT', 0.03)*100:.0f}% | 止盈{params.get('TAKE_PROFIT_PCT', 0.06)*100:.0f}%")
    print(f"  OI阈值: {params.get('MIN_OI_CHANGE_PCT', 8):.0f}% | 成交量门槛: ${int(params.get('MIN_VOLUME_USDT', 5_000_000)):,}")
    print(f"  交易历史: {len(trades)} 笔")
    if suggestions:
        print(f"  💡 建议:")
        for s in suggestions:
            print(f"    · {s}")

if __name__ == "__main__":
    evaluate_current_strategy()
