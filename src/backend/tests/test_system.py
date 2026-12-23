async def test_ping(client):
    r = await client.get("/api/ping")
    assert r.status_code == 204


async def test_openapi_documents_item_responses(client):
    paths = (await client.get("/api/openapi.json")).json()["paths"]
    ok = paths["/api/items"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
    assert ok == {"$ref": "#/components/schemas/ItemList"}
    assert "DeviceToken" in str(paths["/api/items"]["get"]["security"])
