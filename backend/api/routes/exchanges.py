"""Exchange management API routes — add/list/delete exchange API keys."""

import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from models.database import get_db
from models.models import Exchange
from core.crypto_utils import encrypt, decrypt
from core.exchange import ExchangeGateway

router = APIRouter(tags=["exchanges"], prefix="/exchanges")


@router.get("/")
async def list_exchanges(db: AsyncSession = Depends(get_db)):
    """List all configured exchanges (without exposing secrets)."""
    result = await db.execute(select(Exchange).where(Exchange.is_active == True))
    exchanges = result.scalars().all()
    return [
        {
            "id": e.id,
            "name": e.name,
            "is_testnet": e.is_testnet,
            "is_active": e.is_active,
            "has_api_key": bool(e.api_key_encrypted),
            "created_at": e.created_at.isoformat() if e.created_at else None,
        }
        for e in exchanges
    ]


@router.post("/")
async def add_exchange(
    name: str,
    api_key: str,
    api_secret: str,
    passphrase: str = "",
    is_testnet: bool = False,
    db: AsyncSession = Depends(get_db),
):
    """Add a new exchange configuration."""
    # Validate exchange is supported
    if name not in ExchangeGateway.SUPPORTED_EXCHANGES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported exchange '{name}'. Supported: {list(ExchangeGateway.SUPPORTED_EXCHANGES.keys())}"
        )

    # Test the connection before saving
    try:
        exchange = await ExchangeGateway.get_exchange(
            exchange_name=name, api_key=api_key, api_secret=api_secret, testnet=is_testnet
        )
        await exchange.load_markets()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Connection test failed: {str(e)}")

    exchange_record = Exchange(
        name=name,
        api_key_encrypted=encrypt(api_key),
        api_secret_encrypted=encrypt(api_secret),
        passphrase_encrypted=encrypt(passphrase) if passphrase else None,
        is_testnet=is_testnet,
        is_active=True,
    )
    db.add(exchange_record)
    await db.commit()
    await db.refresh(exchange_record)

    return {
        "id": exchange_record.id,
        "name": name,
        "is_testnet": is_testnet,
        "is_active": True,
        "message": f"{name} added successfully",
    }


@router.delete("/{exchange_id}")
async def remove_exchange(exchange_id: int, db: AsyncSession = Depends(get_db)):
    """Remove an exchange configuration."""
    result = await db.execute(select(Exchange).where(Exchange.id == exchange_id))
    exchange = result.scalar_one_or_none()
    if not exchange:
        raise HTTPException(status_code=404, detail="Exchange not found")
    await db.delete(exchange)
    await db.commit()
    return {"status": "deleted", "id": exchange_id}


@router.post("/{exchange_id}/test")
async def test_exchange_connection(exchange_id: int, db: AsyncSession = Depends(get_db)):
    """Test connection to a saved exchange."""
    result = await db.execute(select(Exchange).where(Exchange.id == exchange_id))
    exchange = result.scalar_one_or_none()
    if not exchange:
        raise HTTPException(status_code=404, detail="Exchange not found")

    try:
        inst = await ExchangeGateway.get_exchange(
            exchange_name=exchange.name,
            api_key=decrypt(exchange.api_key_encrypted),
            api_secret=decrypt(exchange.api_secret_encrypted),
            testnet=exchange.is_testnet,
        )
        await inst.load_markets()
        balance = await inst.fetch_balance()
        total = balance.get("total", {})
        return {
            "status": "connected",
            "exchange": exchange.name,
            "balances": {k: float(v) for k, v in total.items() if float(v) > 0},
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Connection failed: {str(e)}")
