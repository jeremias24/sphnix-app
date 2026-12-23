from tortoise import fields, models


class User(models.Model):
    """A person who can sign in to the app. `id` is the employeeId the app shows."""

    id = fields.IntField(primary_key=True)
    username = fields.CharField(max_length=50, unique=True)  # stored lower-case
    email = fields.CharField(max_length=150, unique=True, null=True)  # stored lower-case
    password_hash = fields.CharField(max_length=255)
    password_changed_at = fields.DatetimeField(null=True)

    employee_no = fields.CharField(max_length=30, null=True)
    first_name = fields.CharField(max_length=60, null=True)
    last_name = fields.CharField(max_length=60, null=True)
    section = fields.CharField(max_length=100, null=True)
    department = fields.CharField(max_length=100, null=True)
    division = fields.CharField(max_length=100, null=True)
    position = fields.CharField(max_length=100, null=True)

    # Inactive users can't sign in, and their devices are refused on /refresh.
    is_active = fields.BooleanField(default=True)
    last_login_at = fields.DatetimeField(null=True)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "users"

    @property
    def full_name(self) -> str:
        return " ".join(p for p in (self.first_name, self.last_name) if p) or self.username

    def __str__(self) -> str:
        return self.username
