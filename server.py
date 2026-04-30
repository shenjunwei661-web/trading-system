#!/usr/bin/env python3
"""
交易监控系统服务 - server.py
整合 OI费率扫描器 (oi_funding_scanner.py) 和 实盘交易引擎 (live_trading.py)
提供：
  - 定时扫描 (每30秒)
  - 信号检测与推送
  - 自动开仓 (需配置 API Key)
  - 健康检查与日志
"""

import os
import sys
import time
import json
import threading
import signal
import logging
import importlib
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent

# ============ 网络代理配置 ============
os.environ.setdefault('http_proxy', 'http://127.0.0.1:7890')
os.environ.setdefault('https_proxy', 'http://127.0.0.1:7890')
os.environ.setdefault('HTTP_PROXY', 'http://127.0.0.1:7890')
os.environ.setdefault('HTTPS_PROXY', 'http://127.0.0.1:7890')

# ============ 日志配置 ============
LOG_FILE = SCRIPT_DIR / "scanner.log"
SCANNER_INTERVAL = 30      # 扫描器间隔 (秒)
TRADING_INTERVAL = 60      # 交易引擎间隔 (秒)
POSITION_CHECK_INTERVAL = 60

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler(str(LOG_FILE), encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

shutdown_event = threading.Event()

def signal_handler(signum, frame):
    logger.info(f"收到信号 {signum}, 正在优雅关闭...")
    shutdown_event.set()

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)


def scan_loop():
    """定时运行扫描器"""
    # 导入扫描器模块
    sys.path.insert(0, str(SCRIPT_DIR))
    try:
        from oi_funding_scanner import scan as oi_scan
        has_scanner = True
    except ImportError:
        logger.warning("oi_funding_scanner.py 导入失败, 跳过信号扫描")
        has_scanner = False

    while not shutdown_event.is_set():
        try:
            start = time.time()
            logger.info("--- 开始扫描 ---")
            if has_scanner:
                signals = oi_scan()
                logger.info(f"扫描完成: {len(signals)} 个信号 ({time.time()-start:.1f}s)")
            else:
                logger.info("扫描器不可用")
        except Exception as e:
            logger.error(f"扫描异常: {e}")

        shutdown_event.wait(SCANNER_INTERVAL)


def trading_loop():
    """定时运行自动交易引擎 (仅在有API密钥时执行)"""
    sys.path.insert(0, str(SCRIPT_DIR))
    import importlib
    has_trading = False
    try:
        import live_trading
        importlib.reload(live_trading)
        live_trading_mode = "实盘交易" if live_trading.USE_REAL_TRADING else "仅扫描(无API密钥)"
        if live_trading.USE_REAL_TRADING:
            has_trading = True
            logger.info(f"live_trading.py: 自动交易已启用 (杠杆{live_trading.LEVERAGE}x, 风险{live_trading.RISK_PER_TRADE*100:.0f}%/笔, 止损{live_trading.STOP_LOSS_PCT*100:.0f}%, 止盈{live_trading.TAKE_PROFIT_PCT*100:.0f}%)")
        else:
            logger.warning(f"live_trading.py: {live_trading_mode}, 跳过自动交易")
    except ImportError:
        logger.warning("live_trading.py 导入失败, 跳过自动交易")

    while not shutdown_event.is_set():
        try:
            start = time.time()
            if has_trading:
                import live_trading
                importlib.reload(live_trading)
                live_trading.main()
            else:
                # 仅扫描模式: 也执行扫描逻辑但不交易
                import live_trading
                sigs = live_trading.scan()
                if sigs:
                    strong = [s for s in sigs if s['current_fr'] < 0 and s.get('oi_rising') and not live_trading.is_duplicate(s['symbol'])]
                    if strong:
                        logger.info(f"交易扫描发现 {len(strong)} 个强信号: {[s['symbol'] for s in strong]} (无API密钥, 仅告警)")
                        live_trading.send_tg(f"🔔 [{datetime.now().strftime('%m-%d %H:%M')}] {len(strong)} 个强信号 (无API密钥)\n" + "\n".join([f"  - {s['symbol']} @ {s['price']}" for s in strong]))
            elapsed = time.time() - start
            logger.info(f"交易引擎执行完成 ({elapsed:.1f}s)")
        except Exception as e:
            logger.error(f"交易引擎异常: {e}")

        shutdown_event.wait(TRADING_INTERVAL)


def position_monitor_loop():
    """定时检查持仓 - 使用live_trading的主动监控"""
    positions_file = SCRIPT_DIR / "positions.json"
    last_check = 0

    while not shutdown_event.is_set():
        now = time.time()
        if now - last_check < POSITION_CHECK_INTERVAL:
            shutdown_event.wait(min(5, POSITION_CHECK_INTERVAL - (now - last_check)))
            continue

        try:
            import live_trading
            importlib.reload(live_trading)
            reports = live_trading.monitor_positions()
            if reports:
                for r in reports:
                    logger.info(f"  {r['symbol']} @ {r['price']} PnL=${r['pnl']:.2f} ({r['pnl_pct']:+.2f}%)")
            else:
                if positions_file.exists():
                    positions = json.loads(positions_file.read_text())
                    open_pos = [p for p in positions if p.get('status') == 'open']
                    logger.info(f"当前持仓: {len(open_pos)}个" if open_pos else "当前无持仓")
            last_check = now
        except Exception as e:
            logger.error(f"持仓监控异常: {e}")
            shutdown_event.wait(10)


def main():
    logger.info("system: 交易监控系统启动")
    logger.info(f"代理配置: http://127.0.0.1:7890")
    logger.info(f"扫描器间隔: {SCANNER_INTERVAL}s")
    logger.info(f"交易引擎间隔: {TRADING_INTERVAL}s")
    logger.info(f"日志文件: {LOG_FILE}")
    logger.info(f"数据目录: {SCRIPT_DIR}")
    logger.info("=" * 50)

    # 确保数据文件存在
    for fname, default in [
        ("positions.json", "[]"),
        ("trades.csv", "timestamp,symbol,side,action,price,qty,margin,leverage\n"),
        ("signals.json", "[]"),
        ("trade_log.json", "[]"),
        ("oi_funding_alerts.json", "[]"),
        ("fr_snapshot.json", "{}"),
    ]:
        fpath = SCRIPT_DIR / fname
        if not fpath.exists():
            fpath.write_text(default)
            logger.info(f"创建数据文件: {fname}")

    # 启动扫描线程
    scanner_thread = threading.Thread(target=scan_loop, daemon=True, name="scanner")
    scanner_thread.start()
    logger.info("扫描器线程已启动")

    # 启动交易引擎线程
    trading_thread = threading.Thread(target=trading_loop, daemon=True, name="trader")
    trading_thread.start()
    logger.info("交易引擎线程已启动")

    # 启动持仓监控线程
    monitor_thread = threading.Thread(target=position_monitor_loop, daemon=True, name="monitor")
    monitor_thread.start()
    logger.info("持仓监控线程已启动")

    logger.info("系统就绪, 等待信号...")

    # 主线程等待关闭信号
    try:
        while not shutdown_event.is_set():
            shutdown_event.wait(1)
    except KeyboardInterrupt:
        pass

    logger.info("系统关闭中...")
    shutdown_event.set()
    time.sleep(1)
    logger.info("交易监控系统已停止")


if __name__ == '__main__':
    main()
