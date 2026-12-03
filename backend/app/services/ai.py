from typing import TypeVar

import httpx
from fastapi import HTTPException
from groq import APIError
from langchain_core.exceptions import OutputParserException
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import Customer, Order
from app.schemas.api import AIAnswer, AIEmailDraft, CustomerInsights


ResponseT = TypeVar("ResponseT", bound=BaseModel)


def _model():
    """Create the configured Groq chat model or report missing provider setup."""
    if not settings.groq_api_key:
        raise HTTPException(status_code=503, detail="Groq API credentials are not configured")
    try:
        from langchain_groq import ChatGroq

        return ChatGroq(model=settings.groq_model, api_key=settings.groq_api_key, temperature=0.4)
    except (ImportError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=f"Could not initialize the AI provider: {exc}") from exc


async def customer_context(db: AsyncSession, customer_id: int | None = None) -> str:
    """Build bounded customer and order facts for an AI prompt."""
    customers_query = select(Customer)
    if customer_id is not None:
        customers_query = customers_query.where(Customer.id == customer_id)
    customers = (await db.scalars(customers_query.limit(50))).all()
    if customer_id is not None and not customers:
        raise HTTPException(status_code=404, detail="Customer not found")
    lines = []
    for customer in customers:
        orders = (
            await db.scalars(select(Order).where(Order.customer_id == customer.id).limit(30))
        ).all()
        spend = sum(order.total for order in orders)
        lines.append(
            f"Customer: {customer.first_name} {customer.last_name}; email={customer.email}; "
            f"orders={len(orders)}; total_spend={spend:.2f}; statuses="
            f"{', '.join(order.status for order in orders) or 'none'}"
        )
    return "\n".join(lines) or "No customer records are available."


async def _structured_response(response_schema: type[ResponseT], prompt: str) -> ResponseT:
    """Await LangChain output and validate it against the requested Pydantic schema."""
    try:
        response = await _model().with_structured_output(response_schema).ainvoke(prompt)
    except (APIError, httpx.HTTPError) as exc:
        raise HTTPException(status_code=502, detail=f"AI provider request failed: {exc}") from exc
    except OutputParserException as exc:
        raise HTTPException(
            status_code=502,
            detail="AI provider returned an invalid structured response",
        ) from exc

    if isinstance(response, response_schema):
        return response
    try:
        return response_schema.model_validate(response)
    except (TypeError, ValidationError) as exc:
        raise HTTPException(
            status_code=502,
            detail="AI provider returned an invalid structured response",
        ) from exc


async def ask(db: AsyncSession, question: str, customer_id: int | None = None) -> AIAnswer:
    """Answer a CRM question using only the selected customer's stored data."""
    context = await customer_context(db, customer_id)
    prompt = (
        "You are a concise, privacy-conscious WooCommerce CRM assistant. "
        "Answer only from this CRM data. If it is insufficient, say so. "
        f"\nCRM data:\n{context}\n\nQuestion: {question}"
    )
    return await _structured_response(AIAnswer, prompt)


async def generate_insights(db: AsyncSession, customer_id: int | None = None) -> CustomerInsights:
    """Summarize buying activity and return grounded follow-up recommendations."""
    context = await customer_context(db, customer_id)
    prompt = (
        "Summarize customer buying activity and suggest practical follow-up opportunities. "
        "Use only the supplied CRM data. If it is insufficient, explain that in the summary "
        "and do not make speculative recommendations."
        f"\nCRM data:\n{context}"
    )
    return await _structured_response(CustomerInsights, prompt)


async def draft_email(
    db: AsyncSession,
    recipient: str,
    subject: str,
    body: str,
    customer_id: int | None = None,
) -> AIEmailDraft:
    """Draft a personalized email with separately structured subject and body fields."""
    context = await customer_context(db, customer_id)
    prompt = (
        "Write a concise, personalized email draft. Return the email subject and body "
        "as separate fields. Do not invent customer details."
        f"\nRecipient: {recipient}\nProposed subject: {subject}\n"
        f"Proposed message: {body}\nCustomer data:\n{context}"
    )
    return await _structured_response(AIEmailDraft, prompt)

