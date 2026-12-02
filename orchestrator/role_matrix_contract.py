"""Deterministic role-matrix acceptance for the pinned single-organization Core.

No live credentials, generated source or provider invocation.
"""
TEST_PATH = "tests/tests/test_baios_role_matrix_acceptance.py"
TRUSTED_TEST = """import json
from uuid import UUID, uuid4
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from bootstrap.container import Container
from presentation.http_api import create_app
from presentation.sandbox_identity import configured_identities
from psycopg import OperationalError

MEMBERS = "/v1/customer-club/members"
REPORT = "/v1/customer-club/report"
RECOMMENDATION = "/v1/customer-club/recommendation"
DATES = {"from_date": "2026-01-01", "to_date": "2026-01-31"}
IDENTITIES = [
    {"id": "synthetic-reader", "kind": "user", "role": "reader", "token": "synthetic-reader-token"},
    {"id": "synthetic-writer", "kind": "user", "role": "writer", "token": "synthetic-writer-token"},
    {"id": "synthetic-owner", "kind": "user", "role": "owner", "token": "synthetic-owner-token"},
    {"id": "synthetic-service", "kind": "service", "role": "writer", "token": "synthetic-service-token"},
]

def headers(role):
    return {"Authorization": "Bearer synthetic-" + role + "-token"}

@pytest.fixture
def sandbox(monkeypatch):
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps(IDENTITIES))
    container = Container(backend="memory")
    with TestClient(create_app(container)) as client:
        yield client, container

def test_unauthenticated_denied(sandbox):
    client, _ = sandbox
    assert client.get(REPORT, params=DATES).status_code == 401
    assert client.get(REPORT, params=DATES, headers=headers("unknown")).status_code == 401

def test_reader_cannot_enroll_or_record(sandbox):
    client, _ = sandbox
    assert client.post(MEMBERS, json={"mobile":"09000000001","consent":True}, headers=headers("reader")).status_code == 403
    assert client.post(MEMBERS + "/" + str(uuid4()) + "/activities", json={"activity_id":str(uuid4()),"kind":"visit"}, headers=headers("reader")).status_code == 403

def test_writer_cannot_read_owner_reports(sandbox):
    client, _ = sandbox
    for path in (REPORT, RECOMMENDATION):
        assert client.get(path, params=DATES, headers=headers("writer")).status_code == 403
        assert client.get(path, params=DATES, headers=headers("owner")).status_code == 200

def test_owner_cannot_read_individual_members(sandbox):
    client, _ = sandbox
    assert client.post(MEMBERS + "/lookup", json={"mobile":"09000000001"}, headers=headers("owner")).status_code == 403
    assert client.get(MEMBERS + "/" + str(uuid4()) + "/activities", headers=headers("owner")).status_code == 403

def test_service_cannot_confirm_human_action_or_be_owner(sandbox):
    client, _ = sandbox
    assert client.post("/v1/insurance/renewals/SYNTHETIC/follow-up", headers=headers("service")).status_code == 403
    with pytest.raises(RuntimeError):
        configured_identities(json.dumps([{"id":"synthetic","kind":"service","role":"owner","token":"synthetic-token"}]))

def test_audit_records_access_decisions(sandbox):
    client, container = sandbox
    repo = container.repository_provider.access_audit_repository
    for role, expected, decision in (("writer",403,"forbidden"),("owner",200,"allowed")):
        response = client.get(REPORT, params=DATES, headers=headers(role))
        assert response.status_code == expected
        record = repo.get_by_request_id(UUID(response.headers["X-Request-ID"]))
        assert record.decision == decision
        assert record.actor_role == role
        assert record.actor_id == "synthetic-" + role

def test_audit_failure_blocks_allowed_write(sandbox):
    client, container = sandbox
    repo = container.repository_provider.access_audit_repository
    with patch.object(repo, "record", side_effect=OperationalError("synthetic-private-marker")):
        response = client.post(MEMBERS, json={"mobile":"09000000001","consent":True}, headers=headers("writer"))
    assert response.status_code == 503
    assert response.json() == {"detail":"audit_unavailable"}
    assert client.post(MEMBERS + "/lookup", json={"mobile":"09000000001"}, headers=headers("writer")).status_code == 404

def test_no_credentials_in_error_or_logs(sandbox, caplog):
    client, _ = sandbox
    response = client.get(REPORT, params=DATES, headers=headers("writer"))
    assert response.status_code == 403
    assert "synthetic-writer-token" not in response.text
    assert "synthetic-writer-token" not in caplog.text
"""

def reviewed_role_manifest(changes):
    if type(changes) is not dict or changes != {TEST_PATH: TRUSTED_TEST}:
        return None
    return {TEST_PATH: TRUSTED_TEST}
