from datetime import datetime

import httpx
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import Customer, Order


def _client() -> httpx.AsyncClient:
    """Create an authenticated asynchronous WooCommerce API client."""
    if not all((settings.woocommerce_url, settings.woocommerce_consumer_key, settings.woocommerce_consumer_secret)):
        raise HTTPException(status_code=503, detail="WooCommerce credentials are not configured")
    return httpx.AsyncClient(
        base_url=f"{settings.woocommerce_url.rstrip('/')}/wp-json/wc/v3/",
        auth=(settings.woocommerce_consumer_key, settings.woocommerce_consumer_secret),
        timeout=20,
    )


async def _fetch_pages(client: httpx.AsyncClient, resource: str) -> list[dict]:
    """Asynchronously fetch bounded resource pages and reject malformed responses."""
    records: list[dict] = []
    try:
        for page in range(1, 21):
            response = await client.get(resource, params={"per_page": 100, "page": page})
            response.raise_for_status()
            batch = response.json()
            if not isinstance(batch, list):
                raise HTTPException(status_code=502, detail="WooCommerce returned an unexpected response")
            records.extend(batch)
            if len(batch) < 100:
                break
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"WooCommerce request failed: {exc}") from exc
    return records


async def sync_customers(db: AsyncSession) -> int:
    """Asynchronously fetch and upsert WooCommerce customers."""
    async with _client() as client:
        records = await _fetch_pages(client, "customers")
    for record in records:
        email = record.get("email") or ""
        if not email:
            continue
        external_id = str(record["id"])
        customer = await db.scalar(
            select(Customer).where(Customer.source == "woocommerce", Customer.external_id == external_id)
        )
        if customer is None:
            customer = await db.scalar(select(Customer).where(Customer.email == email))
        if customer is None:
            customer = Customer(email=email, source="woocommerce", external_id=external_id)
            db.add(customer)
        customer.source = "woocommerce"
        customer.external_id = external_id
        customer.first_name = record.get("first_name", "")
        customer.last_name = record.get("last_name", "")
        customer.email = email
        customer.phone = record.get("billing", {}).get("phone", "")
        customer.company = record.get("billing", {}).get("company", "")
    await db.commit()
    return len(records)


async def sync_orders(db: AsyncSession) -> int:
    """Asynchronously fetch and upsert WooCommerce orders."""
    async with _client() as client:
        records = await _fetch_pages(client, "orders")
    for record in records:
        external_id = str(record["id"])
        email = record.get("billing", {}).get("email", "")
        customer = await db.scalar(select(Customer).where(Customer.email == email)) if email else None
        order = await db.scalar(
            select(Order).where(Order.source == "woocommerce", Order.external_id == external_id)
        )
        if order is None:
            order = Order(source="woocommerce", external_id=external_id)
            db.add(order)
        order.customer_id = customer.id if customer else None
        order.customer_email = email
        order.number = str(record.get("number", external_id))
        order.status = record.get("status", "pending")
        order.total = float(record.get("total") or 0)
        order.currency = record.get("currency", "USD")
        order.ordered_at = datetime.fromisoformat(record["date_created"].replace("Z", "+00:00"))
    await db.commit()
    return len(records)

