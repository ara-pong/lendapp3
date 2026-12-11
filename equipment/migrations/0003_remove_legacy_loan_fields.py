from django.db import migrations


def check_equipment_is_available(apps, schema_editor):
    Equipment = apps.get_model("equipment", "Equipment")
    items = Equipment.objects.using(schema_editor.connection.alias)
    if items.exclude(status="available").exists():
        raise RuntimeError(
            "在庫あり以外の備品があります。第3回DBの備品を在庫ありにしてから再実行してください。"
        )


class Migration(migrations.Migration):
    dependencies = [
        ("equipment", "0002_category_loan"),
    ]

    operations = [
        migrations.RunPython(check_equipment_is_available, migrations.RunPython.noop),
        migrations.RemoveField(model_name="equipment", name="borrower"),
        migrations.RemoveField(model_name="equipment", name="due_date"),
    ]
