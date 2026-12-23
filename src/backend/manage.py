"""Admin commands, like `php artisan`. Run inside the API container:

    docker exec -it sphnix-api python manage.py <command> [options]

    create-user     --username U [--email E] [--first F] [--last L] [--employee-no N]
                    [--department D] [--position P]        (asks for the password)
    set-password    USERNAME                                (asks; signs out every device)
    deactivate      USERNAME                                (can't sign in; devices signed out)
    activate        USERNAME
    list-users
"""

import argparse
import asyncio
import getpass
import sys

from fastapi import HTTPException
from tortoise import Tortoise

from core import device_auth
from core.config import settings
from models import User, UserItem
from services import auth_service


def _ask_password() -> str:
    while True:
        first = getpass.getpass("Password: ")
        if len(first) < settings.PASSWORD_MIN_LENGTH:
            print(f"At least {settings.PASSWORD_MIN_LENGTH} characters.")
            continue
        if first != getpass.getpass("Again: "):
            print("They don't match.")
            continue
        return first


async def _user(username: str) -> User:
    user = await User.get_or_none(username=auth_service.normalize(username))
    if user is None:
        sys.exit(f"No user {username!r}.")
    return user


async def create_user(a) -> None:
    username = auth_service.normalize(a.username)
    email = auth_service.normalize(a.email) if a.email else None
    if await User.exists(username=username):
        sys.exit(f"Username {username!r} is taken.")
    if email and await User.exists(email=email):
        sys.exit(f"Email {email!r} is taken.")
    from core.security import hash_password

    user = await User.create(
        username=username,
        email=email,
        password_hash=hash_password(a.password or _ask_password()),
        first_name=a.first,
        last_name=a.last,
        employee_no=a.employee_no,
        department=a.department,
        position=a.position,
    )
    print(f"Created user {user.id} {user.username}.")


async def set_password(a) -> None:
    user = await _user(a.username)
    await auth_service.set_password(user, a.password or _ask_password())
    print(f"Password set; {await device_auth.end_all_sessions(user.id)} device(s) signed out.")


async def set_active(a, active: bool) -> None:
    user = await _user(a.username)
    user.is_active = active
    await user.save(update_fields=["is_active", "updated_at"])
    msg = "activated" if active else f"deactivated; {await device_auth.end_all_sessions(user.id)} device(s) signed out"
    print(f"{user.username} {msg}.")


async def list_users(_) -> None:
    for u in await User.all().order_by("id"):
        n = await UserItem.filter(user_id=u.id).count()
        print(f"{u.id:>5}  {u.username:<20} {u.email or '-':<30} {'active' if u.is_active else 'DISABLED':<8} {n} item(s)")


def main() -> None:
    p = argparse.ArgumentParser(prog="manage.py", description="Sphnix admin commands")
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("create-user")
    c.add_argument("--username", required=True)
    c.add_argument("--email")
    c.add_argument("--first")
    c.add_argument("--last")
    c.add_argument("--employee-no")
    c.add_argument("--department")
    c.add_argument("--position")
    c.add_argument("--password", help=argparse.SUPPRESS)  # scripts/tests only; prompts otherwise
    c.set_defaults(run=create_user)

    c = sub.add_parser("set-password")
    c.add_argument("username")
    c.add_argument("--password", help=argparse.SUPPRESS)
    c.set_defaults(run=set_password)

    c = sub.add_parser("deactivate")
    c.add_argument("username")
    c.set_defaults(run=lambda a: set_active(a, False))

    c = sub.add_parser("activate")
    c.add_argument("username")
    c.set_defaults(run=lambda a: set_active(a, True))

    sub.add_parser("list-users").set_defaults(run=list_users)

    args = p.parse_args()

    async def run() -> None:
        await Tortoise.init(config=settings.TORTOISE_CONFIG)
        try:
            await args.run(args)
        finally:
            await Tortoise.close_connections()

    try:
        asyncio.run(run())
    except HTTPException as exc:
        # Services raise HTTPException for the API; on the CLI just print the message.
        detail = exc.detail.get("errors") if isinstance(exc.detail, dict) else exc.detail
        sys.exit(f"Error: {detail}")


if __name__ == "__main__":
    main()
