"""Alert service — manages price/funding/risk alerts."""

from typing import Optional
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from models.models import Alert, AlertType


class AlertService:
    """Service for creating, checking, and managing alerts."""

    def __init__(self):
        self._ws_callbacks: list = []

    def register_ws_callback(self, callback):
        """Register a WebSocket callback for real-time alert push."""
        self._ws_callbacks.append(callback)

    async def create_alert(
        self,
        alert_type: str,
        exchange: str,
        symbol: Optional[str],
        condition: str,
        value: float,
        message: Optional[str] = None,
        user_id: Optional[int] = None,
        db: Optional[AsyncSession] = None,
    ) -> Optional[Alert]:
        """Create a new alert rule."""
        if db:
            alert = Alert(
                user_id=user_id,
                alert_type=AlertType(alert_type),
                exchange=exchange,
                symbol=symbol,
                condition=condition,
                value=value,
                message=message,
                is_active=True,
            )
            db.add(alert)
            await db.commit()
            await db.refresh(alert)
            return alert
        return None

    async def get_alerts(
        self, db: AsyncSession, user_id: Optional[int] = None, active_only: bool = False
    ) -> list[Alert]:
        """Get all alerts."""
        query = select(Alert)
        if user_id:
            query = query.where(Alert.user_id == user_id)
        if active_only:
            query = query.where(Alert.is_active == True)
        query = query.order_by(Alert.created_at.desc())

        result = await db.execute(query)
        return result.scalars().all()

    async def toggle_alert(self, alert_id: int, db: AsyncSession) -> Optional[Alert]:
        """Toggle alert active/inactive."""
        result = await db.execute(select(Alert).where(Alert.id == alert_id))
        alert = result.scalar_one_or_none()
        if alert:
            alert.is_active = not alert.is_active
            await db.commit()
            await db.refresh(alert)
        return alert

    async def delete_alert(self, alert_id: int, db: AsyncSession) -> bool:
        """Delete an alert."""
        result = await db.execute(select(Alert).where(Alert.id == alert_id))
        alert = result.scalar_one_or_none()
        if alert:
            await db.delete(alert)
            await db.commit()
            return True
        return False

    async def trigger_alert(self, alert: Alert, current_value: float):
        """Trigger an alert and notify subscribers."""
        alert.last_triggered_at = datetime.utcnow()
        msg = alert.message or f"Alert: {alert.symbol} {alert.condition} {alert.value} (current: {current_value})"
        for cb in self._ws_callbacks:
            await cb({
                "type": "alert",
                "alert_id": alert.id,
                "alert_type": alert.alert_type.value,
                "symbol": alert.symbol,
                "message": msg,
                "value": current_value,
                "triggered_at": datetime.utcnow().isoformat(),
            })


# Singleton
alert_service = AlertService()
