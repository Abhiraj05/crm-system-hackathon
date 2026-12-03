import asyncio

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.database.session import Base
from app.models import Communication, Customer, EmailTemplate, Order
from app.schemas.api import CustomerResponse
from app.seed_demo import seed_demo_data


def test_demo_seed_is_repeatable_and_creates_related_records():
    async def verify_seed():
        engine = create_async_engine(
            "sqlite+aiosqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        testing_session = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
            async with testing_session() as db:
                expected_counts = {
                    "customers": 5,
                    "orders": 6,
                    "email_templates": 1,
                    "communications": 2,
                }
                assert await seed_demo_data(db) == expected_counts
                assert await seed_demo_data(db) == expected_counts
                assert await db.scalar(select(func.count(Customer.id))) == 5
                assert await db.scalar(select(func.count(Order.id))) == 6
                assert await db.scalar(select(func.count(EmailTemplate.id))) == 1
                assert await db.scalar(select(func.count(Communication.id))) == 2
                assert await db.scalar(
                    select(func.count(Order.id)).where(Order.customer_id.is_not(None))
                ) == 6
                customers = (await db.scalars(select(Customer))).all()
                assert len([CustomerResponse.model_validate(customer) for customer in customers]) == 5
        finally:
            await engine.dispose()

    asyncio.run(verify_seed())
