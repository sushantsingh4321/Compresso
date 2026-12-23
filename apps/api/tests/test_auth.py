from __future__ import annotations

from httpx import AsyncClient
from sqlalchemy import select

from app.models import User, UserSession

PASSWORD = "correct horse battery"


async def signup(client: AsyncClient, email: str = "Ada@Example.com") -> dict:
    r = await client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": PASSWORD, "display_name": "  Ada  "},
    )
    assert r.status_code == 201, r.text
    return r.json()


async def test_signup_creates_user_workspace_and_session(client: AsyncClient) -> None:
    body = await signup(client)
    assert body["user"]["email"] == "ada@example.com"
    assert body["user"]["display_name"] == "Ada"
    assert body["user"]["email_verified"] is False
    assert body["workspace"]["workspace_type"] == "personal"
    assert "password" not in str(body)

    cookie = client.cookies.get("compresso_session")
    assert cookie
    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["workspace"]["id"] == body["workspace"]["id"]


async def test_session_cookie_flags(client: AsyncClient) -> None:
    r = await client.post(
        "/api/v1/auth/signup", json={"email": "flags@example.com", "password": PASSWORD}
    )
    header = r.headers["set-cookie"].lower()
    assert "httponly" in header
    assert "samesite=lax" in header
    assert "path=/" in header


async def test_password_and_token_are_not_stored_in_plaintext(client: AsyncClient, app) -> None:
    await signup(client)
    token = client.cookies.get("compresso_session")
    async with app.state.db.sessionmaker() as db:
        user = await db.scalar(select(User))
        session = await db.scalar(select(UserSession))
    assert user.password_hash.startswith("$argon2id$")
    assert PASSWORD not in user.password_hash
    assert session.token_hash != token
    assert len(session.token_hash) == 64


async def test_duplicate_email_is_case_insensitive(client: AsyncClient) -> None:
    await signup(client, "dup@example.com")
    client.cookies.clear()
    r = await client.post(
        "/api/v1/auth/signup", json={"email": "DUP@example.com", "password": PASSWORD}
    )
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "email_taken"


async def test_short_password_rejected_without_echoing_input(client: AsyncClient) -> None:
    r = await client.post(
        "/api/v1/auth/signup", json={"email": "s@example.com", "password": "short-pw"}
    )
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"
    assert "short-pw" not in r.text


async def test_login_logout_cycle(client: AsyncClient) -> None:
    await signup(client)
    client.cookies.clear()

    bad = await client.post(
        "/api/v1/auth/login", json={"email": "ada@example.com", "password": "wrong password"}
    )
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "invalid_credentials"

    missing = await client.post(
        "/api/v1/auth/login", json={"email": "nobody@example.com", "password": PASSWORD}
    )
    assert missing.status_code == 401
    assert missing.json()["error"]["message"] == bad.json()["error"]["message"]

    ok = await client.post(
        "/api/v1/auth/login", json={"email": "ADA@example.com", "password": PASSWORD}
    )
    assert ok.status_code == 200
    old_token = client.cookies.get("compresso_session")
    assert (await client.get("/api/v1/auth/me")).status_code == 200

    out = await client.post("/api/v1/auth/logout")
    assert out.status_code == 204
    assert (await client.get("/api/v1/auth/me")).status_code == 401

    # The revoked token must stay invalid even if replayed.
    client.cookies.set("compresso_session", old_token)
    replay = await client.get("/api/v1/auth/me")
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "session_expired"


async def test_me_requires_authentication(client: AsyncClient) -> None:
    r = await client.get("/api/v1/auth/me")
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "not_authenticated"


async def test_forged_cookie_rejected(client: AsyncClient) -> None:
    client.cookies.set("compresso_session", "forged-token-value")
    r = await client.get("/api/v1/auth/me")
    assert r.status_code == 401


async def test_login_rate_limited_per_account(client: AsyncClient) -> None:
    await signup(client, "rl@example.com")
    client.cookies.clear()
    codes = []
    for _ in range(6):
        r = await client.post(
            "/api/v1/auth/login", json={"email": "rl@example.com", "password": "wrong password"}
        )
        codes.append(r.status_code)
    assert codes[:5] == [401] * 5
    assert codes[5] == 429


async def test_suspended_user_session_is_rejected(client: AsyncClient, app) -> None:
    await signup(client, "sus@example.com")
    async with app.state.db.sessionmaker() as db:
        user = await db.scalar(select(User).where(User.email == "sus@example.com"))
        user.status = "suspended"
        await db.commit()
    assert (await client.get("/api/v1/auth/me")).status_code == 401
