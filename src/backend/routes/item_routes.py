# Simple CRUD for the mobile app. Mounted at API_PREFIX (see main.py). All bearer-protected;
# each user sees and changes only their own items. With DEV_AUTH_USER set (dev only), a
# request without a token acts as that user (core/device_auth.current_user_session).
#
#   GET    /items         {data: Item[]}   newest change first
#   GET    /items/{id}    Item
#   POST   /items         {title, description?} → Item (201)
#   PUT    /items/{id}    {title, description?} → Item
#   DELETE /items/{id}    204

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Response

from core.device_auth import current_user_session
from schemas.common import errors
from schemas.item import ItemIn, ItemList, ItemOut
from services import item_service

router = APIRouter()

Session = Annotated[dict, Depends(current_user_session)]
ItemId = Annotated[int, Path(ge=1)]


def _user(session: dict) -> int:
    return int(session["profile"]["employeeId"])


@router.get("/items", response_model=ItemList, responses=errors(401))
async def list_items(session: Session):
    return {"data": await item_service.list_items(_user(session))}


@router.get("/items/{item_id}", response_model=ItemOut, responses=errors(401, 404, 422))
async def get_item(item_id: ItemId, session: Session):
    return await item_service.get_item(_user(session), item_id)


@router.post("/items", status_code=201, response_model=ItemOut, responses=errors(401, 422))
async def create_item(body: ItemIn, session: Session):
    return await item_service.create_item(_user(session), body.title, body.description)


@router.put("/items/{item_id}", response_model=ItemOut, responses=errors(401, 404, 422))
async def update_item(item_id: ItemId, body: ItemIn, session: Session):
    return await item_service.update_item(_user(session), item_id, body.title, body.description)


@router.delete("/items/{item_id}", status_code=204, response_class=Response, responses=errors(401, 404, 422))
async def delete_item(item_id: ItemId, session: Session):
    await item_service.delete_item(_user(session), item_id)
    return Response(status_code=204)
