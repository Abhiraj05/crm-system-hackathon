import asyncio

from fastapi import HTTPException
import pytest

from app.schemas.api import AIAnswer, AIEmailDraft, CustomerInsights
from app.services import ai


@pytest.mark.parametrize(
    ("operation", "expected_schema", "model_output", "expected"),
    [
        ("ask", AIAnswer, {"answer": "A grounded answer"}, AIAnswer(answer="A grounded answer")),
        (
            "generate_insights",
            CustomerInsights,
            {"summary": "Recent activity is steady.", "recommendations": ["Follow up next week."]},
            CustomerInsights(
                summary="Recent activity is steady.",
                recommendations=["Follow up next week."],
            ),
        ),
        (
            "draft_email",
            AIEmailDraft,
            {"subject": "Thanks again", "body": "We appreciate your order."},
            AIEmailDraft(subject="Thanks again", body="We appreciate your order."),
        ),
    ],
)
def test_ai_services_await_structured_langchain_output(
    monkeypatch, operation, expected_schema, model_output, expected
):
    observed = {}

    class FakeRunnable:
        async def ainvoke(self, prompt):
            observed["prompt"] = prompt
            return model_output

    class FakeModel:
        def with_structured_output(self, schema):
            observed["schema"] = schema
            return FakeRunnable()

    async def fake_customer_context(db, customer_id=None):
        assert db is None
        assert customer_id is None
        return "A customer has two orders."

    monkeypatch.setattr(ai, "customer_context", fake_customer_context)
    monkeypatch.setattr(ai, "_model", lambda: FakeModel())

    async def invoke():
        if operation == "ask":
            return await ai.ask(None, "What should I know?")
        if operation == "generate_insights":
            return await ai.generate_insights(None)
        return await ai.draft_email(
            None,
            "customer@example.com",
            "Order update",
            "Thanks for shopping.",
        )

    result = asyncio.run(invoke())

    assert observed["schema"] is expected_schema
    assert "A customer has two orders." in observed["prompt"]
    assert result == expected


def test_ai_services_report_invalid_structured_output(monkeypatch):
    class FakeRunnable:
        async def ainvoke(self, prompt):
            assert isinstance(prompt, str)
            return {"answer": ""}

    class FakeModel:
        def with_structured_output(self, schema):
            assert schema is AIAnswer
            return FakeRunnable()

    async def fake_customer_context(db, customer_id=None):
        assert db is None
        assert customer_id is None
        return "CRM data"

    monkeypatch.setattr(ai, "customer_context", fake_customer_context)
    monkeypatch.setattr(ai, "_model", lambda: FakeModel())

    with pytest.raises(HTTPException) as error:
        asyncio.run(ai.ask(None, "What happened?"))

    assert error.value.status_code == 502
