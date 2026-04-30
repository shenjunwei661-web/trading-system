"""Alerts API routes."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from models.database import get_db
from schemas.schemas import AlertCreate, AlertResponse
from services.alert import alert_service

router = APIRouter(tags=["alerts"], prefix="/alerts")


@router.post("/", response_model=AlertResponse)
async def create_alert(alert: AlertCreate, db: AsyncSession = Depends(get_db)):
    """Create a new alert rule."""
    result = await alert_service.create_alert(
        alert_type=alert.alert_type,
        exchange=alert.exchange,
        symbol=alert.symbol,
        condition=alert.condition,
        value=alert.value,
        message=alert.message,
        db=db,
    )
    if not result:
        raise HTTPException(status_code=400, detail="Failed to create alert")
    return result


@router.get("/")
async def get_alerts(active_only: bool = False, db: AsyncSession = Depends(get_db)):
    """Get all alerts."""
    alerts = await alert_service.get_alerts(db, active_only=active_only)
    return [
        {
            "id": a.id,
            "alert_type": a.alert_type.value,
            "exchange": a.exchange,
            "symbol": a.symbol,
            "condition": a.condition,
            "value": a.value,
            "message": a.message,
            "is_active": a.is_active,
            "last_triggered_at": a.last_triggered_at.isoformat() if a.last_triggered_at else None,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in alerts
    ]


@router.post("/{alert_id}/toggle")
async def toggle_alert(alert_id: int, db: AsyncSession = Depends(get_db)):
    """Toggle alert on/off."""
    alert = await alert_service.toggle_alert(alert_id, db)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    return {"id": alert.id, "is_active": alert.is_active}


@router.delete("/{alert_id}")
async def delete_alert(alert_id: int, db: AsyncSession = Depends(get_db)):
    """Delete an alert."""
    success = await alert_service.delete_alert(alert_id, db)
    if not success:
        raise HTTPException(status_code=404, detail="Alert not found")
    return {"status": "deleted"}
