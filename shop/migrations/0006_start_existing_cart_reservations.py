from datetime import timedelta

from django.db import migrations
from django.utils import timezone


def expire_existing_reservations(apps, schema_editor):
    CartItem = apps.get_model('shop', 'CartItem')
    CartItem.objects.using(schema_editor.connection.alias).filter(stock_reserved=True).update(
        reserved_until=timezone.now() + timedelta(minutes=20),
    )


class Migration(migrations.Migration):
    dependencies = [('shop', '0005_cartitem_reserved_until')]
    operations = [migrations.RunPython(expire_existing_reservations, migrations.RunPython.noop)]
