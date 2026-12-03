from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    """Credentials submitted to the login endpoint."""

    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    """Bearer token returned after successful authentication."""

    access_token: str
    token_type: str = "bearer"


class CustomerInput(BaseModel):
    """Editable fields accepted when creating or updating a customer."""

    first_name: str = ""
    last_name: str = ""
    email: EmailStr
    phone: str = ""
    company: str = ""


class CustomerResponse(CustomerInput):
    """Customer profile returned by customer endpoints."""

    id: int
    source: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class OrderResponse(BaseModel):
    """Order fields exposed to dashboard and order-history clients."""

    id: int
    customer_id: int | None
    customer_email: str
    number: str
    status: str
    total: float
    currency: str
    ordered_at: datetime
    model_config = ConfigDict(from_attributes=True)


class TemplateInput(BaseModel):
    """Validated content for a reusable email template."""

    name: str = Field(min_length=1, max_length=150)
    subject: str = Field(min_length=1, max_length=255)
    body: str = Field(min_length=1)


class CommunicationInput(BaseModel):
    """Recipient and content used to create a communication draft."""

    customer_id: int | None = None
    recipient: EmailStr
    subject: str = Field(min_length=1, max_length=255)
    body: str = Field(min_length=1)


class EmailDraftInput(BaseModel):
    """Customer context and proposed content for AI email generation."""

    customer_id: int | None = None
    recipient: EmailStr
    subject: str = Field(min_length=1, max_length=255)
    body: str = ""


class QuestionInput(BaseModel):
    """CRM question and optional customer scope for the AI assistant."""

    question: str = Field(min_length=3, max_length=2000)
    customer_id: int | None = None


class AIAnswer(BaseModel):
    """Structured answer generated from CRM records."""

    answer: str = Field(
        min_length=1,
        description="A concise answer grounded in the supplied CRM data.",
    )


class CustomerInsights(BaseModel):
    """Structured customer summary and actionable recommendations."""

    summary: str = Field(description="A concise summary of the customer's buying activity.")
    recommendations: list[str] = Field(
        description="Specific, evidence-based follow-up recommendations."
    )


class CustomerInsightsResponse(BaseModel):
    """Envelope returned by the customer-insights endpoint."""

    insights: CustomerInsights


class AIEmailDraft(BaseModel):
    """Structured subject and body returned by AI email drafting."""

    subject: str = Field(min_length=1, max_length=255)
    body: str = Field(min_length=1)

