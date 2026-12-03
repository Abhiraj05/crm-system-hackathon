import asyncio

import httpx
import pytest
from fastapi import HTTPException

from app.services.woocommerce import _fetch_pages


def test_invalid_duplicate_and_missing_customer_cases(client):
    invalid = client.post(
        "/api/customers",
        json={"email": "not-an-email"},
    )
    assert invalid.status_code == 422

    customer = {
        "first_name": "Casey",
        "last_name": "Taylor",
        "email": "casey.taylor@example.com",
    }
    assert client.post("/api/customers", json=customer).status_code == 201
    assert client.post("/api/customers", json=customer).status_code == 409
    assert client.put("/api/customers/9999", json=customer).status_code == 404
    assert client.delete("/api/customers/9999").status_code == 404


def test_customer_delete_detaches_existing_communications(client):
    customer_response = client.post(
        "/api/customers",
        json={"email": "linked@example.com", "first_name": "Linked"},
    )
    customer_id = customer_response.json()["id"]
    communication_response = client.post(
        "/api/communications",
        json={
            "customer_id": customer_id,
            "recipient": "linked@example.com",
            "subject": "Follow-up",
            "body": "Thanks for your order.",
        },
    )
    assert communication_response.status_code == 201

    assert client.delete(f"/api/customers/{customer_id}").status_code == 204
    communications = client.get("/api/communications").json()
    assert len(communications) == 1
    assert communications[0]["customer_id"] is None


def test_invalid_bearer_token_is_rejected(client):
    from app.api.deps import get_current_user
    from app.main import app

    app.dependency_overrides.pop(get_current_user)
    response = client.get(
        "/api/customers",
        headers={"Authorization": "Bearer not-a-valid-token"},
    )
    assert response.status_code == 401


def test_woocommerce_pagination_stops_after_the_final_partial_page():
    class Response:
        def __init__(self, records):
            self.records = records

        def raise_for_status(self):
            pass

        def json(self):
            return self.records

    class FakeClient:
        def __init__(self):
            self.pages = []

        async def get(self, _resource, *, params):
            self.pages.append(params["page"])
            records = [{}] * (100 if params["page"] == 1 else 17)
            return Response(records)

    async def fetch():
        client = FakeClient()
        records = await _fetch_pages(client, "customers")
        return client.pages, records

    pages, records = asyncio.run(fetch())
    assert pages == [1, 2]
    assert len(records) == 117


def test_woocommerce_pagination_is_bounded():
    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return [{}] * 100

    class FakeClient:
        def __init__(self):
            self.calls = 0

        async def get(self, _resource, *, params):
            self.calls += 1
            assert params["page"] == self.calls
            return Response()

    async def fetch():
        client = FakeClient()
        records = await _fetch_pages(client, "orders")
        return client.calls, records

    calls, records = asyncio.run(fetch())
    assert calls == 20
    assert len(records) == 2000


@pytest.mark.parametrize(
    "response_data",
    [
        {"message": "unexpected object"},
        None,
    ],
)
def test_woocommerce_rejects_non_list_payloads(response_data):
    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return response_data

    class FakeClient:
        async def get(self, _resource, *, params):
            assert params["page"] == 1
            return Response()

    with pytest.raises(HTTPException) as error:
        asyncio.run(_fetch_pages(FakeClient(), "customers"))
    assert error.value.status_code == 502


def test_woocommerce_network_errors_are_reported_as_bad_gateway():
    class FakeClient:
        async def get(self, _resource, *, params):
            request = httpx.Request("GET", "https://store.example/customers")
            raise httpx.ConnectError("connection refused", request=request)

    with pytest.raises(HTTPException) as error:
        asyncio.run(_fetch_pages(FakeClient(), "customers"))
    assert error.value.status_code == 502
    assert "WooCommerce request failed" in error.value.detail
