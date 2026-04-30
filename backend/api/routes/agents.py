"""Agent Corps monitoring API routes."""

from fastapi import APIRouter
from adapters import existing_strategy

router = APIRouter(tags=["agents"], prefix="/agents")


@router.get("/reports")
async def get_agent_reports():
    """Get recent Agent Corps reports."""
    reports = existing_strategy.get_agent_reports()
    return {"reports": reports}


@router.get("/status")
async def get_agent_status():
    """Get Agent Corps status summary."""
    reports = existing_strategy.get_agent_reports()
    agents = {}
    for r in reports:
        filename = r.get("filename", "")
        content = r.get("content", "")
        agents[filename] = {
            "available": True,
            "preview": content[:500] if content else "",
        }
    return {
        "agents": ["analyst", "risk", "strategy", "ops", "intel", "notifier"],
        "reports_count": len(reports),
        "latest_reports": agents,
    }


@router.get("/logs")
async def get_scanner_logs(lines: int = 50):
    """Get recent scanner logs from the existing system."""
    logs = existing_strategy.get_scanner_log_tail(lines)
    return {"logs": logs}
