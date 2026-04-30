#!/usr/bin/env python3
"""
交易本能系统 (Trading Instincts Engine)
灵感: ECC Everything Claude Code 本能系统
功能: 根据市场状态动态调整交易参数
"""

import json
import time
import math
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

SCRIPT_DIR = Path(__file__).parent
INSTINCTS_FILE = SCRIPT_DIR / "trading_instincts.yaml"
STATE_FILE = SCRIPT_DIR / "agent_corps" / "instinct_state.json"
ADJUSTMENTS_FILE = SCRIPT_DIR / "instinct_adjustments.json"

# ============ 简易YAML解析（无依赖） ============
def parse_instincts_yaml(text):
    """解析简易格式的YAML（只支持本系统的字段格式）"""
    instincts = []
    current = None
    in_evidence = False
    in_actions = False
    in_params = False
    in_events = False
    
    for line in text.strip().split('\n'):
        line = line.rstrip()
        
        # 分隔符 = 新本能
        if line.strip() == '---':
            if current and current.get('id'):
                instincts.append(current)
            current = {
                'actions': [],
                'evidence': [],
                'params': {},
                'events': [],
            }
            in_evidence = False
            in_actions = False
            in_params = False
            in_events = False
            continue
        
        if current is None:
            continue
        
        # 字段解析
        stripped = line.strip()
        
        if stripped.startswith('#'):
            continue
        
        # 跟踪数组状态
        if stripped == 'actions:':
            in_actions = True
            in_evidence = False
            in_params = False
            in_events = False
            continue
        elif stripped == 'evidence:':
            in_evidence = True
            in_actions = False
            in_params = False
            in_events = False
            continue
        elif stripped == 'params:':
            in_params = True
            in_actions = False
            in_evidence = False
            in_events = False
            continue
        elif stripped == 'events:':
            in_events = True
            in_actions = False
            in_params = False
            in_evidence = False
            continue
        
        # 简单键值对
        if ':' in stripped and not stripped.startswith('- '):
            key, _, val = stripped.partition(':')
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            
            if in_params:
                # 移除行内注释
                val = val.split('#')[0].strip()
                current.setdefault('params', {})[key] = _try_cast(val)
            elif key in ('id', 'name', 'trigger', 'domain', 'source', 'reason'):
                if key == 'id':
                    current[key] = val
                elif key in ('trigger', 'name', 'domain', 'source'):
                    current[key] = val
                else:
                    current.setdefault('last_action', {})[key] = val
            elif key in ('confidence', 'step', 'max_steps', 'silence_threshold',
                         'burst_threshold', 'loss_count', 'volatility_threshold',
                         'drawdown_threshold', 'growth_threshold', 'check_hours',
                         'idle_scans', 'signal_count_needed'):
                current.setdefault('params', {})[key] = _try_cast(val)
        
        # 列表项 (actions 和 evidence)
        elif stripped.startswith('- '):
            item = stripped[2:].strip()
            if in_actions:
                # 解析 action 字典
                action = _parse_action_line(item)
                if action:
                    current.setdefault('actions', []).append(action)
            elif in_evidence:
                current.setdefault('evidence', []).append(item)
            elif in_events:
                current.setdefault('events', []).append(item.strip('"'))
    
    # 最后一个
    if current and current.get('id'):
        instincts.append(current)
    
    return instincts


def _try_cast(val):
    """尝试转换字符串到数字/布尔"""
    if val == '':
        return val
    try:
        return int(val)
    except:
        pass
    try:
        return float(val)
    except:
        pass
    if val.lower() == 'true':
        return True
    if val.lower() == 'false':
        return False
    return val


def _parse_action_line(text):
    """解析action行, 如 'target: MIN_OI_CHANGE_PCT, mode: subtract, value: 1.0, min: 3.0'"""
    action = {}
    for pair in text.split(','):
        if ':' in pair:
            k, _, v = pair.partition(':')
            action[k.strip()] = _try_cast(v.strip())
    return action if action.get('target') else None


# ============ 本能引擎 ============
class InstinctEngine:
    def __init__(self):
        self.instincts = []
        self.state = self._load_state()
        self._load_instincts()
    
    def _load_state(self):
        """加载持久化状态"""
        STATE_FILE.parent.mkdir(exist_ok=True)
        if STATE_FILE.exists():
            try:
                return json.loads(STATE_FILE.read_text())
            except:
                pass
        return {
            "scan_count": 0,
            "signal_count": 0,
            "signals_last_hour": [],         # [(timestamp, symbol), ...]
            "scan_silent_streak": 0,          # 连续零信号次数
            "idle_scan_streak": 0,            # 空仓连续扫描次数
            "consecutive_losses": 0,
            "peak_balance": 65.0,
            "start_balance": 65.0,
            "current_balance": 65.0,
            "total_trades": 0,
            "total_pnl": 0.0,
            "active_adjustments": {},         # 当前生效的调整 {target: (mode, value, instinct_id)}
            "instinct_steps": {},              # 各本能当前步数 {id: step_count}
            "instinct_last_fired": {},         # 各本能最后触发时间
            "cooldown_until": None,
            "last_reset": datetime.now().isoformat(),
        }
    
    def _save_state(self):
        STATE_FILE.write_text(json.dumps(self.state, indent=2, ensure_ascii=False))
    
    def _load_instincts(self):
        """加载本能定义"""
        if INSTINCTS_FILE.exists():
            text = INSTINCTS_FILE.read_text()
            self.instincts = parse_instincts_yaml(text)
    
    def _has_event_today(self, event_name):
        """检查是否有经济事件（简化版：关键字匹配当前时间）"""
        # 检查当前时间是否在已知事件日期附近
        now = datetime.now()
        # 简单事件日历（后续可扩展）
        EVENT_CALENDAR = {
            "FOMC": ["2026-04-28", "2026-04-29", "2026-06-10", "2026-06-11"],
        }
        today = now.strftime("%Y-%m-%d")
        event_dates = EVENT_CALENDAR.get(event_name.upper(), [])
        if today in event_dates:
            return True
        
        # 也可通过事件名称关键字匹配
        # 后续可集成经济日历API
        return False
    
    def _get_btc_volatility(self):
        """获取BTC 1小时波动率（简化版）"""
        try:
            import requests
            resp = requests.get(
                'https://fapi.binance.com/fapi/v1/klines',
                params={'symbol': 'BTCUSDT', 'interval': '1h', 'limit': 2},
                timeout=10
            )
            data = resp.json()
            if data and len(data) >= 2:
                high = float(data[-1][2])
                low = float(data[-1][3])
                close_prev = float(data[-2][4])
                volatility = max(
                    (high - low) / close_prev,
                    abs(high - close_prev) / close_prev,
                    abs(low - close_prev) / close_prev
                ) * 100
                return volatility
        except:
            pass
        return None
    
    def update_scan_result(self, signals_count, has_open_positions=False):
        """每次扫描后调用，更新统计"""
        s = self.state
        s["scan_count"] = s.get("scan_count", 0) + 1
        
        if signals_count == 0:
            s["scan_silent_streak"] = s.get("scan_silent_streak", 0) + 1
        else:
            s["scan_silent_streak"] = 0
            # 记录信号
            signals_hour = s.get("signals_last_hour", [])
            now = time.time()
            signals_hour.append((now, signals_count))
            # 清理1小时前的记录
            signals_hour = [x for x in signals_hour if now - x[0] < 3600]
            s["signals_last_hour"] = signals_hour
        
        if not has_open_positions:
            s["idle_scan_streak"] = s.get("idle_scan_streak", 0) + 1
        else:
            s["idle_scan_streak"] = 0
        
        self._save_state()
    
    def update_balance(self, balance):
        """更新余额追踪"""
        s = self.state
        s["current_balance"] = balance
        s["peak_balance"] = max(s.get("peak_balance", balance), balance)
        self._save_state()
    
    def record_loss(self):
        """记录一笔亏损"""
        s = self.state
        s["consecutive_losses"] = s.get("consecutive_losses", 0) + 1
        s["total_trades"] = s.get("total_trades", 0) + 1
        self._save_state()
    
    def record_win(self):
        """记录一笔盈利"""
        s = self.state
        s["consecutive_losses"] = 0
        s["total_trades"] = s.get("total_trades", 0) + 1
        self._save_state()
    
    def evaluate(self) -> dict:
        """
        评估所有本能，返回参数调整建议
        返回: {
            'adjustments': {target: new_value, ...},
            'fired': [instinct_id, ...],
            'messages': [str, ...],
        }
        """
        s = self.state
        now = time.time()
        adjustments = {}
        fired = []
        messages = []
        
        for instinct in self.instincts:
            iid = instinct['id']
            params = instinct.get('params', {})
            
            # 检查冷却(同一本能至少5分钟后再触发)
            last_fired = s.get("instinct_last_fired", {}).get(iid, 0)
            if last_fired and now - last_fired < 300:
                continue
            
            # 检查最大步数
            step_count = s.get("instinct_steps", {}).get(iid, 0)
            max_steps_override = instinct.get('params', {}).get('max_steps', 99)
            if isinstance(max_steps_override, int) and step_count >= max_steps_override:
                continue
            
            # ---- 评估各本能触发条件 ----
            triggered = False
            
            if iid == 'signal-drought':
                silence = s.get("scan_silent_streak", 0)
                threshold = params.get('silence_threshold', 200)
                if silence >= threshold:
                    triggered = True
                    msg = f"🧠 [本能] 信号干旱: 连续{silence}次无信号，放松参数"
            
            elif iid == 'signal-burst':
                signals_hour = s.get("signals_last_hour", [])
                total_signals = sum(x[1] for x in signals_hour)
                threshold = params.get('burst_threshold', 3)
                if total_signals >= threshold:
                    triggered = True
                    msg = f"🧠 [本能] 信号爆发: 1小时内{total_signals}个信号，加仓!"
            
            elif iid == 'consecutive-loss':
                losses = s.get("consecutive_losses", 0)
                threshold = params.get('loss_count', 2)
                if losses >= threshold:
                    triggered = True
                    msg = f"🧠 [本能] 连亏响应: 连续{losses}笔亏损，提升冷却+缩小仓位"
            
            elif iid == 'volatility-surge':
                vol = self._get_btc_volatility()
                threshold = params.get('volatility_threshold', 3.0)
                if vol is not None and vol >= threshold:
                    triggered = True
                    msg = f"🧠 [本能] 波动预警: BTC波动{vol:.1f}%，加速扫描+放宽止损"
            
            elif iid == 'drawdown-protection':
                peak = s.get("peak_balance", 65.0)
                current = s.get("current_balance", 65.0)
                if peak > 0:
                    dd = (peak - current) / peak * 100
                    threshold = params.get('drawdown_threshold', 10.0)
                    if dd >= threshold:
                        triggered = True
                        msg = f"🧠 [本能] 回撤保护: 回撤{dd:.1f}%，缩小仓位!"
            
            elif iid == 'balance-growth':
                start = s.get("start_balance", 65.0)
                current = s.get("current_balance", 65.0)
                if start > 0:
                    growth = (current - start) / start * 100
                    threshold = params.get('growth_threshold', 10.0)
                    if growth >= threshold:
                        triggered = True
                        msg = f"🧠 [本能] 余额增长: 增长{growth:.1f}%，加码复利!"
            
            elif iid == 'event-awareness':
                for event in instinct.get('events', []):
                    if self._has_event_today(event):
                        triggered = True
                        msg = f"🧠 [本能] 大事件模式: {event}进行中，加强监控!"
                        break
            
            elif iid == 'zero-position-anxiety':
                idle = s.get("idle_scan_streak", 0)
                idle_threshold = params.get('idle_scans', 50)
                signals_hour = s.get("signals_last_hour", [])
                total_signals = sum(x[1] for x in signals_hour)
                signal_needed = params.get('signal_count_needed', 2)
                
                if idle >= idle_threshold and total_signals >= signal_needed:
                    triggered = True
                    msg = f"🧠 [本能] 空仓焦虑: 空仓{idle}次扫描但有{total_signals}个信号，放松参数"
            
            if not triggered:
                continue
            
            # ---- 执行行动 ----
            step = params.get('step', 1)
            new_step_count = step_count + 1
            cum_adj = s.setdefault("cumulative_adjustments", {})
            
            for action in instinct.get('actions', []):
                target = action.get('target')
                mode = action.get('mode')
                value = action.get('value', 0)
                
                if not target:
                    continue
                
                current = cum_adj.get(target, 0)
                
                if mode == 'add':
                    cum_adj[target] = current + value
                elif mode == 'subtract':
                    cum_adj[target] = current - value
                elif mode == 'multiply':
                    cum_adj[target] = current * value if current != 0 else value
                elif mode == 'set':
                    cum_adj[target] = value
                
                adjustments[target] = cum_adj[target]
            
            # 更新状态
            s.setdefault("instinct_steps", {})[iid] = new_step_count
            s.setdefault("instinct_last_fired", {})[iid] = now
            s.setdefault("active_adjustments", {})
            for action in instinct.get('actions', []):
                target = action.get('target')
                if target:
                    s["active_adjustments"][target] = {
                        'instinct': iid,
                        'mode': action.get('mode'),
                        'value': action.get('value'),
                        'fired_at': datetime.now().isoformat(),
                    }
            
            fired.append(iid)
            messages.append(msg)
            self._save_state()
        
        # 写入调整文件供 live_trading.py 读取
        ADJUSTMENTS_FILE.parent.mkdir(exist_ok=True)
        ADJUSTMENTS_FILE.write_text(json.dumps({
            'adjustments': adjustments,
            'fired': fired,
            'messages': messages,
            'updated_at': datetime.now().isoformat(),
        }, indent=2, ensure_ascii=False))
        
        return {
            'adjustments': adjustments,
            'fired': fired,
            'messages': messages,
        }
    
    def get_adjustments(self) -> dict:
        """获取当前所有生效的调整"""
        if ADJUSTMENTS_FILE.exists():
            try:
                return json.loads(ADJUSTMENTS_FILE.read_text())
            except:
                pass
        return {'adjustments': {}, 'fired': [], 'messages': []}
    
    def get_summary(self) -> str:
        """获取可读的本能状态摘要"""
        adj = self.get_adjustments()
        s = self.state
        
        lines = []
        lines.append(f"📊 本能系统状态")
        lines.append(f"   扫描: {s.get('scan_count', 0)}次 | 沉默连击: {s.get('scan_silent_streak', 0)}次")
        lines.append(f"   余额: ${s.get('current_balance', 0):.2f} (峰值: ${s.get('peak_balance', 0):.2f})")
        
        signals_hour = s.get("signals_last_hour", [])
        total = sum(x[1] for x in signals_hour)
        lines.append(f"   1h信号: {total}个 | 空仓扫描: {s.get('idle_scan_streak', 0)}次")
        
        if adj.get('fired'):
            lines.append(f"   已触发本能: {', '.join(adj['fired'])}")
        else:
            lines.append(f"   无活跃本能触发")
        
        if adj.get('adjustments'):
            lines.append(f"   生效调整:")
            for target, val in adj['adjustments'].items():
                lines.append(f"     {target}: {val}")
        
        return '\n'.join(lines)


# ============ 独立测试 ============
if __name__ == '__main__':
    engine = InstinctEngine()
    print("=== 本能系统加载 === ")
    print(f"加载 {len(engine.instincts)} 条本能:")
    for i in engine.instincts:
        print(f"  - {i['id']}: {i.get('name', '')} (置信度: {i.get('params', {}).get('confidence', i.get('confidence', 0))})")
    
    print("\n=== 模拟扫描50次无信号 ===")
    for _ in range(50):
        engine.update_scan_result(0, has_open_positions=True)
    
    result = engine.evaluate()
    if result['fired']:
        for msg in result['messages']:
            print(f"  {msg}")
    else:
        print("  无本能触发")
    
    print("\n=== 继续扫描到触发干旱 ===")
    for _ in range(160):
        engine.update_scan_result(0, has_open_positions=True)
    
    result = engine.evaluate()
    if result['fired']:
        for msg in result['messages']:
            print(f"  {msg}")
        print(f"  调整: {result['adjustments']}")
    
    print("\n=== 当前状态摘要 ===")
    print(engine.get_summary())
