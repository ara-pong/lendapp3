from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("equipment", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Category",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=50, verbose_name="カテゴリ名")),
            ],
            options={
                "verbose_name": "カテゴリ",
                "verbose_name_plural": "カテゴリ",
            },
        ),
        migrations.AddField(
            model_name="equipment",
            name="category",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                to="equipment.category", verbose_name="カテゴリ",
            ),
        ),
        migrations.CreateModel(
            name="Loan",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("borrowed_at", models.DateTimeField(auto_now_add=True, verbose_name="貸出日時")),
                ("due_date", models.DateField(verbose_name="返却予定日")),
                ("returned_at", models.DateTimeField(blank=True, null=True, verbose_name="返却日時")),
                ("borrower", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="loans", to=settings.AUTH_USER_MODEL)),
                ("equipment", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="loans", to="equipment.equipment")),
            ],
            options={
                "ordering": ["-borrowed_at"],
                "verbose_name": "貸出履歴",
                "verbose_name_plural": "貸出履歴",
            },
        ),
    ]
