from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    dependencies = [("orders", "0001_initial")]

    operations = [
        migrations.AlterField(
            model_name="order",
            name="status",
            field=models.CharField(
                choices=[
                    ("to_pay", "To pay"),
                    ("to_ship", "To ship"),
                    ("to_receive", "To receive"),
                    ("to_review", "To review"),
                    ("completed", "Completed"),
                    ("refund_requested", "Refund requested"),
                    ("refunded", "Refunded"),
                    ("cancelled", "Cancelled"),
                ],
                db_index=True,
                default="to_pay",
                max_length=16,
            ),
        ),
        migrations.AlterField(
            model_name="orderevent",
            name="from_status",
            field=models.CharField(blank=True, max_length=16),
        ),
        migrations.AlterField(
            model_name="orderevent",
            name="to_status",
            field=models.CharField(max_length=16),
        ),
        migrations.RemoveConstraint(model_name="order", name="unique_open_order_per_listing"),
        migrations.AddConstraint(
            model_name="order",
            constraint=models.UniqueConstraint(
                fields=["listing"],
                condition=Q(status__in=["to_pay", "to_ship", "to_receive", "to_review", "refund_requested"]),
                name="unique_open_order_per_listing",
            ),
        ),
    ]
