from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query
from pwdlib import PasswordHash
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_current_user, get_token_claims
from app.core.config import settings
from app.database.session import get_db
from app.models import Communication, Customer, EmailTemplate, Order, RevokedToken, User
from app.schemas.api import (
    AIAnswer,
    AIEmailDraft,
    CommunicationInput,
    CustomerInput,
    CustomerInsightsResponse,
    CustomerResponse,
    EmailDraftInput,
    LoginRequest,
    OrderResponse,
    QuestionInput,
    TemplateInput,
    TokenResponse,
)
from app.services import ai, mail, woocommerce

router = APIRouter()
password_hash = PasswordHash.recommended()
protected = [Depends(get_current_user)]


@router.post("/auth/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Validate credentials and issue a signed bearer token."""
    user = await db.scalar(select(User).where(User.email == payload.email))
    if user is None or not await run_in_threadpool(
        password_hash.verify, payload.password, user.password_hash
    ):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(hours=12)
    await db.execute(delete(RevokedToken).where(RevokedToken.expires_at <= now))
    token = jwt.encode(
        {"sub": str(user.id), "exp": expires_at, "jti": str(uuid4())},
        settings.secret_key,
        algorithm="HS256",
    )
    return TokenResponse(access_token=token)


@router.post("/auth/logout", status_code=204, dependencies=protected)
async def logout(
    claims: dict = Depends(get_token_claims),
    db: AsyncSession = Depends(get_db),
):
    """Revoke the current bearer token until it expires."""
    expires_at = datetime.fromtimestamp(claims["exp"], timezone.utc)
    await db.execute(
        delete(RevokedToken).where(RevokedToken.expires_at <= datetime.now(timezone.utc))
    )
    db.add(RevokedToken(jti=claims["jti"], expires_at=expires_at))
    await db.commit()


@router.get("/auth/me", dependencies=protected)
def current_user(user: User = Depends(get_current_user)):
    """Return the authenticated account's public identity."""
    return {"id": user.id, "email": user.email}


@router.get("/dashboard", dependencies=protected)
async def dashboard(db: AsyncSession = Depends(get_db)):
    """Return CRM totals with recent orders and communication activity."""
    recent = (await db.scalars(select(Order).order_by(Order.ordered_at.desc()).limit(5))).all()
    recent_communications = (await db.scalars(
        select(Communication).order_by(Communication.created_at.desc()).limit(5)
    )).all()
    activity = [
        {
            "id": f"order-{order.id}",
            "kind": "order",
            "description": f"Order #{order.number or order.id} · {order.status}",
            "created_at": order.ordered_at,
        }
        for order in recent
    ] + [
        {
            "id": f"communication-{communication.id}",
            "kind": "email",
            "description": f"{communication.status.capitalize()} email · {communication.subject}",
            "created_at": communication.sent_at or communication.created_at,
        }
        for communication in recent_communications
    ]
    activity.sort(key=lambda item: item["created_at"].timestamp(), reverse=True)
    return {
        "customers": await db.scalar(select(func.count(Customer.id))) or 0,
        "orders": await db.scalar(select(func.count(Order.id))) or 0,
        "revenue": await db.scalar(select(func.coalesce(func.sum(Order.total), 0))) or 0,
        "recent_orders": [OrderResponse.model_validate(order).model_dump(mode="json") for order in recent],
        "recent_activity": activity[:8],
    }


@router.get("/customers", response_model=list[CustomerResponse], dependencies=protected)
async def list_customers(q: str = "", db: AsyncSession = Depends(get_db)):
    """List customers, optionally matching a name, email, or company."""
    query = select(Customer).order_by(Customer.created_at.desc())
    if q:
        pattern = f"%{q}%"
        query = query.where(
            or_(
                Customer.first_name.ilike(pattern),
                Customer.last_name.ilike(pattern),
                Customer.email.ilike(pattern),
                Customer.company.ilike(pattern),
            )
        )
    return (await db.scalars(query.limit(500))).all()


@router.post("/customers", response_model=CustomerResponse, status_code=201, dependencies=protected)
async def create_customer(payload: CustomerInput, db: AsyncSession = Depends(get_db)):
    """Create a manually entered customer after checking for duplicate email."""
    if await db.scalar(select(Customer).where(Customer.email == payload.email)):
        raise HTTPException(status_code=409, detail="A customer with this email already exists")
    customer = Customer(**payload.model_dump())
    db.add(customer)
    await db.commit()
    await db.refresh(customer)
    return customer


@router.put("/customers/{customer_id}", response_model=CustomerResponse, dependencies=protected)
async def update_customer(customer_id: int, payload: CustomerInput, db: AsyncSession = Depends(get_db)):
    """Replace a customer's editable details and prevent duplicate email addresses."""
    customer = await db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    duplicate = await db.scalar(
        select(Customer).where(Customer.email == payload.email, Customer.id != customer_id)
    )
    if duplicate:
        raise HTTPException(status_code=409, detail="A customer with this email already exists")
    for key, value in payload.model_dump().items():
        setattr(customer, key, value)
    await db.commit()
    await db.refresh(customer)
    return customer


@router.delete("/customers/{customer_id}", status_code=204, dependencies=protected)
async def delete_customer(customer_id: int, db: AsyncSession = Depends(get_db)):
    """Delete a customer and retain their communications without a customer link."""
    customer = await db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    await db.execute(
        update(Communication)
        .where(Communication.customer_id == customer_id)
        .values(customer_id=None)
    )
    await db.delete(customer)
    await db.commit()


@router.get("/customers/{customer_id}/orders", response_model=list[OrderResponse], dependencies=protected)
async def customer_orders(customer_id: int, db: AsyncSession = Depends(get_db)):
    """Return the order history for one existing customer."""
    if await db.get(Customer, customer_id) is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    orders = select(Order).where(Order.customer_id == customer_id).order_by(Order.ordered_at.desc())
    return (await db.scalars(orders)).all()


@router.get("/orders", response_model=list[OrderResponse], dependencies=protected)
async def list_orders(
    status: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    db: AsyncSession = Depends(get_db),
):
    """List orders matching the requested status and date boundaries."""
    query = select(Order).order_by(Order.ordered_at.desc())
    if status:
        query = query.where(Order.status == status)
    if start_date:
        query = query.where(Order.ordered_at >= start_date)
    if end_date:
        query = query.where(Order.ordered_at <= end_date)
    return (await db.scalars(query.limit(1000))).all()


@router.post("/sync/customers", dependencies=protected)
async def sync_customers(db: AsyncSession = Depends(get_db)):
    """Synchronize customer records from the configured WooCommerce store."""
    return {"synced": await woocommerce.sync_customers(db)}


@router.post("/sync/orders", dependencies=protected)
async def sync_orders(db: AsyncSession = Depends(get_db)):
    """Synchronize order records from the configured WooCommerce store."""
    return {"synced": await woocommerce.sync_orders(db)}


@router.get("/email-templates", dependencies=protected)
async def list_templates(db: AsyncSession = Depends(get_db)):
    """List saved email templates for composing customer communications."""
    return (await db.scalars(select(EmailTemplate).order_by(EmailTemplate.created_at.desc()))).all()


@router.post("/email-templates", status_code=201, dependencies=protected)
async def create_template(payload: TemplateInput, db: AsyncSession = Depends(get_db)):
    """Save a reusable email template."""
    template = EmailTemplate(**payload.model_dump())
    db.add(template)
    await db.commit()
    await db.refresh(template)
    return template


@router.get("/communications", dependencies=protected)
async def list_communications(db: AsyncSession = Depends(get_db)):
    """List customer communications in newest-first order."""
    return (await db.scalars(select(Communication).order_by(Communication.created_at.desc()))).all()


@router.post("/communications", status_code=201, dependencies=protected)
async def create_communication(payload: CommunicationInput, db: AsyncSession = Depends(get_db)):
    """Create a draft communication and validate its optional customer link."""
    if payload.customer_id is not None and await db.get(Customer, payload.customer_id) is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    communication = Communication(**payload.model_dump())
    db.add(communication)
    await db.commit()
    await db.refresh(communication)
    return communication


@router.post("/communications/{communication_id}/approve", dependencies=protected)
async def approve_communication(communication_id: int, db: AsyncSession = Depends(get_db)):
    """Approve a draft before it can be sent."""
    communication = await db.get(Communication, communication_id)
    if communication is None:
        raise HTTPException(status_code=404, detail="Communication not found")
    if communication.status != "draft":
        raise HTTPException(status_code=409, detail="Only draft communications can be approved")
    communication.status = "approved"
    await db.commit()
    return {"id": communication.id, "status": communication.status}


@router.post("/communications/{communication_id}/send", dependencies=protected)
async def send_communication(communication_id: int, db: AsyncSession = Depends(get_db)):
    """Deliver an approved email and record its sent status and timestamp."""
    communication = await db.get(Communication, communication_id)
    if communication is None:
        raise HTTPException(status_code=404, detail="Communication not found")
    if communication.status != "approved":
        raise HTTPException(status_code=409, detail="Approve the communication before sending")
    await run_in_threadpool(
        mail.send_email,
        communication.recipient,
        communication.subject,
        communication.body,
    )
    communication.status = "sent"
    communication.sent_at = datetime.now(timezone.utc)
    await db.commit()
    return {"id": communication.id, "status": communication.status}


@router.post("/ai/ask", response_model=AIAnswer, dependencies=protected)
async def ask_question(payload: QuestionInput, db: AsyncSession = Depends(get_db)):
    """Answer a CRM question using an awaited, schema-validated AI response."""
    return await ai.ask(db, payload.question, payload.customer_id)


@router.post("/ai/insights", response_model=CustomerInsightsResponse, dependencies=protected)
async def generate_insights(
    customer_id: int | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    """Generate evidence-based customer insights and follow-up recommendations."""
    return {"insights": await ai.generate_insights(db, customer_id)}


@router.post("/ai/email-draft", response_model=AIEmailDraft, dependencies=protected)
async def draft_email(payload: EmailDraftInput, db: AsyncSession = Depends(get_db)):
    """Generate a personalized email subject and body for human review."""
    return await ai.draft_email(
        db,
        str(payload.recipient),
        payload.subject,
        payload.body,
        payload.customer_id,
    )


@router.get("/settings", dependencies=protected)
def integration_settings():
    """Report which integrations are configured without revealing secrets."""
    return {
        "woocommerce_configured": all(
            (settings.woocommerce_url, settings.woocommerce_consumer_key, settings.woocommerce_consumer_secret)
        ),
        "ai_configured": bool(settings.groq_api_key),
        "smtp_configured": bool(settings.smtp_host and settings.smtp_from),
    }

