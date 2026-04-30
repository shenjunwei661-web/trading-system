#!/usr/bin/env python3
"""
Agent军团 - 总指挥官
调度各兵种并行执行任务，汇总结果
"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
REPORT_DIR = SCRIPT_DIR / "reports"
REPORT_DIR.mkdir(exist_ok=True)

# ============ 各兵种配置 ============
AGENTS = {
    "analyst": {
        "name": "📊 市场分析兵",
        "description": "分析市场趋势、成交量、OI变化、资金费率",
        "script": "agent_analyst.py",
        "interval_min": 15,
    },
    "risk_manager": {
        "name": "🛡️ 风控兵",
        "description": "评估持仓风险、计算最大回撤、建议仓位调整",
        "script": "agent_risk.py",
        "interval_min": 30,
    },
    "intel": {
        "name": "📰 情报侦察兵",
        "description": "监控市场新闻、舆情、大事件",
        "script": "agent_intel.py",
        "interval_min": 60,
    },
    "ops": {
        "name": "⚙️ 运维兵",
        "description": "系统健康检查、日志分析、异常告警",
        "script": "agent_ops.py",
        "interval_min": 10,
    },
    "strategist": {
        "name": "💡 策略研究兵",
        "description": "回测分析、参数优化建议",
        "script": "agent_strategy.py",
        "interval_min": 240,
    },
    "notifier": {
        "name": "📣 通知兵",
        "description": "汇总各兵种报告，推送TG/本地",
        "script": "agent_notifier.py",
        "interval_min": 0,  # 被动触发
    },
}


def run_agent(agent_id):
    """运行指定兵种"""
    agent = AGENTS[agent_id]
    script = SCRIPT_DIR / agent["script"]
    if not script.exists():
        return {"agent": agent_id, "status": "error", "message": "脚本不存在"}
    
    import subprocess
    result = subprocess.run(
        [sys.executable, str(script)],
        capture_output=True, text=True, timeout=120
    )
    
    return {
        "agent": agent_id,
        "name": agent["name"],
        "status": "ok" if result.returncode == 0 else "error",
        "output": result.stdout[-2000:] if result.stdout else "",
        "error": result.stderr[-500:] if result.stderr else "",
        "timestamp": datetime.now().isoformat(),
    }


def orchestrate(task_description=None, target_agents=None):
    """指挥官调度 - 运行指定/所有兵种"""
    agents_to_run = target_agents or list(AGENTS.keys())
    # 排除通知兵（被动触发）
    agents_to_run = [a for a in agents_to_run if a != "notifier"]
    
    results = []
    for agent_id in agents_to_run:
        print(f"[指挥官] 派出 {AGENTS[agent_id]['name']}...")
        result = run_agent(agent_id)
        results.append(result)
        status_icon = "✅" if result["status"] == "ok" else "❌"
        print(f"  {status_icon} {result['name']} 任务完成")
    
    # 汇总报告
    report = {
        "time": datetime.now().isoformat(),
        "task": task_description or "例行扫描",
        "agents": len(results),
        "success": sum(1 for r in results if r["status"] == "ok"),
        "failed": sum(1 for r in results if r["status"] != "ok"),
        "results": results,
    }
    
    # 保存报告
    report_file = REPORT_DIR / f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    report_file.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    
    return report


def print_report(report):
    """打印汇总报告"""
    print(f"\n{'='*50}")
    print(f"📋 Agent军团作战报告 @ {report['time']}")
    print(f"任务: {report['task']}")
    print(f"{'='*50}")
    print(f"派出: {report['agents']} 个兵种 | 成功: {report['success']} | 失败: {report['failed']}")
    print()
    
    for r in report["results"]:
        icon = "✅" if r["status"] == "ok" else "❌"
        print(f"{icon} {r['name']}")
        if r["status"] == "ok" and r["output"]:
            # 只显示关键行
            lines = [l for l in r["output"].split("\n") if l.strip() and "[" in l[:5]]
            for line in lines[-5:]:
                print(f"   {line.strip()}")
        if r["status"] == "error":
            print(f"   ⚠️ {r['error'][:200]}")
        print()


if __name__ == "__main__":
    task = " ".join(sys.argv[1:]) or "例行市场监控"
    report = orchestrate(task)
    print_report(report)
