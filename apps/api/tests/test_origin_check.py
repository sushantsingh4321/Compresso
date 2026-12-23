from httpx import AsyncClient

PASSWORD = "correct horse battery"


async def _signed_in(client: AsyncClient) -> None:
    r = await client.post(
        "/api/v1/auth/signup", json={"email": "o@example.com", "password": PASSWORD}
    )
    assert r.status_code == 201


async def test_cross_origin_unsafe_request_with_cookie_is_rejected(client: AsyncClient) -> None:
    await _signed_in(client)
    r = await client.post("/api/v1/auth/logout", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "origin_rejected"
    # Still signed in.
    assert (await client.get("/api/v1/auth/me")).status_code == 200


async def test_missing_origin_with_cookie_is_rejected(client: AsyncClient) -> None:
    await _signed_in(client)
    del client.headers["Origin"]
    r = await client.post("/api/v1/auth/logout")
    assert r.status_code == 403


async def test_referer_fallback_is_accepted(client: AsyncClient) -> None:
    await _signed_in(client)
    del client.headers["Origin"]
    r = await client.post(
        "/api/v1/auth/logout", headers={"Referer": "http://localhost:3000/app/settings"}
    )
    assert r.status_code == 204


async def test_safe_methods_are_not_origin_checked(client: AsyncClient) -> None:
    await _signed_in(client)
    r = await client.get("/api/v1/auth/me", headers={"Origin": "https://evil.example"})
    # Reading is allowed by this middleware; browsers still block cross-origin reads (no CORS).
    assert r.status_code == 200
    assert "access-control-allow-origin" not in r.headers
