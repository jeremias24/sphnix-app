from tortoise import fields, models


class UserItem(models.Model):
    """A record a user keeps in the mobile app (simple CRUD). Each user sees only their own."""

    id = fields.IntField(primary_key=True)
    user = fields.ForeignKeyField("models.User", related_name="user_items", on_delete=fields.CASCADE)
    title = fields.CharField(max_length=150)
    description = fields.TextField(null=True)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "user_items"
        ordering = ["-updated_at", "-id"]
