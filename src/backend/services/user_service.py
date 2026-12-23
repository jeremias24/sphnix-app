from models import User


def profile(user: User) -> dict:
    """What a device session keeps about the user (refreshed on /refresh).
    Never includes the password hash."""
    return {
        "id": str(user.id),
        "employeeId": user.id,
        "employeeNo": user.employee_no,
        "username": user.username,
        "fullName": user.full_name,
        "firstName": user.first_name,
        "lastName": user.last_name,
        "email": user.email,
        "section": user.section,
        "department": user.department,
        "division": user.division,
        "position": user.position,
    }


def public_user(profile: dict) -> dict:
    """The app's User type (src/types/index.ts in the mobile app)."""
    return {
        "id": profile.get("id"),
        "employeeId": str(profile["employeeId"]),
        "employeeNo": profile.get("employeeNo"),
        "username": profile.get("username") or "",
        "fullName": profile.get("fullName"),
        "firstName": profile.get("firstName"),
        "lastName": profile.get("lastName"),
        "email": profile.get("email"),
        "section": profile.get("section"),
        "department": profile.get("department"),
        "division": profile.get("division"),
        "position": profile.get("position"),
    }


async def active_user(user_id: int) -> User | None:
    return await User.get_or_none(id=user_id, is_active=True)


async def active_user_by_username(username: str) -> User | None:
    return await User.get_or_none(username=username, is_active=True)
