from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError
from accounts.models import User


class Command(BaseCommand):
    help = "Grant or revoke the limited Content moderators role for an existing user."

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("--revoke", action="store_true")

    def handle(self, *args, **options):
        try:
            user = User.objects.get(username=options["username"])
        except User.DoesNotExist as exc:
            raise CommandError("User not found. Register the account first.") from exc
        if user.is_staff or user.is_superuser:
            raise CommandError("Use an ordinary account for this limited role; staff/superuser flags are not changed.")
        group, _ = Group.objects.get_or_create(name="Content moderators")
        permission = Permission.objects.get(content_type__app_label="moderation", codename="moderate_content")
        group.permissions.add(permission)
        if options["revoke"]:
            user.groups.remove(group)
        else:
            user.groups.add(group)
        self.stdout.write("Moderator role revoked." if options["revoke"] else "Moderator role granted (no Django admin access).")
