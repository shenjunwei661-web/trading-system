"""WebSocket routes for real-time data streaming."""

import asyncio
import json
from typing import Set
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from services.market import MarketService

router = APIRouter()

# Active WebSocket connections by channel
class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[str, Set[WebSocket]] = {}
        self._ticker_tasks: dict[str, asyncio.Task] = {}

    async def connect(self, ws: WebSocket, channel: str):
        await ws.accept()
        if channel not in self.active_connections:
            self.active_connections[channel] = set()
        self.active_connections[channel].add(ws)

    def disconnect(self, ws: WebSocket, channel: str):
        if channel in self.active_connections:
            self.active_connections[channel].discard(ws)
            if not self.active_connections[channel]:
                del self.active_connections[channel]

    async def broadcast(self, channel: str, message: dict):
        if channel not in self.active_connections:
            return
        dead = set()
        for ws in self.active_connections[channel]:
            try:
                await ws.send_json(message)
            except Exception:
                dead.add(ws)
        for ws in dead:
            self.active_connections[channel].discard(ws)


manager = ConnectionManager()


@router.websocket("/ws/market/{symbol}")
async def ws_market_data(websocket: WebSocket, symbol: str):
    """Real-time market data via WebSocket (polling-based fallback)."""
    channel = f"market:{symbol}"
    await manager.connect(websocket, channel)
    try:
        svc = MarketService()
        while True:
            # Receive any messages from client (keepalive)
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=30)
                if data == "ping":
                    await websocket.send_json({"type": "pong"})
            except asyncio.TimeoutError:
                pass

            # Fetch latest ticker data
            try:
                ticker = await svc.get_ticker_with_funding(symbol)
                await websocket.send_json({
                    "type": "ticker",
                    "data": ticker,
                    "symbol": symbol,
                })
            except Exception as e:
                await websocket.send_json({
                    "type": "error",
                    "message": str(e),
                })

            await asyncio.sleep(3)  # Poll every 3 seconds
    except WebSocketDisconnect:
        manager.disconnect(websocket, channel)


@router.websocket("/ws/positions")
async def ws_positions(websocket: WebSocket):
    """Real-time position updates."""
    channel = "positions"
    await manager.connect(websocket, channel)
    try:
        from services.portfolio import PortfolioService
        svc = PortfolioService()
        while True:
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=10)
                if data == "ping":
                    await websocket.send_json({"type": "pong"})
            except asyncio.TimeoutError:
                pass

            try:
                positions = await svc.get_positions()
                balance = await svc.get_balance()
                await websocket.send_json({
                    "type": "positions_update",
                    "positions": positions,
                    "balance": balance,
                })
            except Exception:
                pass

            await asyncio.sleep(5)
    except WebSocketDisconnect:
        manager.disconnect(websocket, channel)


@router.websocket("/ws/alerts")
async def ws_alerts(websocket: WebSocket):
    """Real-time alert notifications."""
    channel = "alerts"
    await manager.connect(websocket, channel)
    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        manager.disconnect(websocket, channel)


@router.websocket("/ws/logs")
async def ws_logs(websocket: WebSocket):
    """Real-time log streaming from the existing system."""
    channel = "logs"
    await manager.connect(websocket, channel)
    import os
    import stat

    log_path = "/Users/mac/trading-scanner/scanner.log"
    try:
        last_position = os.path.getsize(log_path) if os.path.exists(log_path) else 0
        while True:
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=2)
                if data == "ping":
                    await websocket.send_json({"type": "pong"})
            except asyncio.TimeoutError:
                pass

            if os.path.exists(log_path):
                current_size = os.path.getsize(log_path)
                if current_size > last_position:
                    with open(log_path) as f:
                        f.seek(last_position)
                        new_content = f.read()
                        if new_content.strip():
                            await websocket.send_json({
                                "type": "log",
                                "data": new_content.strip().split("\n")[-10:],
                            })
                    last_position = current_size

            await asyncio.sleep(2)
    except WebSocketDisconnect:
        manager.disconnect(websocket, channel)
    except Exception:
        manager.disconnect(websocket, channel)
