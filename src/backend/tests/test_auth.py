from tests.conftest import PASSWORD


def _activate(username: str, password: str) -> dict:
    return {"method": "password", "username": username, "password": password, "deviceId": "test-device-1"}


async def test_sign_in_returns_a_working_token(client, alice):
    r = await client.post("/api/activate", json=_activate("alice", PASSWORD))
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"session", "user"}
    assert body["user"]["username"] == "alice"
    assert body["user"]["employeeId"] == str(alice.id)

    auth = {"Authorization": f"Bearer {body['session']['token']}"}
    assert (await client.get("/api/items", headers=auth)).status_code == 200


async def test_sign_in_accepts_the_email_as_username(client, alice):
    r = await client.post("/api/activate", json=_activate("ALICE@example.com", PASSWORD))
    assert r.status_code == 200


async def test_wrong_password_is_rejected(client, alice):
    r = await client.post("/api/activate", json=_activate("alice", "wrong-password"))
    assert r.status_code == 401
    assert r.json() == {"errors": "The username or password you entered is incorrect."}


async def test_unknown_user_gets_the_same_answer(client):
    r = await client.post("/api/activate", json=_activate("nobody", "whatever"))
    assert r.status_code == 401
    assert r.json() == {"errors": "The username or password you entered is incorrect."}


async def test_refresh_and_logout(client, alice_auth):
    r = await client.post("/api/refresh", headers=alice_auth)
    assert r.status_code == 200
    assert r.json()["user"]["username"] == "alice"

    assert (await client.post("/api/logout", headers=alice_auth)).status_code == 204
    # The token no longer works.
    assert (await client.get("/api/items", headers=alice_auth)).status_code == 401
