#!/usr/bin/env python3
"""
实盘交易系统 v2 - 融合顶级开源项目精华
核心策略: 费率转负 + OI持续放大 (保留原有优势)
风控体系: Freqtrade风格多层风控 + ATR动态止损 + 追踪止损
仓位管理: 动态余额比例 + 复利模式
信号确认: 多重过滤开仓前checklist
"""
import requests
import json
import os
import time
import hmac
import hashlib
import math
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

# ============ 本能系统 (交易直觉) ============
try:
    from trading_instincts import InstinctEngine
    INSTINCT_ENGINE = InstinctEngine()
    INSTINCTS_ACTIVE = True
except Exception as e:
    print(f"[WARNING] 本能系统加载失败: {e}")
    INSTINCT_ENGINE = None
    INSTINCTS_ACTIVE = False

# ============ 网络代理 ============
os.environ.setdefault('http_proxy', 'http://127.0.0.1:7890')
os.environ.setdefault('https_proxy', 'http://127.0.0.1:7890')
os.environ.setdefault('HTTP_PROXY', 'http://127.0.0.1:7890')
os.environ.setdefault('HTTPS_PROXY', 'http://127.0.0.1:7890')

# ============ 路径 ============
SCRIPT_DIR = Path(__file__).parent
ENV_FILE = SCRIPT_DIR / ".env.oi"
POSITIONS_FILE = SCRIPT_DIR / "positions.json"
TRADES_FILE = SCRIPT_DIR / "trades.csv"
TRADE_LOG_FILE = SCRIPT_DIR / "trade_log.json"
ALERT_HISTORY_FILE = SCRIPT_DIR / "oi_funding_alerts.json"
FR_SNAPSHOT_FILE = SCRIPT_DIR / "fr_snapshot.json"
STATE_FILE = SCRIPT_DIR / "agent_corps" / "trading_state.json"

BINANCE_API = "https://fapi.binance.com"

# ============ 交易参数 (融合 Paul Wei/BTC-Trading-Since-2020 精华) ============
# --- Paul Wei 核心原则 ---
# 1. 81%限价单进场 → 等价格来，不追涨
# 2. 分批建仓 → 跌了加仓，越跌越买
# 3. BTC主导 → 99%仓位是BTC
# 4. 耐心持有 → 持仓数天而非数小时
# 5. 市价单出场 → 果断，不犹豫

# --- 核心策略 ---
LEVERAGE = 3
MAX_POSITIONS = 2
MIN_OI_CHANGE_PCT = 8          # OI最小涨幅%
MIN_VOLUME_USDT = 5_000_000    # 最小成交量
DEDUP_HOURS = 24               # 去重时间

# --- Paul Wei 风格：限价单进场 (不追涨) ---
USE_LIMIT_ENTRY = True         # 用限价单进场 (Paul Wei 81%都是限价单)
LIMIT_ENTRY_OFFSET = 0.003     # 挂单低于现价0.3% (等价格回调到我们)
LIMIT_ORDER_TIMEOUT = 120      # 限价单120秒没成交则撤单重试

# --- Paul Wei 风格：分批建仓 (Scale-in) ---
USE_SCALE_IN = True            # 启用分批建仓
SCALE_IN_TRANCHES = [
    (0.60, 0.000),    # 第一笔: 60%仓位，现价进场
    (0.40, -0.015),   # 第二笔: 40%仓位，跌1.5%再加
]

# --- ATR动态风控 (从Janis174756策略学来) ---
ATR_PERIOD = 14                # ATR周期
ATR_SL_MULTIPLIER = 1.5        # 止损 = ATR × 1.5
ATR_TP_MULTIPLIER = 2.5        # 止盈 = ATR × 2.5

# --- 仓位管理 (从Freqtrade学来：按余额比例) ---
RISK_PER_TRADE = 0.02          # 单笔风险: 账户的2%
MAX_BALANCE_USAGE = 0.5        # 最大使用余额50%

# --- 保罗·魏风格：长持有 + 宽松止损 ---
# 他持仓数天甚至数周，我们加宽止损让利润跑
TRAILING_STOP = True
TRAILING_STOP_ACTIVATE = 0.03  # 盈利3%后激活追踪 (比原来2%更宽松)
TRAILING_STOP_DISTANCE = 0.015 # 追踪距离1.5% (比原来1%更宽松)

# --- 固定止损止盈 (当ATR不可用时的回退) ---
STOP_LOSS_PCT = 0.04           # 4%止损 (比原来3%更宽，给更多呼吸空间)
TAKE_PROFIT_PCT = 0.08         # 8%止盈 (比原来6%更高，让利润跑)

# --- 保护机制 (从Freqtrade Protections学来) ---
MAX_CONSECUTIVE_LOSSES = 3     # 连续亏损3笔暂停
COOLDOWN_MINUTES = 60          # 冷却60分钟
MIN_PROFIT_TO_TRADE = 0.0      # 账户总盈亏低于此值不开仓 (暂未启用)

# ============ 加载配置 ============
def load_env():
    env = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().strip().split('\n'):
            if '=' in line and not line.startswith('#'):
                k, v = line.split('=', 1)
                env[k.strip()] = v.strip()
    return env

env = load_env()
API_KEY = env.get('BINANCE_API_KEY', '')
API_SECRET = env.get('BINANCE_API_SECRET', '')
TG_BOT_TOKEN = env.get('TG_BOT_TOKEN', '')
TG_CHAT_ID = env.get('TG_CHAT_ID', '')

if not API_KEY or not API_SECRET:
    print("[WARNING] 未配置API密钥, 仅扫描模式")
    USE_REAL_TRADING = False
else:
    USE_REAL_TRADING = True

# ============ API签名 ============
def sign_params(params):
    params['timestamp'] = int(time.time() * 1000)
    query = '&'.join([f"{k}={v}" for k, v in params.items()])
    signature = hmac.new(API_SECRET.encode(), query.encode(), hashlib.sha256).hexdigest()
    return params | {'signature': signature}

def api_get(endpoint, params=None):
    url = BINANCE_API + endpoint
    if params:
        params = sign_params(params)
    resp = requests.get(url, params=params, headers={'X-MBX-APIKEY': API_KEY}, timeout=30)
    return resp.json()

def api_post(endpoint, params=None):
    url = BINANCE_API + endpoint
    if params:
        params = sign_params(params)
    resp = requests.post(url, params=params, headers={'X-MBX-APIKEY': API_KEY}, timeout=30)
    return resp.json()

# ============ 工具函数 ============
def send_tg(text):
    if not TG_BOT_TOKEN or not TG_CHAT_ID:
        return
    url = f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage"
    try:
        requests.post(url, json={'chat_id': TG_CHAT_ID, 'text': text[:4000], 'parse_mode': 'HTML'}, timeout=10)
    except:
        pass

def load_positions():
    if POSITIONS_FILE.exists():
        try:
            return json.loads(POSITIONS_FILE.read_text())
        except:
            return []
    return []

def save_positions(positions):
    POSITIONS_FILE.write_text(json.dumps(positions, ensure_ascii=False, indent=2))

def add_position(pos):
    positions = load_positions()
    positions.append(pos)
    save_positions(positions)

def close_position(symbol, reason, pnl=0):
    positions = load_positions()
    for i, p in enumerate(positions):
        if p['symbol'] == symbol and p['status'] == 'open':
            p['status'] = 'closed'
            p['closed_at'] = datetime.now().isoformat()
            p['reason'] = reason
            p['pnl'] = pnl
            save_positions(positions)
            return p
    return None

def save_trade_log(symbol, action, price, qty, side, **kwargs):
    log = {
        'time': datetime.now().isoformat(),
        'symbol': symbol,
        'action': action,
        'price': price,
        'qty': qty,
        'side': side,
        **kwargs
    }
    if TRADE_LOG_FILE.exists():
        try:
            logs = json.loads(TRADE_LOG_FILE.read_text())
        except:
            logs = []
    else:
        logs = []
    logs.append(log)
    TRADE_LOG_FILE.write_text(json.dumps(logs, ensure_ascii=False, indent=2))

def save_trade_csv(line):
    with open(TRADES_FILE, 'a' if TRADES_FILE.exists() else 'w') as f:
        f.write(line + '\n')

def round_down(value, step):
    """向下取整到step的倍数 (防止Binance拒单)"""
    if step <= 0:
        return value
    return math.floor(value / step) * step

# ============ 保护机制状态 (从Freqtrade学来) ============
def load_state():
    """加载交易状态 (冷却/连续亏损计数)"""
    STATE_FILE.parent.mkdir(exist_ok=True)
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text())
        except:
            pass
    return {
        "consecutive_losses": 0,
        "last_trade_time": None,
        "cooldown_until": None,
        "total_trades": 0,
        "total_pnl": 0,
        "peak_balance": 0,
    }

def save_state(state):
    STATE_FILE.parent.mkdir(exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False))

def check_protections(state):
    """检查保护机制是否允许开仓 (从Freqtrade学来的Protections模式)"""
    now = datetime.now()
    
    # 1. 冷却检查
    if state.get("cooldown_until"):
        cooldown = datetime.fromisoformat(state["cooldown_until"])
        if now < cooldown:
            remaining = (cooldown - now).total_seconds() / 60
            print(f"  [风控] 冷却中, 剩余{remaining:.0f}分钟")
            return False, f"冷却中({remaining:.0f}分钟)"
    
    # 2. 连续亏损检查
    if state.get("consecutive_losses", 0) >= MAX_CONSECUTIVE_LOSSES:
        print(f"  [风控] 连续亏损{state['consecutive_losses']}笔, 触发保护")
        # 自动设置冷却
        state["cooldown_until"] = (now + timedelta(minutes=COOLDOWN_MINUTES)).isoformat()
        state["consecutive_losses"] = 0
        save_state(state)
        send_tg(f"⚠️ 连续亏损{MAX_CONSECUTIVE_LOSSES}笔触发保护，冷却{COOLDOWN_MINUTES}分钟")
        return False, f"连续亏损保护({COOLDOWN_MINUTES}分钟冷却)"
    
    return True, "OK"

def record_trade_result(state, pnl):
    """记录交易结果，更新保护状态"""
    state["total_trades"] = state.get("total_trades", 0) + 1
    state["total_pnl"] = state.get("total_pnl", 0) + pnl
    state["last_trade_time"] = datetime.now().isoformat()
    
    if pnl < 0:
        state["consecutive_losses"] = state.get("consecutive_losses", 0) + 1
    else:
        state["consecutive_losses"] = 0
        # 盈利后清除冷却
        state["cooldown_until"] = None
    
    # 跟踪峰值余额
    current_balance = get_account_balance()
    if current_balance > state.get("peak_balance", 0):
        state["peak_balance"] = current_balance
    
    save_state(state)

# ============ 账户信息 ============
def get_account_balance():
    """获取当前账户余额 (USDT)"""
    if not USE_REAL_TRADING:
        return 65.0
    try:
        account = api_get('/fapi/v2/account')
        for asset in account.get('assets', []):
            if asset['asset'] == 'USDT':
                return float(asset['walletBalance'])
    except:
        pass
    return 65.0

def get_available_balance():
    if not USE_REAL_TRADING:
        return 50.0
    try:
        account = api_get('/fapi/v2/account')
        for asset in account.get('assets', []):
            if asset['asset'] == 'USDT':
                return float(asset['availableBalance'])
    except:
        pass
    return 50.0

# ============ ATR计算 (从Janis174756策略学来) ============
def calculate_atr(symbol, period=ATR_PERIOD):
    """计算ATR用于动态止损止盈"""
    try:
        klines = requests.get(
            f"{BINANCE_API}/fapi/v1/klines",
            params={'symbol': symbol, 'interval': '1h', 'limit': period + 10},
            timeout=10
        ).json()
        
        if not klines or len(klines) < period + 1:
            return None
        
        tr_sum = 0
        for i in range(-period, 0):
            high = float(klines[i][2])
            low = float(klines[i][3])
            close_prev = float(klines[i-1][4]) if i > -period else float(klines[i][4])
            tr = max(high - low, abs(high - close_prev), abs(low - close_prev))
            tr_sum += tr
        
        return tr_sum / period
    except:
        return None

# ============ 仓位模式检测 (对冲/单向) ============
POSITION_MODE = None  # 'HEDGE' or 'ONE_WAY'

def detect_position_mode():
    """检测账户的仓位模式"""
    global POSITION_MODE
    if not USE_REAL_TRADING:
        POSITION_MODE = 'HEDGE'  # 默认对冲模式
        return POSITION_MODE
    try:
        # 用已签名的api_get查询仓位配置
        config_result = api_get('/fapi/v1/positionSide/dual')
        # dualSidePosition: true=对冲, false=单向
        if 'dualSidePosition' in config_result:
            POSITION_MODE = 'HEDGE' if config_result['dualSidePosition'] else 'ONE_WAY'
        else:
            POSITION_MODE = 'HEDGE'
    except:
        POSITION_MODE = 'HEDGE'  # 默认对冲, 带positionSide
    print(f"[配置] 仓位模式: {POSITION_MODE}")
    return POSITION_MODE


# ============ 开仓 (Paul Wei风格: 限价单+分批建仓) ============
def open_limit_order(symbol, side, qty, limit_price, position_side='LONG'):
    """挂限价单 (Paul Wei 81%都是限价单 - 等价格来，不追涨)"""
    params = {
        'symbol': symbol,
        'side': side,
        'type': 'LIMIT',
        'timeInForce': 'GTC',
        'quantity': str(qty),
        'price': str(limit_price),
        'newOrderRespType': 'RESULT',
        'reduceOnly': 'false',
    }
    if POSITION_MODE == 'HEDGE':
        params['positionSide'] = position_side
    return api_post('/fapi/v1/order', params)

def cancel_order(symbol, order_id):
    """取消挂单"""
    params = {'symbol': symbol, 'orderId': order_id}
    return api_post('/fapi/v1/cancelOrder', params)

def open_position_v2(symbol, price, qty, balance, stop_loss_price, take_profit_price, 
                      sl_pct, tp_pct, atr, oi_change, prev_fr, current_fr):
    """
    Paul Wei 风格开仓：
    1. 限价单进场（不追涨）
    2. 分批建仓（2笔）
    3. 如果限价单超时未成交，回退到市价单
    """
    positions_data = []
    errors = []
    
    if USE_SCALE_IN and len(SCALE_IN_TRANCHES) > 1:
        # ---- 分批建仓模式 ----
        for ratio, offset_pct in SCALE_IN_TRANCHES:
            tranche_qty = qty * ratio
            if tranche_qty < 1:
                continue
            tranche_qty = adjust_qty_to_lot_size(symbol, tranche_qty)
            if tranche_qty <= 0:
                continue
            
            if USE_LIMIT_ENTRY and offset_pct < 0:
                # Paul Wei 风格：价格低了再买
                limit_price = price * (1 + offset_pct)
                limit_price = round(limit_price, 6)
                print(f"  [限价] {symbol} 第{len(positions_data)+1}笔: {tranche_qty}张 @ ${limit_price}")
                
                result = open_limit_order(symbol, 'BUY', tranche_qty, limit_price)
                
                if result.get('orderId'):
                    order_id = result.get('orderId')
                    print(f"  ✅ [挂单成功] ID={order_id}")
                    
                    # 等待成交 (最多30秒)
                    waited = 0
                    filled = False
                    while waited < LIMIT_ORDER_TIMEOUT:
                        time.sleep(5)
                        waited += 5
                        status = check_order_status(symbol, order_id)
                        if status == 'FILLED':
                            filled = True
                            fill_price = float(result.get('avgPrice', limit_price))
                            print(f"  ✅ [成交] {symbol} {tranche_qty}张 @ ${fill_price}")
                            positions_data.append({
                                'qty': tranche_qty, 'price': fill_price, 'ok': True,
                                'margin': (tranche_qty * fill_price) / LEVERAGE
                            })
                            break
                        elif status in ('CANCELED', 'EXPIRED', 'REJECTED'):
                            print(f"  ❌ [订单失败] {symbol} 状态={status}")
                            break
                        if waited >= LIMIT_ORDER_TIMEOUT:
                            print(f"  ⏰ [超时] {symbol} 限价单{waited}秒未成交, 撤单")
                            cancel_order(symbol, order_id)
                            break
                else:
                    print(f"  ❌ [挂单失败] {result.get('msg', str(result))}")
                    errors.append(result)
            else:
                # 市价单进场 (首笔或现价单)
                print(f"  [市价] {symbol} 第{len(positions_data)+1}笔: {tranche_qty}张 @ {price}")
                result = open_market_buy(symbol, tranche_qty)
                if result.get('orderId') or result.get('code') == 0:
                    fill_price = float(result.get('avgPrice', price))
                    positions_data.append({
                        'qty': tranche_qty, 'price': fill_price, 'ok': True,
                        'margin': (tranche_qty * fill_price) / LEVERAGE
                    })
                    print(f"  ✅ [成交] {symbol} {tranche_qty}张 @ ${fill_price}")
                else:
                    print(f"  ❌ [失败] {result.get('msg', str(result))}")
                    errors.append(result)
        
        # 如果第一笔都没成交，开仓失败
        if not positions_data:
            return None, errors
        
        # 汇总数据
        total_qty = sum(p['qty'] for p in positions_data)
        total_margin = sum(p['margin'] for p in positions_data)
        avg_price = sum(p['price'] * p['qty'] for p in positions_data) / total_qty if total_qty else price
        
        return {
            'avg_price': avg_price,
            'total_qty': total_qty,
            'total_margin': total_margin,
            'tranches': positions_data,
        }, errors
    
    else:
        # ---- 传统单笔开仓 ---- (但用限价单)
        if USE_LIMIT_ENTRY:
            limit_price = round(price * (1 - LIMIT_ENTRY_OFFSET), 6)
            result = open_limit_order(symbol, 'BUY', qty, limit_price)
            if result.get('orderId'):
                waited = 0
                while waited < LIMIT_ORDER_TIMEOUT:
                    time.sleep(5)
                    waited += 5
                    status = check_order_status(symbol, result['orderId'])
                    if status == 'FILLED':
                        fill_price = float(result.get('avgPrice', limit_price))
                        margin = (qty * fill_price) / LEVERAGE
                        return {'avg_price': fill_price, 'total_qty': qty, 'total_margin': margin, 'tranches': [{'qty': qty, 'price': fill_price}]}, []
                    elif status in ('CANCELED', 'EXPIRED', 'REJECTED'):
                        break
                cancel_order(symbol, result['orderId'])
                print(f"  [回退] 限价单未成交, 改市价单")
        # 回退: 市价单
        result = open_market_buy(symbol, qty)
        if result.get('orderId') or result.get('code') == 0:
            fill_price = float(result.get('avgPrice', price))
            margin = (qty * fill_price) / LEVERAGE
            return {'avg_price': fill_price, 'total_qty': qty, 'total_margin': margin, 'tranches': [{'qty': qty, 'price': fill_price}]}, []
        return None, [result]

def open_market_buy(symbol, qty):
    """市价买入 (回退方案)"""
    params = {
        'symbol': symbol,
        'side': 'BUY',
        'type': 'MARKET',
        'quantity': str(qty),
        'newOrderRespType': 'RESULT',
    }
    if POSITION_MODE == 'HEDGE':
        params['positionSide'] = 'LONG'
    return api_post('/fapi/v1/order', params)

def check_order_status(symbol, order_id):
    """检查订单状态"""
    try:
        result = api_get('/fapi/v1/order', {'symbol': symbol, 'orderId': order_id})
        return result.get('status', 'UNKNOWN')
    except:
        return 'UNKNOWN'

# 保留旧函数兼容 (但不再使用)
def open_long(symbol, price, qty):
    return open_market_buy(symbol, qty)

def set_stop_takeprofit(symbol, stop_price, take_profit_price, qty):
    """止损止盈由实时监控系统处理(monitor_positions自动发市价单)"""
    pass

# ============ 增强仓位管理 (从Freqtrade学来) ============
def calculate_position_size(price, balance, stop_loss_pct=None):
    """
    动态仓位计算 — 复利模式
    从固定$15改为按余额比例，让收益复利增长
    """
    sl_pct = stop_loss_pct if stop_loss_pct else STOP_LOSS_PCT
    
    # 风险比例: 每笔亏账户的2%
    risk_amount = balance * RISK_PER_TRADE
    
    # 计算预计止损距离
    stop_distance = price * sl_pct
    
    # 名义价值 = 风险金额 / 止损百分比
    notional_value = risk_amount / (stop_distance / price)
    
    # 加杠杆
    margin = notional_value / LEVERAGE
    
    # 限制在最大资金使用范围内
    max_margin = balance * MAX_BALANCE_USAGE / MAX_POSITIONS
    margin = min(margin, max_margin)
    
    # 不低于最小值
    margin = max(margin, 5)  # 最少$5
    
    qty = (margin * LEVERAGE) / price
    return qty, margin

def adjust_qty_to_lot_size(symbol, qty):
    """调整数量到合约精度"""
    try:
        info = requests.get(f'{BINANCE_API}/fapi/v1/exchangeInfo', timeout=10).json()
        for sym_info in info['symbols']:
            if sym_info['symbol'] == symbol:
                for f in sym_info.get('filters', []):
                    if f['filterType'] == 'LOT_SIZE':
                        step = float(f['stepSize'])
                        qty = round_down(qty, step)
                        qty = float(f"{qty:.{len(str(step).split('.')[-1])}f}")
                        min_qty = float(f['minQty'])
                        if qty < min_qty:
                            return 0
                break
    except:
        pass
    return qty

# ============ 信号确认回调 (从Freqtrade学来) ============
def confirm_trade_entry(symbol, price, oi_change, current_fr, oi_threshold=None):
    """开仓前多重确认 (Freqtrade的confirm_trade_entry模式)"""
    oi_min = oi_threshold if oi_threshold else MIN_OI_CHANGE_PCT
    checks = []
    
    # 1. 价格合理性检查
    if price <= 0:
        checks.append(("❌ 价格异常", False))
        return False, checks
    
    # 2. 费率检查
    if current_fr >= 0:
        checks.append(("❌ 费率未转负", False))
        return False, checks
    
    # 3. OI变化检查
    if oi_change < oi_min:
        checks.append(("❌ OI涨幅不足", False))
        return False, checks
    
    checks.append(("✅ 价格正常", True))
    checks.append(("✅ 费率已转负", True))
    checks.append(("✅ OI大幅增长", True))
    
    # 4. (可选) 检查24h涨跌幅 - 避免追涨杀跌
    try:
        ticker = requests.get(f'{BINANCE_API}/fapi/v1/ticker/24hr', 
                              params={'symbol': symbol}, timeout=10).json()
        chg = float(ticker.get('priceChangePercent', 0))
        if abs(chg) > 20:
            checks.append((f"⚠️ 24h涨跌幅{chg:+.1f}%过大", True))  
            # 只是警告，不阻止
        else:
            checks.append((f"✅ 24h涨跌幅{chg:+.1f}%正常", True))
    except:
        checks.append(("⚠️ 无法获取24h数据", True))
    
    return True, checks

# ============ 核心策略 - 扫描 (保持原有OI+费率逻辑) ============
def scan():
    """扫描信号 - 保留原有OI+费率策略"""
    now = datetime.now().strftime('%m-%d %H:%M')
    
    # 1. 获取所有永续合约
    try:
        info = requests.get(f'{BINANCE_API}/fapi/v1/exchangeInfo', timeout=10).json()
        symbols = [s['symbol'] for s in info['symbols'] 
                   if s['contractType'] == 'PERPETUAL' and s['quoteAsset'] == 'USDT' and s['status'] == 'TRADING']
    except Exception as e:
        print(f"[ERROR] exchangeInfo: {e}")
        return []
    
    # 2. 批量获取24h行情
    try:
        tickers = requests.get(f'{BINANCE_API}/fapi/v1/ticker/24hr', timeout=10).json()
        ticker_map = {t['symbol']: t for t in tickers}
    except:
        return []
    
    active = [s for s in symbols if float(ticker_map.get(s, {}).get('quoteVolume', 0)) > MIN_VOLUME_USDT]
    
    # 3. 批量获取当前费率
    try:
        fr_all = requests.get(f'{BINANCE_API}/fapi/v1/premiumIndex', timeout=10).json()
        fr_current = {item['symbol']: float(item['lastFundingRate']) for item in fr_all}
    except:
        fr_current = {}
    
    # 4. 加载上次快照
    prev_snapshot = {}
    if FR_SNAPSHOT_FILE.exists():
        try:
            prev_snapshot = json.loads(FR_SNAPSHOT_FILE.read_text())
        except:
            pass
    
    with open(FR_SNAPSHOT_FILE, 'w') as f:
        json.dump(fr_current, f)
    
    if not prev_snapshot:
        print(f"[{now}] 首次运行，保存快照")
        return []
    
    # 5. 找刚转负的币
    just_turned_negative = []
    for sym in active:
        prev_fr = prev_snapshot.get(sym)
        curr_fr = fr_current.get(sym)
        if prev_fr is not None and curr_fr is not None:
            if prev_fr >= 0 and curr_fr < 0:
                just_turned_negative.append(sym)
    
    if not just_turned_negative:
        return []
    
    # 6. 检查OI
    signals = []
    for sym in just_turned_negative:
        try:
            oi_hist = requests.get(f'{BINANCE_API}/futures/data/openInterestHist', 
                params={'symbol': sym, 'period': '1h', 'limit': 48}, timeout=10).json()
            
            oi_chg = 0
            oi_rising = False
            if oi_hist and len(oi_hist) >= 12:
                oi_values = [float(x['sumOpenInterestValue']) for x in oi_hist]
                seg_len = len(oi_values) // 4
                if seg_len >= 3:
                    segs = [
                        sum(oi_values[:seg_len]) / seg_len,
                        sum(oi_values[seg_len:seg_len*2]) / seg_len,
                        sum(oi_values[seg_len*2:seg_len*3]) / seg_len,
                        sum(oi_values[seg_len*3:]) / max(1, len(oi_values[seg_len*3:]))
                    ]
                    oi_chg = (segs[3] - segs[0]) / segs[0] * 100 if segs[0] > 0 else 0
                    oi_rising = segs[0] < segs[1] < segs[2] < segs[3] and oi_chg > MIN_OI_CHANGE_PCT
            
            t = ticker_map.get(sym, {})
            signals.append({
                'symbol': sym,
                'price': float(t.get('lastPrice', 0)),
                'price_chg_24h': float(t.get('priceChangePercent', 0)),
                'volume': float(t.get('quoteVolume', 0)),
                'oi_change': oi_chg,
                'oi_rising': oi_rising,
                'current_fr': fr_current.get(sym, 0),
                'prev_fr': prev_snapshot.get(sym, 0),
            })
        except:
            continue
    
    return signals


# ============ Paul Wei 风格：BTC独立策略 ============
# 核心逻辑：BTC跌了买，越跌越买，涨了卖
# 参考他2020-2026的交易数据：99%限价单进场，分批建仓，市价单出场
BTC_SCAN_INTERVAL = 300  # BTC每5分钟评估一次 (避免高频)
_last_btc_scan = 0

def scan_btc():
    """BTC策略：24h跌幅够大 → 挂限价单抄底 (Paul Wei风格)"""
    global _last_btc_scan
    now = time.time()
    if now - _last_btc_scan < BTC_SCAN_INTERVAL:
        return []
    _last_btc_scan = now
    
    now_str = datetime.now().strftime('%H:%M:%S')
    
    # 1. 检查是否已有BTC持仓
    positions = load_positions()
    has_btc = any(p['symbol'] == 'BTCUSDT' and p['status'] == 'open' for p in positions)
    if has_btc:
        return []
    
    # 2. 获取BTC行情
    try:
        ticker = requests.get(f'{BINANCE_API}/fapi/v1/ticker/24hr',
                              params={'symbol': 'BTCUSDT'}, timeout=10).json()
        price = float(ticker['lastPrice'])
        chg_24h = float(ticker['priceChangePercent'])
        vol = float(ticker['quoteVolume'])
        high = float(ticker['highPrice'])
        low = float(ticker['lowPrice'])
        
        print(f"[{now_str}] BTC: ${price:.1f} ({chg_24h:+.2f}%) 24h量={vol/1e9:.2f}B")
    except Exception as e:
        print(f"[{now_str}] BTC获取行情失败: {e}")
        return []
    
    # 3. 判断是否值得进场 (Paul Wei风格：跌了才买)
    if chg_24h >= 0:
        # BTC在涨，不追高
        return []
    
    # 跌了，计算进场
    dip_pct = abs(chg_24h)
    
    signals = []
    if dip_pct >= 2.0:
        # 跌2%+，可以进场
        # Paul Wei风格：挂限价单低于现价，等回调
        limit_entry = round(price * 0.997, 1)  # 比现价低0.3%
        
        signals.append({
            'symbol': 'BTCUSDT',
            'price': price,
            'limit_entry': limit_entry,
            'price_chg_24h': chg_24h,
            'volume': vol,
            'oi_change': 0,
            'oi_rising': False,
            'current_fr': 0,
            'prev_fr': 0,
            'strategy': 'btc_dip',
            'dip_pct': dip_pct,
            '24h_high': high,
            '24h_low': low,
        })
        
        print(f"[{now_str}] [BTC PaulWei] 跌{dip_pct:.1f}% → 挂限价${limit_entry}抄底")
    
    return signals


def is_duplicate(symbol):
    history = {}
    if ALERT_HISTORY_FILE.exists():
        try:
            history = json.loads(ALERT_HISTORY_FILE.read_text())
        except:
            pass
    if symbol in history:
        last = datetime.fromisoformat(history[symbol])
        if (datetime.now() - last).total_seconds() < DEDUP_HOURS * 3600:
            return True
    return False

def mark_alerted(symbol):
    history = {}
    if ALERT_HISTORY_FILE.exists():
        try:
            history = json.loads(ALERT_HISTORY_FILE.read_text())
        except:
            pass
    history[symbol] = datetime.now().isoformat()
    ALERT_HISTORY_FILE.write_text(json.dumps(history))

# ============ 主动持仓监控 (优化版) ============
_last_pnl_notify = {}  # {symbol: last_notify_time}

def get_position_pnl(symbol, entry_price, qty, side='LONG'):
    """获取当前持仓浮盈浮亏"""
    try:
        ticker = requests.get(f'{BINANCE_API}/fapi/v1/ticker/price',
                              params={'symbol': symbol}, timeout=10).json()
        current_price = float(ticker.get('price', 0))
        if current_price <= 0:
            return None, None, None
        
        if side == 'LONG':
            pnl = (current_price - entry_price) * qty
            pnl_pct = (current_price - entry_price) / entry_price * 100
        else:
            pnl = (entry_price - current_price) * qty
            pnl_pct = (entry_price - current_price) / entry_price * 100
        
        return current_price, pnl, pnl_pct
    except Exception as e:
        print(f"[监控] 获取价格失败 {symbol}: {e}")
        return None, None, None


def close_position_market(symbol, qty, side='LONG'):
    """市价平仓 - 发MARKET单 (approver always需手动批)"""
    params = {
        'symbol': symbol,
        'side': 'SELL',
        'type': 'MARKET',
        'quantity': str(qty),
        'newOrderRespType': 'RESULT',
    }
    if POSITION_MODE == 'HEDGE':
        params['positionSide'] = 'LONG'
    return api_post('/fapi/v1/order', params)


def check_trailing_stop(symbol, current_price, entry_price, qty, current_stop, side='LONG'):
    """追踪止损: 盈利超过2%后, 本地更新止损价(不发给币安)"""
    if side == 'LONG':
        profit_pct = (current_price - entry_price) / entry_price
        if profit_pct >= TRAILING_STOP_ACTIVATE:
            new_stop = current_price * (1 - TRAILING_STOP_DISTANCE)
            if new_stop > current_stop:  # 只上移不下移
                print(f"  [追踪] {symbol} 盈利{profit_pct*100:.1f}%, 止损上移 {current_stop:.4f} → {new_stop:.4f}")
                send_tg(f"📐 追踪止损激活: {symbol}\n盈利{profit_pct*100:.1f}%\n止损上移 {current_stop:.6f} → {new_stop:.6f}")
                return new_stop
    return current_stop


def monitor_positions():
    """主动持仓监控: P&L检查 + 自动止损止盈 + 追踪止损"""
    positions = load_positions()
    open_positions = [p for p in positions if p['status'] == 'open']
    
    if not open_positions:
        # 检查是否有刚被平掉的仓位
        recent_closed = [p for p in positions if p['status'] == 'closed' and 
                         'pnl_notified' not in p]
        for p in recent_closed:
            pnl = p.get('pnl', 0)
            print(f"[监控] 仓位已平: {p['symbol']} PnL=${pnl:.2f}")
            if INSTINCTS_ACTIVE and INSTINCT_ENGINE:
                if pnl < 0:
                    INSTINCT_ENGINE.record_loss()
                else:
                    INSTINCT_ENGINE.record_win()
            p['pnl_notified'] = True
            send_tg(f"{'🟢' if pnl>=0 else '🔴'} {p['symbol']} 已平仓 PnL=${pnl:.2f}")
        
        if recent_closed:
            save_positions(positions)
        return []
    
    reports = []
    for p in open_positions:
        symbol = p['symbol']
        entry = p['entry_price']
        qty = p['qty']
        side = p['side']
        tp = p['take_profit']
        current_stop = p.get('stop_loss', 0)
        
        price, pnl, pnl_pct = get_position_pnl(symbol, entry, qty, side)
        if price is None:
            continue
        
        # ---- 补设止损止盈 (如之前未成功) ----
        if not p.get('stop_set_flag'):
            print(f"  [补设] {symbol} 止损止盈...")
            set_stop_takeprofit(symbol, current_stop, tp, qty)
            p['stop_set_flag'] = True
            save_positions(positions)
        
        # ---- 检查是否触发止损 ----
        if side == 'LONG' and price <= current_stop:
            print(f"  ⛔ [止损触发] {symbol} 价{price:.4f} <= 止损{current_stop:.4f}")
            result = close_position_market(symbol, qty)
            if result.get('orderId') or result.get('code') == 0:
                p['status'] = 'closed'
                p['closed_at'] = datetime.now().isoformat()
                p['reason'] = 'stop_loss'
                p['pnl'] = pnl
                p['exit_price'] = price
                save_positions(positions)
                send_tg(f"⛔ 止损平仓: {symbol}\n入场{entry:.4f} → 出场{price:.4f}\nPnL=${pnl:.2f} ({pnl_pct:.2f}%)")
                print(f"  ✅ 止损平仓成功")
            else:
                print(f"  ❌ 止损平仓失败: {result.get('msg', result)}")
            continue
        
        # ---- 检查是否触发止盈 ----
        if side == 'LONG' and price >= tp:
            print(f"  🎯 [止盈触发] {symbol} 价{price:.4f} >= 止盈{tp:.4f}")
            result = close_position_market(symbol, qty)
            if result.get('orderId') or result.get('code') == 0:
                p['status'] = 'closed'
                p['closed_at'] = datetime.now().isoformat()
                p['reason'] = 'take_profit'
                p['pnl'] = pnl
                p['exit_price'] = price
                save_positions(positions)
                send_tg(f"🎯 止盈平仓: {symbol}\n入场{entry:.4f} → 出场{price:.4f}\nPnL=${pnl:.2f} ({pnl_pct:.2f}%)")
                print(f"  ✅ 止盈平仓成功")
            else:
                print(f"  ❌ 止盈平仓失败: {result.get('msg', result)}")
            continue
        
        # ---- 追踪止损(本地更新) ----
        new_stop = check_trailing_stop(symbol, price, entry, qty, current_stop, side)
        if new_stop != current_stop:
            p['stop_loss'] = new_stop
            p['trailing_activated'] = True
            save_positions(positions)
        
        # ---- P&L报告 ----
        now = datetime.now()
        last_notify = _last_pnl_notify.get(symbol, datetime.min)
        pnl_change = abs(pnl) - abs(p.get('last_reported_pnl', 0))
        should_notify = (
            (now - last_notify).total_seconds() > 300 or
            abs(pnl_change) > 0.5
        )
        
        report = {
            'symbol': symbol, 'price': price, 'pnl': pnl,
            'pnl_pct': pnl_pct, 'stop_loss': new_stop, 'entry': entry,
        }
        reports.append(report)
        
        if should_notify:
            p['last_reported_pnl'] = pnl
            _last_pnl_notify[symbol] = now
            emoji = '🟢' if pnl > 0 else '🔴'
            msg = f"{emoji} {symbol}\n💰 {price:.4f}\n📊 ${pnl:.2f} ({pnl_pct:+.2f}%)\n🛑 {new_stop:.4f}"
            if new_stop != current_stop:
                msg += "\n📐 追踪止损已激活!"
            send_tg(msg)
    
    return reports
def apply_instinct_params(engine, signals_count, has_positions=False, balance=65.0):
    """应用本能系统调整，返回调整后的参数字典和消息"""
    if not INSTINCTS_ACTIVE or not engine:
        return {}, []
    
    # 更新扫描统计
    engine.update_scan_result(signals_count, has_open_positions=has_positions)
    engine.update_balance(balance)
    
    # 评估本能
    result = engine.evaluate()
    
    adjustments = result.get('adjustments', {})
    messages = result.get('messages', [])
    
    # 打印本能消息
    for msg in messages:
        print(f"  {msg}")
    
    # 构建参数覆盖
    params = {}
    
    # OI门槛调整 (subtract: delta为负)
    if 'MIN_OI_CHANGE_PCT' in adjustments:
        delta = adjustments['MIN_OI_CHANGE_PCT']
        adjusted = MIN_OI_CHANGE_PCT + delta
        adjusted = max(3.0, min(12.0, adjusted))  # 边界保护
        params['MIN_OI_CHANGE_PCT'] = adjusted
        print(f"  [本能] MIN_OI_CHANGE_PCT: {MIN_OI_CHANGE_PCT:.0f} → {adjusted:.0f} (Δ{delta:+.0f})")
    
    # 成交量门槛调整 (multiply)
    if 'MIN_VOLUME_USDT' in adjustments:
        mult = adjustments['MIN_VOLUME_USDT']
        adjusted = int(MIN_VOLUME_USDT * mult)
        adjusted = max(1_000_000, min(10_000_000, adjusted))
        params['MIN_VOLUME_USDT'] = adjusted
        print(f"  [本能] MIN_VOLUME_USDT: {MIN_VOLUME_USDT:,} → {adjusted:,}")
    
    # 持仓上限调整 (add)
    if 'MAX_POSITIONS' in adjustments:
        delta = adjustments['MAX_POSITIONS']
        adjusted = MAX_POSITIONS + delta
        adjusted = max(1, min(6, adjusted))
        params['MAX_POSITIONS'] = adjusted
        print(f"  [本能] MAX_POSITIONS: {MAX_POSITIONS} → {adjusted}")
    
    # 单笔风险调整 (add/multiply)
    if 'RISK_PER_TRADE' in adjustments:
        val = adjustments['RISK_PER_TRADE']
        if isinstance(val, float) and val < 1:
            # multiply mode
            adjusted = RISK_PER_TRADE * val
        else:
            # add mode
            adjusted = RISK_PER_TRADE + val
        adjusted = max(0.005, min(0.05, adjusted))
        params['RISK_PER_TRADE'] = adjusted
        print(f"  [本能] RISK_PER_TRADE: {RISK_PER_TRADE:.3f} → {adjusted:.3f}")
    
    # 冷却时间调整 (multiply)
    if 'COOLDOWN_MINUTES' in adjustments:
        mult = adjustments['COOLDOWN_MINUTES']
        adjusted = int(COOLDOWN_MINUTES * mult)
        adjusted = max(10, min(480, adjusted))
        params['COOLDOWN_MINUTES'] = adjusted
        print(f"  [本能] COOLDOWN_MINUTES: {COOLDOWN_MINUTES} → {adjusted}")
    
    # 止损调整 (multiply)
    if 'STOP_LOSS_PCT' in adjustments:
        mult = adjustments['STOP_LOSS_PCT']
        adjusted = STOP_LOSS_PCT * mult
        adjusted = max(0.01, min(0.10, adjusted))
        params['STOP_LOSS_PCT'] = adjusted
        print(f"  [本能] STOP_LOSS_PCT: {STOP_LOSS_PCT:.2f} → {adjusted:.2f}")
    
    # 扫描间隔调整 (set) - 通知即可，实际在server.py控制
    if 'scan_interval' in adjustments:
        val = adjustments['scan_interval']
        params['scan_interval'] = val
        print(f"  [本能] 建议扫描间隔: → {val}s")
    
    return params, messages


# ============ 主交易逻辑 (增强版) ============
def main():
    now = datetime.now().strftime('%m-%d %H:%M:%S')
    print(f"\n{'='*50}")
    mode = "实盘交易(v2)" if USE_REAL_TRADING else "仅扫描"
    print(f"[{now}] 实盘交易系统 v2 启动 ({mode})")
    print(f"{'='*50}")
    
    # ---- 检测仓位模式 (对冲/单向) ----
    if POSITION_MODE is None:
        detect_position_mode()
    
    state = load_state()
    balance = get_account_balance()
    print(f"[{now}] 账户余额: ${balance:.2f}")
    
    # ---- 检查持仓状态 ----
    has_pos = bool([p for p in load_positions() if p['status'] == 'open'])
    
    # ---- 本能系统 (每轮评估) ----
    instinct_params = {}
    instinct_msgs = []
    if INSTINCTS_ACTIVE and INSTINCT_ENGINE:
        try:
            instinct_params, instinct_msgs = apply_instinct_params(
                INSTINCT_ENGINE, 0, has_positions=has_pos, balance=balance
            )
            if instinct_msgs:
                print(f"[{now}] [本能] 有本能活动")
                if USE_REAL_TRADING:
                    for msg in instinct_msgs:
                        send_tg(msg)
        except Exception as e:
            print(f"[{now}] [本能] 评估异常: {e}")
    
    # 应用本能参数覆盖
    adj_oi = instinct_params.get('MIN_OI_CHANGE_PCT', MIN_OI_CHANGE_PCT)
    adj_volume = instinct_params.get('MIN_VOLUME_USDT', MIN_VOLUME_USDT)
    adj_max_pos = instinct_params.get('MAX_POSITIONS', MAX_POSITIONS)
    adj_risk = instinct_params.get('RISK_PER_TRADE', RISK_PER_TRADE)
    adj_cooldown = instinct_params.get('COOLDOWN_MINUTES', COOLDOWN_MINUTES)
    adj_sl = instinct_params.get('STOP_LOSS_PCT', STOP_LOSS_PCT)
    
    # 1. 保护机制检查 (Freqtrade风格)
    can_trade, protect_reason = check_protections(state)
    if not can_trade:
        print(f"[{now}] [风控] {protect_reason}")
        if USE_REAL_TRADING:
            send_tg(f"⏸️ [{now}] 风控保护: {protect_reason}")
        return
    
    # 2. 扫描信号 (双引擎)
    # --- 引擎1: OI+费率信号 (山寨币) ---
    signals = scan()
    
    # --- 引擎2: BTC PaulWei信号 (BTC跌了买) ---
    btc_signals = scan_btc()
    has_btc_signal = len(btc_signals) > 0
    
    all_signals = signals + btc_signals
    
    # 更新本能系统的信号计数
    if INSTINCTS_ACTIVE and INSTINCT_ENGINE:
        try:
            INSTINCT_ENGINE.update_scan_result(len(all_signals), has_open_positions=has_pos)
        except:
            pass
    
    if not all_signals:
        print(f"[{now}] 无信号")
        return
    
    # 3. 过滤信号 (不同策略不同过滤逻辑)
    strong = []
    
    # --- 过滤山寨币信号 (OI+费率) ---
    strong += [s for s in signals if s['current_fr'] < 0 and not is_duplicate(s['symbol'])]
    if adj_oi != MIN_OI_CHANGE_PCT:
        strong = [s for s in strong if s.get('oi_change', 0) >= adj_oi or s.get('oi_rising')]
    else:
        strong = [s for s in strong if s.get('oi_rising')]
    
    # --- 过滤BTC信号 (Paul Wei风格：跌了就是信号) ---
    strong += [s for s in btc_signals if not is_duplicate(s['symbol'])]
    
    if len(strong) != len(all_signals):
        print(f"[{now}] 引擎结果: {len(signals)}个OI信号 + {len(btc_signals)}个BTC信号 = {len(strong)}个合格")
    
    if not strong:
        if has_btc_signal:
            print(f"[{now}] BTC信号存在但已被过滤 (已持仓或已去重)")
        else:
            print(f"[{now}] {len(signals)} 个转负但无强化信号")
        return
    
    print(f"[{now}] 发现 {len(strong)} 个强信号: {[s['symbol'] for s in strong]}")
    
    if not USE_REAL_TRADING:
        print(f"[{now}] [SKIP] 仅扫描模式")
        send_tg(f"🔔 [{now}] 检测到 {len(strong)} 个强信号:\\n" + "\\n".join([f"  - {s['symbol']} @ {s['price']}" for s in strong]))
        return
    
    # 4. 检查持仓上限
    positions = load_positions()
    open_positions = [p for p in positions if p['status'] == 'open']
    if len(open_positions) >= MAX_POSITIONS:
        msg = f"⚠️ [{now}] 已达最大持仓数({MAX_POSITIONS})"
        print(msg)
        send_tg(msg)
        return
    
    # 5. 逐个开仓 (增强版)
    for s in strong:
        if len([p for p in load_positions() if p['status'] == 'open']) >= MAX_POSITIONS:
            break
        
        symbol = s['symbol']
        price = s['price']
        oi_change = s.get('oi_change', 0)
        current_fr = s.get('current_fr', 0)
        prev_fr = s.get('prev_fr', 0)
        is_btc = symbol == 'BTCUSDT' and s.get('strategy') == 'btc_dip'
        
        # ---- 信号确认 (不同策略不同检查) ----
        if is_btc:
            # BTC不检查OI+费率，只确认价格合理
            if price <= 0:
                print(f"[{now}] [驳回] {symbol}: 价格异常")
                continue
            print(f"  [BTC PaulWei] 跌{s.get('dip_pct', 0):.1f}%, 进场合理 ✅")
            confirmed = True
        else:
            confirmed, checks = confirm_trade_entry(symbol, price, oi_change, current_fr, oi_threshold=adj_oi)
            if not confirmed:
                print(f"[{now}] [驳回] {symbol}: 信号确认未通过")
                for check in checks:
                    print(f"  {check[0]}")
                continue
        
        # ---- ATR动态止损 (Janis174756策略) ----
        atr = calculate_atr(symbol)
        if is_btc:
            # BTC波动小，止损更紧一些 (但给够空间)
            btc_sl = 0.025  # BTC 2.5%止损
            btc_tp = 0.05   # BTC 5%止盈
            stop_loss_price = price * (1 - btc_sl)
            take_profit_price = price * (1 + btc_tp)
            sl_pct = btc_sl * 100
            tp_pct = btc_tp * 100
            print(f"[{now}] [BTC] 止损{sl_pct:.0f}%/止盈{tp_pct:.0f}% (PaulWei风格)")
        elif atr and atr > 0:
            stop_loss_price = price - (atr * ATR_SL_MULTIPLIER)
            take_profit_price = price + (atr * ATR_TP_MULTIPLIER)
            sl_pct = (price - stop_loss_price) / price * 100
            tp_pct = (take_profit_price - price) / price * 100
            print(f"[{now}] ATR={atr:.4f}, 动态止损{sl_pct:.1f}%, 止盈{tp_pct:.1f}%")
        else:
            # 回退到固定百分比
            stop_loss_price = price * (1 - STOP_LOSS_PCT)
            take_profit_price = price * (1 + TAKE_PROFIT_PCT)
            sl_pct = STOP_LOSS_PCT * 100
            tp_pct = TAKE_PROFIT_PCT * 100
            print(f"[{now}] ATR不可用, 使用固定止损{sl_pct:.0f}%/止盈{tp_pct:.0f}%")
        
        # ---- 动态仓位计算 (Freqtrade风格: 复利模式) ----
        qty, margin = calculate_position_size(price, balance, stop_loss_pct=adj_sl)
        qty = adjust_qty_to_lot_size(symbol, qty)
        
        if qty <= 0:
            print(f"[{now}] [跳过] {symbol}: 数量不足最小值")
            continue
        
        print(f"[{now}] 开多仓: {symbol} @ {price}, 数量: {qty}, 保证金: ${margin:.2f}")
        
        if USE_LIMIT_ENTRY:
            print(f"  [Paul Wei风格] 限价单进场 (不追涨)")
        if USE_SCALE_IN:
            print(f"  [Paul Wei风格] 分批建仓 ({len(SCALE_IN_TRANCHES)}笔)")
        
        result, sub_errors = open_position_v2(
            symbol=symbol, price=price, qty=qty, balance=balance,
            stop_loss_price=stop_loss_price, take_profit_price=take_profit_price,
            sl_pct=sl_pct, tp_pct=tp_pct, atr=atr,
            oi_change=oi_change, prev_fr=prev_fr, current_fr=current_fr
        )
        
        if result:
            avg_price = result['avg_price']
            total_qty = result['total_qty']
            total_margin = result['total_margin']
            
            # 重新计算止损止盈 (基于实际成交均价)
            if is_btc:
                # BTC用固定比例
                stop_loss_price = avg_price * (1 - 0.025)
                take_profit_price = avg_price * (1 + 0.05)
                sl_pct = 2.5
                tp_pct = 5.0
            elif atr and atr > 0:
                stop_loss_price = avg_price - (atr * ATR_SL_MULTIPLIER)
                take_profit_price = avg_price + (atr * ATR_TP_MULTIPLIER)
            else:
                stop_loss_price = avg_price * (1 - STOP_LOSS_PCT)
                take_profit_price = avg_price * (1 + TAKE_PROFIT_PCT)
            
            # 记录仓位
            pos = {
                'symbol': symbol,
                'side': 'LONG',
                'entry_price': avg_price,
                'qty': total_qty,
                'leverage': LEVERAGE,
                'margin': round(total_margin, 2),
                'stop_loss': stop_loss_price,
                'take_profit': take_profit_price,
                'sl_pct': round(sl_pct, 1),
                'tp_pct': round(tp_pct, 1),
                'atr': round(atr, 6) if atr else None,
                'oi_change': round(oi_change, 1),
                'fr_change': f"{prev_fr:.6f} -> {current_fr:.6f}",
                'balance_at_open': round(balance, 2),
                'status': 'open',
                'opened_at': datetime.now().isoformat(),
                'entry_method': 'limit' if USE_LIMIT_ENTRY else 'market',
                'scale_in': len(result.get('tranches', [])),
            }
            add_position(pos)
            
            save_trade_log(symbol, 'OPEN', avg_price, total_qty, 'BUY', **{
                'oi_change': oi_change,
                'fr': current_fr,
                'stop_loss': stop_loss_price,
                'take_profit': take_profit_price,
                'margin': round(total_margin, 2),
                'entry_method': 'limit' if USE_LIMIT_ENTRY else 'market',
                'tranches': len(result.get('tranches', [])),
            })
            save_trade_csv(f"{datetime.now().isoformat()},{symbol},OPEN,BUY,{avg_price},{total_qty},{total_margin},{LEVERAGE}x")
            
            mark_alerted(symbol)
            
            # 推送通知
            entry_style = "📌 限价单" if USE_LIMIT_ENTRY else "⚡ 市价单"
            scale_info = f"\n📦 分批建仓: {len(result.get('tranches', []))}笔" if USE_SCALE_IN else ""
            
            if is_btc:
                msg = f"""🟢 BTC抄底 ✅ PaulWei
            
💰 BTCUSDT
{entry_style}
📈 入场均价: ${avg_price:.1f}
💵 总数量: {total_qty:.4f}
⚡ 杠杆: {LEVERAGE}x
💼 总保证金: ${total_margin:.2f}
🏦 余额: ${balance:.2f}{scale_info}

📉 BTC 24h跌: {s.get('dip_pct', 0):.1f}%

🛑 止损: ${stop_loss_price:.1f} ({sl_pct:.1f}%)
🎯 止盈: ${take_profit_price:.1f} (+{tp_pct:.1f}%)
📐 策略: PaulWei跌了买"""
            else:
                msg = f"""🟢 开多仓 ✅ v3 (Paul Wei风格)
            
💰 {symbol}
{entry_style}
📈 入场均价: ${avg_price:.4f}
💵 总数量: {total_qty:.4f}
⚡ 杠杆: {LEVERAGE}x
💼 总保证金: ${total_margin:.2f}
🏦 余额: ${balance:.2f}{scale_info}

📊 OI变化: +{oi_change:.1f}%
💸 费率: {prev_fr:.6f} → {current_fr:.6f}

🛑 止损: {stop_loss_price:.4f} ({sl_pct:.1f}%)
🎯 止盈: {take_profit_price:.4f} (+{tp_pct:.1f}%)
📐 止损方式: {'ATR动态' if atr else '固定百分比'}"""

            print(f"[{now}] ✅ 开仓成功")
            send_tg(msg)
        else:
            error_detail = " | ".join([str(e.get('msg', str(e)))[:80] for e in sub_errors]) if sub_errors else "开仓失败(未知)"
            print(f"[{now}] ❌ 开仓失败: {error_detail}")
            send_tg(f"❌ 开仓失败: {symbol}\n{error_detail}")

if __name__ == '__main__':
    main()
