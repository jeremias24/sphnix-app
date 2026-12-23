from fastapi import HTTPException

from core.timefmt import local_iso
from models import UserItem


def to_dict(item: UserItem) -> dict:
    """The app's Item type (src/types/index.ts in the mobile app)."""
    return {
        "id": item.id,
        "title": item.title,
        "description": item.description,
        "createdAt": local_iso(item.created_at),
        "updatedAt": local_iso(item.updated_at),
    }


async def _owned(user_id: int, item_id: int) -> UserItem:
    # Someone else's item is a 404, not a 403: never confirm it exists.
    item = await UserItem.get_or_none(id=item_id, user_id=user_id)
    if item is None:
        raise HTTPException(404, "Item not found.")
    return item


async def list_items(user_id: int) -> list[dict]:
    return [to_dict(i) for i in await UserItem.filter(user_id=user_id)]


async def get_item(user_id: int, item_id: int) -> dict:
    return to_dict(await _owned(user_id, item_id))


async def create_item(user_id: int, title: str, description: str | None) -> dict:
    item = await UserItem.create(user_id=user_id, title=title, description=description)
    return to_dict(item)


async def update_item(user_id: int, item_id: int, title: str, description: str | None) -> dict:
    item = await _owned(user_id, item_id)
    item.title = title
    item.description = description
    await item.save()
    return to_dict(item)


async def delete_item(user_id: int, item_id: int) -> None:
    item = await _owned(user_id, item_id)
    await item.delete()
