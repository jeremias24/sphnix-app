# Tortoise loads every model from this package ("models" in core/config.py), like
# Laravel's app/Models. Schema changes go through Aerich migrations (src/backend/migrations).
from models.user import User
from models.user_item import UserItem

__all__ = ["User", "UserItem"]
