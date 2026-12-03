import asyncio
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import SessionLocal
from app.models import Communication, Customer, EmailTemplate, Order

CUSTOMERS = [
    {
        "external_id": "demo-customer-001",
        "first_name": "Avery",
        "last_name": "Chen",
        "email": "avery.chen@example.com",
        "phone": "555-0101",
        "company": "Northstar Coffee",
    },
    {
        "external_id": "demo-customer-002",
        "first_name": "Jordan",
        "last_name": "Ellis",
        "email": "jordan.ellis@example.com",
        "phone": "555-0102",
        "company": "Ellis Design Studio",
    },
    {
        "external_id": "demo-customer-003",
        "first_name": "Morgan",
        "last_name": "Reyes",
        "email": "morgan.reyes@example.com",
        "phone": "555-0103",
        "company": "Reyes & Co.",
    },
    {
        "external_id": "demo-customer-004",
        "first_name": "Taylor",
        "last_name": "Brooks",
        "email": "taylor.brooks@example.com",
        "phone": "555-0104",
        "company": "Brooks Market",
    },
    {
        "external_id": "demo-customer-005",
        "first_name": "Riley",
        "last_name": "Morgan",
        "email": "riley.morgan@example.com",
        "phone": "555-0105",
        "company": "Independent",
    },
]

ORDERS = [
    ("demo-order-1001", "DEMO-1001", "demo-customer-001", "completed", 84.50, 2),
    ("demo-order-1002", "DEMO-1002", "demo-customer-002", "processing", 129.00, 1),
    ("demo-order-1003", "DEMO-1003", "demo-customer-003", "pending", 46.25, 4),
    ("demo-order-1004", "DEMO-1004", "demo-customer-001", "completed", 32.00, 12),
    ("demo-order-1005", "DEMO-1005", "demo-customer-004", "on-hold", 215.75, 6),
    ("demo-order-1006", "DEMO-1006", "demo-customer-005", "completed", 58.90, 9),
]


async def seed_demo_data(db: AsyncSession) -> dict[str, int]:
    """Idempotently create or refresh fictional customers, orders, and email history."""
    customers_by_external_id = {}
    for fields in CUSTOMERS:
        customer = await db.scalar(
            select(Customer).where(
                Customer.source == "demo",
                Customer.external_id == fields["external_id"],
            )
        )
        if customer is None:
            customer = Customer(source="demo", **fields)
            db.add(customer)
        else:
            for key, value in fields.items():
                setattr(customer, key, value)
        await db.flush()
        customers_by_external_id[fields["external_id"]] = customer

    now = datetime.now(timezone.utc)
    for external_id, number, customer_key, status, total, days_ago in ORDERS:
        order = await db.scalar(
            select(Order).where(Order.source == "demo", Order.external_id == external_id)
        )
        if order is None:
            order = Order(source="demo", external_id=external_id)
            db.add(order)
        customer = customers_by_external_id[customer_key]
        order.customer_id = customer.id
        order.customer_email = customer.email
        order.number = number
        order.status = status
        order.total = total
        order.currency = "USD"
        order.ordered_at = now - timedelta(days=days_ago)

    template_fields = {
        "subject": "A little something for your next order",
        "body": "Hi {{first_name}}, thanks for being a customer. We hope to see you again soon!",
    }
    template = await db.scalar(
        select(EmailTemplate).where(EmailTemplate.name == "Demo - Customer follow-up")
    )
    if template is None:
        db.add(EmailTemplate(name="Demo - Customer follow-up", **template_fields))
    else:
        template.subject = template_fields["subject"]
        template.body = template_fields["body"]

    avery = customers_by_external_id["demo-customer-001"]
    communication_specs = [
        {
            "customer_id": avery.id,
            "recipient": avery.email,
            "subject": "[DEMO] Thanks for your recent order",
            "body": "Hi Avery, thank you for shopping with Northstar Coffee. We appreciate your support!",
            "status": "draft",
            "sent_at": None,
            "created_at": now - timedelta(hours=2),
        },
        {
            "customer_id": avery.id,
            "recipient": avery.email,
            "subject": "[DEMO] Your order is on its way",
            "body": "Hi Avery, your recent order has shipped. Thanks for shopping with us!",
            "status": "sent",
            "sent_at": now - timedelta(days=3),
            "created_at": now - timedelta(days=3, hours=1),
        },
    ]
    for fields in communication_specs:
        communication = await db.scalar(
            select(Communication).where(
                Communication.recipient == fields["recipient"],
                Communication.subject == fields["subject"],
            )
        )
        if communication is None:
            db.add(Communication(**fields))
        else:
            for key, value in fields.items():
                setattr(communication, key, value)

    await db.commit()
    return {
        "customers": len(CUSTOMERS),
        "orders": len(ORDERS),
        "email_templates": 1,
        "communications": len(communication_specs),
    }


async def _seed_and_report() -> None:
    """Seed the configured database and print the inserted record counts."""
    async with SessionLocal() as session:
        counts = await seed_demo_data(session)
        print(json.dumps(counts, sort_keys=True))


if __name__ == "__main__":
    asyncio.run(_seed_and_report())

