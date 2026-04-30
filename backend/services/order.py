"""Order execution and management service."""

from typing import Optional
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from core.exchange import ExchangeGateway
from models.models import Order, OrderStatus, OrderSide, OrderType, Position


class OrderService:
    """Service for placing, cancelling, and tracking orders."""

    def __init__(self, exchange_name: str = "binance"):
        self.exchange_name = exchange_name

    async def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: Optional[float] = None,
        leverage: Optional[int] = None,
        reduce_only: bool = False,
        db: Optional[AsyncSession] = None,
    ) -> dict:
        """Place an order on the exchange."""
        params = {}
        if reduce_only:
            params["reduceOnly"] = True

        if leverage:
            try:
                await ExchangeGateway.set_leverage(leverage, symbol, self.exchange_name)
            except Exception:
                pass  # Some exchanges don't support isolated leverage per symbol

        # Map side: long/short → buy/sell
        ccxt_side = "buy" if side == "long" else "sell"
        ccxt_type = order_type

        try:
            order = await ExchangeGateway.create_order(
                symbol, ccxt_type, ccxt_side, quantity, price, params, self.exchange_name
            )
        except Exception as e:
            raise Exception(f"Order failed: {str(e)}")

        # Save to DB if available
        if db:
            db_order = Order(
                exchange=self.exchange_name,
                symbol=symbol,
                order_id=str(order.get("id", "")),
                client_order_id=order.get("clientOrderId"),
                side=OrderSide(side),
                order_type=OrderType(order_type),
                status=self._map_status(order.get("status", "open")),
                price=price,
                avg_price=order.get("average"),
                quantity=quantity,
                filled_quantity=float(order.get("filled", 0)),
                cost=order.get("cost"),
                fee=order.get("fee", {}).get("cost") if isinstance(order.get("fee"), dict) else None,
                fee_asset=order.get("fee", {}).get("currency") if isinstance(order.get("fee"), dict) else None,
                reduce_only=reduce_only,
            )
            db.add(db_order)
            await db.commit()
            await db.refresh(db_order)
            order_id = db_order.id
        else:
            order_id = None

        return {
            "id": order_id,
            "exchange": self.exchange_name,
            "symbol": symbol,
            "order_id": str(order.get("id", "")),
            "side": side,
            "order_type": order_type,
            "status": order.get("status", "open"),
            "price": price,
            "avg_price": order.get("average"),
            "quantity": quantity,
            "filled_quantity": float(order.get("filled", 0)),
            "cost": order.get("cost"),
        }

    async def cancel_order(self, symbol: str, order_id: str, db: Optional[AsyncSession] = None) -> dict:
        """Cancel an order on the exchange."""
        result = await ExchangeGateway.cancel_order(order_id, symbol, self.exchange_name)
        if db:
            result_db = await db.execute(
                select(Order).where(Order.order_id == order_id, Order.symbol == symbol)
            )
            order = result_db.scalar_one_or_none()
            if order:
                order.status = OrderStatus.CANCELLED
                await db.commit()
        return {"status": "cancelled", "order_id": order_id}

    async def get_open_orders(self, symbol: Optional[str] = None) -> list[dict]:
        """Get open orders from exchange."""
        orders = await ExchangeGateway.fetch_open_orders(symbol, self.exchange_name)
        return [
            {
                "id": o.get("id"),
                "symbol": o.get("symbol"),
                "side": o.get("side"),
                "order_type": o.get("type"),
                "price": o.get("price"),
                "amount": o.get("amount"),
                "filled": o.get("filled"),
                "remaining": o.get("remaining"),
                "status": o.get("status"),
                "timestamp": datetime.fromtimestamp(o.get("timestamp", 0) / 1000) if o.get("timestamp") else None,
            }
            for o in orders
        ]

    def _map_status(self, status: str) -> OrderStatus:
        mapping = {
            "open": OrderStatus.OPEN,
            "closed": OrderStatus.FILLED,
            "filled": OrderStatus.FILLED,
            "canceled": OrderStatus.CANCELLED,
            "cancelled": OrderStatus.CANCELLED,
            "expired": OrderStatus.EXPIRED,
            "rejected": OrderStatus.REJECTED,
            "new": OrderStatus.OPEN,
            "partially_filled": OrderStatus.PARTIALLY_FILLED,
        }
        return mapping.get(status.lower(), OrderStatus.PENDING)

    async def close(self):
        """Close exchange connection."""
        await ExchangeGateway.close_all()
