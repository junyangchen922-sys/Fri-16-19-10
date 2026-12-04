from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("marketplace", "0003_listing_image_upload_source")]

    operations = [
        migrations.CreateModel(
            name="BookLookupCache",
            fields=[
                ("isbn", models.CharField(max_length=13, primary_key=True, serialize=False)),
                ("metadata", models.JSONField()),
                ("fetched_at", models.DateTimeField(auto_now=True)),
            ],
        ),
    ]
