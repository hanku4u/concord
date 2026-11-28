"""`05` stage 1: the error envelope, status mapping, request models, input rules, CSRF token, and Origin rule.

These run against a test-only router. The per-endpoint forms of T6 to T14, T55, and T56 run in the stages that add
those endpoints (`02`, `03`, `04`).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging

import pytest
from fastapi import APIRouter, Request
from fastapi.testclient import TestClient

from concord.app import create_app
from concord.errors import DOMAIN_ERRORS, STATUS, DomainError, forbidden, not_found
from concord.inputs import ChannelName, DisplayName, MessageBody, Password, RequestModel, ServerName, Username
from concord.origins import OriginPolicy
from concord.security import CSRF_HEADER, check_csrf, check_exact_origin, csrf_token

SECRET = b"concord-test-secret-" + b"x" * 32


class CreateMessage(RequestModel):
    body: MessageBody


class Register(RequestModel):
    username: Username
    password: Password
    display_name: DisplayName | None = None


class Names(RequestModel):
    server: ServerName | None = None
    channel: ChannelName | None = None


def client() -> TestClient:
    app = create_app()
    router = APIRouter()

    @router.post("/t/messages")
    def create_message(payload: CreateMessage) -> dict[str, int]:
        return {"length": len(payload.body)}

    @router.post("/t/register")
    def register(payload: Register) -> dict[str, str]:
        return {"username": payload.username}

    @router.post("/t/names")
    def names(payload: Names) -> dict[str, str | None]:
        return {"server": payload.server, "channel": payload.channel}

    @router.get("/t/missing")
    def missing() -> None:
        raise not_found()

    @router.get("/t/invisible")
    def invisible() -> None:
        raise not_found()

    @router.get("/t/visible-but-forbidden")
    def visible() -> None:
        raise forbidden()

    @router.get("/t/unnamed")
    def unnamed() -> None:
        raise DomainError("forbidden")

    @router.get("/t/boom")
    def boom() -> None:
        raise RuntimeError("database said: password=hunter2-concord-test-secret at host db.internal")

    @router.post("/t/state")
    def state(request: Request) -> dict[str, bool]:
        check_csrf(request, SECRET, "session-1")
        return {"ok": True}

    @router.post("/t/sign-in")
    def sign_in(request: Request) -> dict[str, bool]:
        check_exact_origin(request, OriginPolicy(frozenset({"https://chat.example.test"})))
        return {"ok": True}

    app.include_router(router)
    # raise_server_exceptions stays on: if any exception escaped the app, the test itself would fail.
    return TestClient(app)


def test_envelope_shape_and_request_id_header() -> None:
    response = client().get("/t/missing")
    body = response.json()
    assert response.status_code == 404
    assert set(body) == {"category", "domain_error", "message", "request_id"}
    assert body["category"] == "not_found" and body["domain_error"] == "NotFound"
    assert response.headers["X-Request-ID"] == body["request_id"]


def test_every_confirmed_identifier_maps_to_a_known_category() -> None:
    assert set(DOMAIN_ERRORS.values()) <= set(STATUS)
    with pytest.raises(ValueError):
        DomainError("forbidden", "NotFound")  # an identifier keeps its category
    with pytest.raises(ValueError):
        DomainError("forbidden", "SomethingInvented")


# T8 — authority-bearing fields are refused, not trusted.
@pytest.mark.parametrize("field", ["author", "instance", "role", "created_at", "stream_sequence", "deleted"])
def test_t8_authority_fields_are_rejected(field: str) -> None:
    c = client()
    refused = c.post("/t/messages", json={"body": "hi", field: "x"})
    assert refused.status_code == 422 and refused.json()["category"] == "validation_failed"
    assert {"field": "(unknown field)", "rule": "extra_forbidden"} in refused.json()["details"]["fields"]
    assert c.post("/t/messages", json={"body": "hi"}).status_code == 200


# T9 — unknown fields are refused, and a refusal never echoes the input.
def test_t9_unknown_field_rejected_without_echo() -> None:
    response = client().post("/t/register", json={"username": "alice", "password": "concord-test-secret-pw",
                                                  "surprise": "concord-test-secret-value"})
    assert response.status_code == 422
    assert "concord-test-secret" not in response.text


def test_malformed_json_is_a_validation_failure() -> None:
    response = client().post("/t/messages", content=b"{not json", headers={"content-type": "application/json"})
    assert response.status_code == 422 and response.json()["category"] == "validation_failed"


@pytest.mark.parametrize(("payload", "identifier"), [
    ({"username": "al", "password": "x" * 12}, "UsernameInvalid"),
    ({"username": "Alice.", "password": "x" * 12}, "UsernameInvalid"),
    ({"username": "-alice", "password": "x" * 12}, "UsernameInvalid"),
    ({"username": "Admin", "password": "x" * 12}, "UsernameReserved"),
    ({"username": "alice\n", "password": "x" * 12}, "UsernameInvalid"),
    ({"username": "\u212aelvin", "password": "x" * 12}, "UsernameInvalid"),
    ({"username": "alice", "password": "x" * 11}, "PasswordTooShort"),
    ({"username": "alice", "password": "x" * 129}, "PasswordTooLong"),
    ({"username": "alice", "password": "x" * 12, "display_name": "   "}, "DisplayNameInvalid"),
    ({"username": "alice", "password": "x" * 12, "display_name": "bad‮name"}, "DisplayNameInvalid"),
])
def test_input_rules_carry_their_identifiers(payload: dict, identifier: str) -> None:
    response = client().post("/t/register", json=payload)
    assert response.status_code == 422
    assert response.json()["domain_error"] == identifier
    assert "x" * 11 not in response.text


def test_input_rules_accept_and_normalize() -> None:
    c = client()
    assert c.post("/t/register", json={"username": "Alice_1", "password": "é" * 12}).json() == {
        "username": "alice_1"}
    assert c.post("/t/names", json={"server": "  Team  ", "channel": "General"}).json() == {
        "server": "Team", "channel": "general"}


@pytest.mark.parametrize(("payload", "identifier"), [
    ({"server": "x" * 101}, "ServerNameInvalid"),
    ({"server": "\u0007"}, "ServerNameInvalid"),
    ({"channel": "no spaces"}, "ChannelNameInvalid"),
    ({"channel": "x" * 81}, "ChannelNameInvalid"),
    ({"channel": "general\n"}, "ChannelNameInvalid"),
])
def test_name_rules(payload: dict, identifier: str) -> None:
    assert client().post("/t/names", json=payload).json()["domain_error"] == identifier


def test_message_length_is_counted_in_code_points() -> None:
    c = client()
    assert c.post("/t/messages", json={"body": "🙂" * 4000}).status_code == 200
    too_long = c.post("/t/messages", json={"body": "🙂" * 4001})
    assert too_long.json()["domain_error"] == "MessageTooLong"


# T11 — an unnamed denial carries a category and no invented identifier.
def test_t11_unnamed_denial_has_no_domain_error() -> None:
    body = client().get("/t/unnamed").json()
    assert body["category"] == "forbidden" and "domain_error" not in body


# T12 — an internal failure returns no detail and logs no secret, stack trace, or driver message.
def test_t12_internal_error_hides_detail(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    response = client().get("/t/boom")
    body = response.json()
    assert response.status_code == 500 and body["category"] == "internal" and "domain_error" not in body
    assert response.headers["X-Request-ID"] == body["request_id"]
    for text in (response.text, caplog.text):
        assert "hunter2" not in text and "db.internal" not in text and "Traceback" not in text
    assert body["request_id"] in caplog.text and "RuntimeError" in caplog.text


# T13 — an invisible resource and a missing one get the identical response; a visible one gets Forbidden.
def test_t13_not_found_does_not_disclose_existence() -> None:
    c = client()
    a, b = c.get("/t/missing"), c.get("/t/invisible")
    strip = lambda r: {k: v for k, v in r.json().items() if k != "request_id"}  # noqa: E731
    assert a.status_code == b.status_code == 404 and strip(a) == strip(b)
    assert c.get("/t/visible-but-forbidden").json()["domain_error"] == "Forbidden"


# T14 (token mechanics) — the derived synchronizer token.
def test_t14_token_is_the_hmac_of_the_session_id() -> None:
    expected = base64.urlsafe_b64encode(hmac.new(SECRET, b"session-1", hashlib.sha256).digest()).rstrip(b"=")
    assert csrf_token(SECRET, "session-1") == expected.decode()
    assert csrf_token(SECRET, "session-1") == csrf_token(SECRET, "session-1")  # two reads, two tabs: same token
    assert csrf_token(SECRET, "session-2") != csrf_token(SECRET, "session-1")
    assert csrf_token(SECRET + b"rotated", "session-1") != csrf_token(SECRET, "session-1")
    with pytest.raises(ValueError):
        csrf_token(b"short", "session-1")


@pytest.mark.parametrize("token", [None, "other-session", "rotated-secret"])
def test_t14_state_change_without_the_right_token_is_refused(token: str | None) -> None:
    headers = {}
    if token == "other-session":
        headers[CSRF_HEADER] = csrf_token(SECRET, "session-2")
    elif token == "rotated-secret":
        headers[CSRF_HEADER] = csrf_token(SECRET + b"old", "session-1")
    response = client().post("/t/state", headers=headers)
    assert response.status_code == 403 and response.json()["domain_error"] == "CsrfTokenInvalid"


def test_t14_state_change_with_the_token_succeeds() -> None:
    response = client().post("/t/state", headers={CSRF_HEADER: csrf_token(SECRET, "session-1")})
    assert response.json() == {"ok": True}


# T14 (Origin part) — registration and sign-in need an exactly matching Origin.
@pytest.mark.parametrize("origin", [None, "https://evil.example.test", "null", "https://chat.example.test.evil"])
def test_t14_sign_in_without_the_approved_origin_is_refused(origin: str | None) -> None:
    headers = {"origin": origin} if origin else {}
    response = client().post("/t/sign-in", headers=headers)
    assert response.status_code == 403 and response.json()["domain_error"] == "OriginNotApproved"


def test_t14_sign_in_with_the_approved_origin_passes() -> None:
    assert client().post("/t/sign-in", headers={"origin": "https://chat.example.test"}).json() == {"ok": True}


def test_t14_non_ascii_token_header_is_a_refusal_not_a_crash() -> None:
    response = client().post("/t/state", headers={CSRF_HEADER: b"\xe9abc"})
    assert response.status_code == 403 and response.json()["domain_error"] == "CsrfTokenInvalid"
