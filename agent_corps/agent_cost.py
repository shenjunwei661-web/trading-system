#!/usr/bin/env python3
"""
💰 API费用监控兵 — 监控 DeepSeek API 余额/使用量
当API费用不足时自动告警
"""
import json
import os
import requests
import time
from datetime import datetime, timedelta
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent.parent
COST_FILE = SCRIPT_DIR / "agent_corps" / "api_cost.json"

# 读取API Key
env_file = SCRIPT_DIR.parent.parent / ".hermes" / ".env"
DEEPSEEK_KEY = ""
if env_file.exists():
    for line in env_file.read_text().strip().split('\n'):
        if '=' in line and not line.startswith('#'):
            k, v = line.split('=', 1)
            if k.strip() == 'DEEPSEEK_API_KEY':
                DEEPSEEK_KEY = v.strip()

# DeepSeek 价格 (官方定价)
PRICING = {
    "deepseek/deepseek-v4-flash": {"input": 0.27, "output": 1.10},  # 每百万token USD
    "deepseek/deepseek-v4-pro": {"input": 2.00, "output": 8.00},
}

def check_deepseek_balance():
    """DeepSeek 没有公开的余额查询API，通过尝试请求判断"""
    if not DEEPSEEK_KEY:
        return {"status": "unknown", "error": "No API key found"}
    
    # 尝试一个轻量级请求测试API是否正常
    try:
        resp = requests.post(
            "https://api.deepseek.com/chat/completions",
            headers={
                "Authorization": f"Bearer {DEEPSEEK_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": "deepseek-chat",
                "messages": [{"role": "user", "content": "ping"}],
                "max_tokens": 1,
            },
            timeout=10
        )
        
        if resp.status_code == 200:
            # 正常
            usage = resp.json().get("usage", {})
            return {
                "status": "ok",
                "api_accessible": True,
                "last_check": datetime.now().isoformat(),
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
            }
        elif resp.status_code == 402 or "insufficient" in resp.text.lower() or "balance" in resp.text.lower():
            # 余额不足！
            return {
                "status": "low_balance",
                "api_accessible": False,
                "error": "API余额不足",
                "response": resp.text[:200],
                "last_check": datetime.now().isoformat(),
            }
        elif resp.status_code == 401:
            return {
                "status": "auth_error",
                "api_accessible": False,
                "error": "API Key 无效或已过期",
                "last_check": datetime.now().isoformat(),
            }
        else:
            return {
                "status": f"error_{resp.status_code}",
                "api_accessible": False,
                "error": resp.text[:200],
                "last_check": datetime.now().isoformat(),
            }
    except requests.exceptions.Timeout:
        return {"status": "timeout", "api_accessible": False, "error": "API请求超时"}
    except Exception as e:
        return {"status": "error", "api_accessible": False, "error": str(e)}

def track_usage_estimate():
    """估算近期使用量（基于日志）"""
    log_dir = Path.home() / ".openclaw" / "logs"
    total_input = 0
    total_output = 0
    recent_days = 7
    
    if log_dir.exists():
        cutoff = datetime.now() - timedelta(days=recent_days)
        for log_file in sorted(log_dir.glob("*.log"), reverse=True)[:50]:
            mtime = datetime.fromtimestamp(log_file.stat().st_mtime)
            if mtime < cutoff:
                break
            try:
                content = log_file.read_text(errors='ignore')
                # 从日志中提取token用量 (如果日志有记录)
                import re
                inputs = re.findall(r'prompt_tokens["\':]\s*(\d+)', content)
                outputs = re.findall(r'completion_tokens["\':]\s*(\d+)', content)
                total_input += sum(int(x) for x in inputs)
                total_output += sum(int(x) for x in outputs)
            except:
                pass
    
    # 估算费用
    est_cost_input = total_input / 1_000_000 * PRICING["deepseek/deepseek-v4-flash"]["input"]
    est_cost_output = total_output / 1_000_000 * PRICING["deepseek/deepseek-v4-flash"]["output"]
    
    return {
        "estimated_input_tokens_7d": total_input,
        "estimated_output_tokens_7d": total_output,
        "estimated_cost_usd": round(est_cost_input + est_cost_output, 4),
    }

def main():
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 💰 API费用监控兵出动...")
    
    # 1. 检查API连通性
    balance = check_deepseek_balance()
    
    # 2. 估算用量
    usage = track_usage_estimate()
    
    # 3. 综合报告
    report = {
        "timestamp": datetime.now().isoformat(),
        "api_check": balance,
        "usage_estimate": usage,
        "alert": False,
        "alert_message": "",
    }
    
    # 4. 告警判断
    if balance.get("status") == "low_balance":
        report["alert"] = True
        report["alert_message"] = "🚨 DeepSeek API 余额不足！请及时充值！"
        print(f"  🚨 API余额不足！")
    
    if balance.get("status") == "auth_error":
        report["alert"] = True
        report["alert_message"] = "🚨 DeepSeek API Key 无效或已过期！请检查！"
        print(f"  🚨 API Key 异常！")
    
    if usage.get("estimated_cost_usd", 0) > 5:
        report["alert"] = True
        report["alert_message"] = f"⚠️ 近7天API费用约${usage['estimated_cost_usd']:.2f}，请注意预算"
        print(f"  ⚠️ 近7天费用: ${usage['estimated_cost_usd']:.2f}")
    
    if not report["alert"]:
        est = usage.get("estimated_cost_usd", 0)
        if est > 0:
            print(f"  ✅ API正常，近7天估算费用: ${est:.4f}")
        else:
            print(f"  ✅ API正常")
    
    # 保存
    COST_FILE.parent.mkdir(exist_ok=True)
    COST_FILE.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    
    # 如果告警，也输出到stderr（cron任务可捕获）
    if report["alert"]:
        print(f"\n{report['alert_message']}")

if __name__ == "__main__":
    main()
