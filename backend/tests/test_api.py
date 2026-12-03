def test_customer_crud_and_search(client):
    created = client.post(
        "/api/customers",
        json={
            "first_name": "Ari",
            "last_name": "Patel",
            "email": "ari@example.com",
            "phone": "555-0123",
            "company": "Northwind",
        },
    )
    assert created.status_code == 201
    customer_id = created.json()["id"]

    found = client.get("/api/customers", params={"q": "Northwind"})
    assert found.status_code == 200
    assert [customer["id"] for customer in found.json()] == [customer_id]

    updated = client.put(
        f"/api/customers/{customer_id}",
        json={
            "first_name": "Ari",
            "last_name": "Patel",
            "email": "ari@example.com",
            "phone": "555-9999",
            "company": "Northwind",
        },
    )
    assert updated.json()["phone"] == "555-9999"
    assert client.delete(f"/api/customers/{customer_id}").status_code == 204
    assert client.get("/api/customers").json() == []


def test_customers_require_authentication(client):
    from app.api.deps import get_current_user
    from app.main import app

    app.dependency_overrides.pop(get_current_user)
    response = client.get("/api/customers")
    assert response.status_code == 401


def test_logout_revokes_current_token_and_allows_a_new_login(client):
    from app.api.deps import get_current_user
    from app.main import app

    app.dependency_overrides.pop(get_current_user)
    login = client.post(
        "/api/auth/login",
        json={"email": "test@example.com", "password": "test-password"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    assert client.get("/api/auth/me", headers=headers).status_code == 200
    assert client.post("/api/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/auth/me", headers=headers).status_code == 401

    next_login = client.post(
        "/api/auth/login",
        json={"email": "test@example.com", "password": "test-password"},
    )
    assert next_login.status_code == 200
    assert client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {next_login.json()['access_token']}"},
    ).status_code == 200


def test_startup_migrates_database_and_bootstraps_admin(client):
    from app.api.deps import get_current_user
    from app.core.config import settings
    from app.database.session import get_db
    from app.main import app

    app.dependency_overrides.pop(get_db)
    app.dependency_overrides.pop(get_current_user)
    response = client.post(
        "/api/auth/login",
        json={"email": settings.admin_email, "password": settings.admin_password},
    )
    assert response.status_code == 200
    assert response.json()["access_token"]


def test_integration_status_does_not_expose_secrets(client):
    response = client.get("/api/settings")
    assert response.status_code == 200
    assert set(response.json()) == {"woocommerce_configured", "ai_configured", "smtp_configured"}


def test_woocommerce_customer_sync_upserts_records(client, monkeypatch):
    from app.services import woocommerce

    record = {
        "id": 41,
        "email": "sync@example.com",
        "first_name": "Sam",
        "last_name": "Rivera",
        "billing": {"phone": "555-0101", "company": "Contoso"},
    }

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return [record]

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            pass

        async def get(self, *_args, **_kwargs):
            return Response()

    monkeypatch.setattr(woocommerce, "_client", FakeClient)
    assert client.post("/api/sync/customers").json() == {"synced": 1}
    assert client.post("/api/sync/customers").json() == {"synced": 1}
    customers = client.get("/api/customers").json()
    assert len(customers) == 1
    assert customers[0]["email"] == "sync@example.com"
    assert customers[0]["phone"] == "555-0101"
    assert customers[0]["source"] == "woocommerce"


def test_integrations_report_missing_configuration(client, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "woocommerce_url", "")
    monkeypatch.setattr(settings, "woocommerce_consumer_key", "")
    monkeypatch.setattr(settings, "woocommerce_consumer_secret", "")
    monkeypatch.setattr(settings, "groq_api_key", "")
    assert client.post("/api/sync/customers").status_code == 503
    response = client.post("/api/ai/ask", json={"question": "Summarize customer orders"})
    assert response.status_code == 503
    assert response.json()["detail"] == "Groq API credentials are not configured"


def test_ai_routes_return_structured_responses(client, monkeypatch):
    from app.schemas.api import AIAnswer, AIEmailDraft, CustomerInsights
    from app.services import ai

    async def answer(_db, _question, _customer_id):
        return AIAnswer(answer="A grounded response.")

    async def insights(_db, _customer_id):
        return CustomerInsights(summary="Two recent orders.", recommendations=["Send a follow-up."])

    async def draft(_db, recipient, subject, _body, _customer_id):
        assert recipient == "customer@example.com"
        assert subject == "Order update"
        return AIEmailDraft(subject="Thanks for your order", body="We appreciate your business.")

    monkeypatch.setattr(ai, "ask", answer)
    monkeypatch.setattr(ai, "generate_insights", insights)
    monkeypatch.setattr(ai, "draft_email", draft)

    assert client.post("/api/ai/ask", json={"question": "What happened?"}).json() == {
        "answer": "A grounded response."
    }
    assert client.post("/api/ai/insights").json() == {
        "insights": {
            "summary": "Two recent orders.",
            "recommendations": ["Send a follow-up."],
        }
    }
    assert client.post(
        "/api/ai/email-draft",
        json={
            "recipient": "customer@example.com",
            "subject": "Order update",
            "body": "Thanks for shopping.",
        },
    ).json() == {
        "subject": "Thanks for your order",
        "body": "We appreciate your business.",
    }


def test_dashboard_includes_customer_order_and_activity_totals(client):
    response = client.get("/api/dashboard")
    assert response.status_code == 200
    assert response.json()["customers"] == 0
    assert response.json()["orders"] == 0
    assert response.json()["recent_activity"] == []


def test_communications_require_approval_before_send(client):
    created = client.post(
        "/api/communications",
        json={"recipient": "customer@example.com", "subject": "Thanks", "body": "Thank you for your order."},
    )
    communication_id = created.json()["id"]
    assert created.json()["status"] == "draft"
    assert client.post(f"/api/communications/{communication_id}/send").status_code == 409
    assert client.post(f"/api/communications/{communication_id}/approve").json()["status"] == "approved"
    assert client.post(f"/api/communications/{communication_id}/approve").status_code == 409
    assert client.post(f"/api/communications/{communication_id}/send").status_code == 503

