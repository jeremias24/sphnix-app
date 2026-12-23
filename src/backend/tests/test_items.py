from core.config import settings
from tests.conftest import bearer, make_user

URL = "/api/items"


async def test_requires_a_token(client):
    r = await client.get(URL)
    assert r.status_code == 401
    assert r.json() == {"errors": "This device is not activated."}


async def test_rejects_an_unknown_token(client):
    r = await client.get(URL, headers={"Authorization": "Bearer not-a-real-token"})
    assert r.status_code == 401


async def test_create_read_update_delete(client, alice_auth):
    r = await client.post(URL, headers=alice_auth, json={"title": "  First  ", "description": "a\nb"})
    assert r.status_code == 201
    item = r.json()
    assert item["title"] == "First"  # trimmed
    assert item["description"] == "a\nb"  # newlines kept
    assert set(item) == {"id", "title", "description", "createdAt", "updatedAt"}

    r = await client.get(URL, headers=alice_auth)
    assert r.status_code == 200
    assert [i["id"] for i in r.json()["data"]] == [item["id"]]

    r = await client.get(f"{URL}/{item['id']}", headers=alice_auth)
    assert r.json()["title"] == "First"

    r = await client.put(f"{URL}/{item['id']}", headers=alice_auth, json={"title": "Renamed", "description": "  "})
    assert r.status_code == 200
    assert r.json()["title"] == "Renamed"
    assert r.json()["description"] is None  # blank → null

    r = await client.delete(f"{URL}/{item['id']}", headers=alice_auth)
    assert r.status_code == 204
    assert r.content == b""

    r = await client.get(f"{URL}/{item['id']}", headers=alice_auth)
    assert r.status_code == 404
    assert r.json() == {"errors": "Item not found."}


async def test_blank_title_is_rejected(client, alice_auth):
    r = await client.post(URL, headers=alice_auth, json={"title": "   "})
    assert r.status_code == 422
    assert r.json()["errors"] == "title: Enter a title."
    assert r.json()["fields"] == {"title": "Enter a title."}


async def test_too_long_title_is_rejected(client, alice_auth):
    r = await client.post(URL, headers=alice_auth, json={"title": "x" * 151})
    assert r.status_code == 422


async def test_users_only_see_their_own_items(client, alice_auth):
    r = await client.post(URL, headers=alice_auth, json={"title": "Alice's"})
    item_id = r.json()["id"]
    bob_auth = await bearer(await make_user("bob"))

    assert (await client.get(URL, headers=bob_auth)).json() == {"data": []}
    # Someone else's item is a 404, never a 403, so its existence isn't confirmed.
    assert (await client.get(f"{URL}/{item_id}", headers=bob_auth)).status_code == 404
    assert (await client.put(f"{URL}/{item_id}", headers=bob_auth, json={"title": "x"})).status_code == 404
    assert (await client.delete(f"{URL}/{item_id}", headers=bob_auth)).status_code == 404
    # ...and it is untouched.
    assert (await client.get(f"{URL}/{item_id}", headers=alice_auth)).json()["title"] == "Alice's"


async def test_dev_auth_user_allows_requests_without_a_token(client, alice):
    settings.DEV_AUTH_USER = "alice"
    r = await client.post(URL, json={"title": "No token"})
    assert r.status_code == 201
    assert (await client.get(URL)).json()["data"][0]["title"] == "No token"

    # A wrong token is still refused, so the app's sign-out-on-revoke keeps working.
    assert (await client.get(URL, headers={"Authorization": "Bearer nope"})).status_code == 401


async def test_dev_auth_user_is_ignored_when_docs_are_off(client, alice):
    settings.DEV_AUTH_USER = "alice"
    settings.DOCS_ENABLED = False  # = production
    assert (await client.get(URL)).status_code == 401
