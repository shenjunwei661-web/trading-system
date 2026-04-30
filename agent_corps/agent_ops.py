#!/usr/bin/env python3
"""
⚙️ 运维兵 - 系统健康检查 + 自愈修复
发现问题自动修复，无需人工干预
"""
import json
import os
import subprocess
import shutil
from datetime import datetime, timedelta
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent.parent
OPS_FILE = SCRIPT_DIR / "agent_corps" / "ops_report.json"
LOG_FILE = SCRIPT_DIR / "scanner.log"
BACKUP_DIR = SCRIPT_DIR / "agent_corps" / "backups"
SERVER_SCRIPT = SCRIPT_DIR / "server.py"
ENV_FILE = SCRIPT_DIR / ".env.oi"

# ============ 检测函数 ============

def check_process():
    """检查server.py是否在运行"""
    result = subprocess.run(["ps", "aux"], capture_output=True, text=True, timeout=10)
    lines = result.stdout.split("\n")
    server_procs = [l for l in lines if "server.py" in l and "grep" not in l and "python3" in l]
    pids = []
    for l in server_procs:
        parts = l.split()
        if len(parts) > 1:
            pids.append(parts[1])
    return len(pids) > 0, pids

def check_log_errors():
    """检查最近日志中的异常"""
    if not LOG_FILE.exists():
        return {"errors": 0, "warnings": 0, "last_errors": [], "size_mb": 0}
    
    size_mb = LOG_FILE.stat().st_size / (1024 * 1024)
    content = LOG_FILE.read_text(encoding="utf-8")
    lines = content.strip().split("\n")
    recent = lines[-200:] if len(lines) > 200 else lines
    
    errors = [l for l in recent if "ERROR" in l.upper() or "Traceback" in l or "except" in l.lower()]
    warnings = [l for l in recent if "WARNING" in l.upper() or "WARN" in l.upper()]
    
    return {
        "total_lines": len(lines),
        "recent_errors": len(errors),
        "recent_warnings": len(warnings),
        "last_errors": errors[-3:],
        "size_mb": round(size_mb, 1),
    }

def check_disk():
    """检查磁盘空间"""
    try:
        result = subprocess.run(["df", "-h", str(SCRIPT_DIR)], capture_output=True, text=True, timeout=5)
        lines = result.stdout.strip().split("\n")
        if len(lines) >= 2:
            parts = lines[1].split()
            return {
                "usage_pct": parts[4] if len(parts) >= 5 else "?",
                "available": parts[3] if len(parts) >= 4 else "?",
                "used": parts[2] if len(parts) >= 3 else "?",
                "total": parts[1] if len(parts) >= 2 else "?",
            }
    except:
        pass
    return {"usage_pct": "?", "available": "?", "used": "?", "total": "?"}

def check_data_files():
    """检查关键数据文件"""
    paths = {
        "positions.json": SCRIPT_DIR / "positions.json",
        "trades.csv": SCRIPT_DIR / "trades.csv",
        "fr_snapshot.json": SCRIPT_DIR / "fr_snapshot.json",
        "signals.json": SCRIPT_DIR / "signals.json",
        "scanner.log": LOG_FILE,
    }
    status = {}
    for name, path in paths.items():
        if path.exists():
            size = path.stat().st_size
            mtime = datetime.fromtimestamp(path.stat().st_mtime)
            age = datetime.now() - mtime
            status[name] = {"ok": True, "size_kb": round(size / 1024, 1), "age_hours": round(age.total_seconds() / 3600, 1)}
        else:
            status[name] = {"ok": False}
    return status

# ============ 自愈修复函数 ============

def restart_server():
    """重启server.py"""
    print(f"  🔧 重启 server.py...")
    # 先杀旧的
    subprocess.run(["pkill", "-f", "python3 server.py"], capture_output=True, timeout=10)
    # 启动新的
    env = os.environ.copy()
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().strip().split("\n"):
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    proc = subprocess.Popen(
        ["python3", str(SERVER_SCRIPT)],
        cwd=str(SCRIPT_DIR),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return proc.pid

def rotate_log():
    """日志轮转 - 压缩旧日志"""
    if not LOG_FILE.exists():
        return "日志不存在"
    size_mb = LOG_FILE.stat().st_size / (1024 * 1024)
    if size_mb < 5:
        return f"日志较小 ({size_mb:.1f}MB)，无需轮转"
    
    BACKUP_DIR.mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_name = f"scanner_{timestamp}.log"
    shutil.copy2(LOG_FILE, BACKUP_DIR / backup_name)
    
    # 截断原日志保留最后500行
    content = LOG_FILE.read_text(encoding="utf-8")
    lines = content.strip().split("\n")
    if len(lines) > 500:
        with open(LOG_FILE, "w", encoding="utf-8") as f:
            f.write(f"# 日志已轮转，旧日志备份: agent_corps/backups/{backup_name}\n")
            f.write("\n".join(lines[-500:]) + "\n")
    
    # 清理30天前的备份
    for f in sorted(BACKUP_DIR.glob("scanner_*.log")):
        age = datetime.now() - datetime.fromtimestamp(f.stat().st_mtime)
        if age.days > 30:
            f.unlink()
    
    return f"已轮转: {size_mb:.1f}MB → {backup_name}"

def recreate_file(path, default_content=""):
    """重建缺失的数据文件"""
    path.parent.mkdir(exist_ok=True)
    path.write_text(default_content)
    print(f"  🔧 重建文件: {path.name}")
    return True

def check_and_heal():
    """全面检测 + 自愈"""
    print(f"[{datetime.now().strftime('%H:%M:%S')}] ⚙️ 运维兵出动 (带自愈)...")
    
    fixes = []
    warnings_list = []
    
    # 1. 检查服务
    running, pids = check_process()
    if not running:
        print(f"  ❌ server.py 未运行")
        pid = restart_server()
        fixes.append(f"已重启 server.py (PID: {pid})")
        running = True
    else:
        print(f"  ✅ server.py 运行中 (PID: {', '.join(pids)})")
    
    # 2. 检查日志
    log_status = check_log_errors()
    if log_status["size_mb"] > 10:
        result = rotate_log()
        fixes.append(f"日志轮转: {result}")
        log_status = check_log_errors()
    if log_status["recent_errors"] > 5:
        warnings_list.append(f"日志中最近有 {log_status['recent_errors']} 个错误")
    
    # 3. 检查磁盘
    disk = check_disk()
    usage_str = disk.get("usage_pct", "?")
    if usage_str != "?" and int(usage_str.replace("%", "")) > 85:
        # 清理旧备份和临时文件
        cleaned = clean_disk_space()
        fixes.append(f"磁盘清理: {cleaned}")
        disk = check_disk()
    
    # 4. 检查数据文件
    files = check_data_files()
    for name, info in files.items():
        if not info["ok"]:
            if name == "positions.json":
                recreate_file(SCRIPT_DIR / name, "[]")
                fixes.append(f"重建 {name}")
            elif name == "signals.json":
                recreate_file(SCRIPT_DIR / name, "[]")
                fixes.append(f"重建 {name}")
            elif name == "trades.csv":
                recreate_file(SCRIPT_DIR / name, "timestamp,symbol,side,action,price,qty,margin,leverage\n")
                fixes.append(f"重建 {name}")
            elif name == "fr_snapshot.json":
                recreate_file(SCRIPT_DIR / name, "{}")
                fixes.append(f"重建 {name}")
    
    # 5. 构建报告
    report = {
        "timestamp": datetime.now().isoformat(),
        "server_running": running,
        "pid_count": len(pids),
        "fixes_applied": fixes,
        "warnings": warnings_list,
        "log": {
            "total_lines": log_status["total_lines"],
            "errors": log_status["recent_errors"],
            "warnings": log_status["recent_warnings"],
            "size_mb": log_status["size_mb"],
        },
        "disk": disk,
        "files": {k: {"ok": v["ok"], "size_kb": v.get("size_kb", 0), "age_hours": v.get("age_hours", 0)} for k, v in files.items()},
        "healthy": len(fixes) == 0 and len(warnings_list) == 0,
    }
    
    OPS_FILE.parent.mkdir(exist_ok=True)
    OPS_FILE.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    
    # 打印报告
    print(f"  服务状态: {'✅' if running else '❌'} server.py")
    print(f"  日志: {log_status['total_lines']}行 | {log_status['size_mb']}MB | 错误{log_status['recent_errors']} | 告警{log_status['recent_warnings']}")
    print(f"  磁盘: {disk.get('usage_pct', '?')} (可用: {disk.get('available', '?')})")
    
    if fixes:
        print(f"\n  🔧 本次修复:")
        for f in fixes:
            print(f"    ✅ {f}")
    if warnings_list:
        print(f"\n  ⚠️ 告警:")
        for w in warnings_list:
            print(f"    ⚠️ {w}")
    
    if not fixes and not warnings_list:
        print(f"\n  🟢 一切正常，无需修复")
    
    return report

def clean_disk_space():
    """清理磁盘空间"""
    cleaned = []
    
    # 清理备份目录（保留最近5个）
    if BACKUP_DIR.exists():
        backups = sorted(BACKUP_DIR.glob("scanner_*.log"))
        for f in backups[:-5]:
            size = f.stat().st_size
            f.unlink()
            cleaned.append(f"清理备份: {f.name} ({size/1024:.0f}KB)")
    
    # 清理过大的日志
    if LOG_FILE.exists() and LOG_FILE.stat().st_size > 50 * 1024 * 1024:
        rotate_log()
        cleaned.append("日志超50MB，已轮转")
    
    # 清理缓存
    cache_dir = SCRIPT_DIR / "__pycache__"
    if cache_dir.exists():
        shutil.rmtree(cache_dir, ignore_errors=True)
        cleaned.append("清理 __pycache__")
    
    return "; ".join(cleaned) if cleaned else "无需清理"

def deep_clean():
    """深度清理 - 每天执行一次"""
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 🧹 深度清理开始...")
    results = []
    
    # 1. 日志轮转（不管大小都做）
    if LOG_FILE.exists():
        result = rotate_log()
        results.append(result)
    
    # 2. 清理旧备份（保留7天）
    if BACKUP_DIR.exists():
        cutoff = datetime.now() - timedelta(days=7)
        for f in BACKUP_DIR.iterdir():
            if f.is_file():
                mtime = datetime.fromtimestamp(f.stat().st_mtime)
                if mtime < cutoff:
                    f.unlink()
                    results.append(f"删除旧备份: {f.name}")
    
    # 3. 重建空的告警文件（如果卡住了）
    alerts_file = SCRIPT_DIR / "oi_funding_alerts.json"
    if alerts_file.exists() and alerts_file.stat().st_size > 1024 * 1024:
        alerts_file.write_text("{}")
        results.append("重置 oi_funding_alerts.json")
    
    # 4. 确保server在运行
    running, _ = check_process()
    if not running:
        pid = restart_server()
        results.append(f"重启 server.py (PID: {pid})")
    
    # 5. 清理__pycache__
    for pycache in SCRIPT_DIR.rglob("__pycache__"):
        shutil.rmtree(pycache, ignore_errors=True)
    results.append("清理所有 __pycache__")
    
    print(f"  ✅ 深度清理完成: {'; '.join(results)}")
    return results

if __name__ == "__main__":
    import sys
    if "--deep" in sys.argv:
        deep_clean()
    else:
        check_and_heal()
