"""Phase 0 smoke tests for health, schema, and Swagger docs endpoints."""

import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_health_endpoint_returns_200(api_client: APIClient) -> None:
    response = api_client.get("/api/health/")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


@pytest.mark.django_db
def test_schema_and_swagger_docs_accessible(api_client: APIClient) -> None:
    schema_response = api_client.get("/api/schema/")
    assert schema_response.status_code == 200

    docs_response = api_client.get("/api/docs/")
    assert docs_response.status_code == 200
