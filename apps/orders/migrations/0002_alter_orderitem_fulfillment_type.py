# Generated for CUSTOMIZE_FROM_STOCK fulfillment_type change

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('orders', '0001_initial'),
    ]

    # The existing SQL schema owns these tables. Update migration state only.
    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.AlterField(
                    model_name='orderitem',
                    name='fulfillment_type',
                    field=models.CharField(
                        choices=[
                            ('IN_STOCK', 'Có sẵn'),
                            ('CUSTOMIZE_FROM_STOCK', 'Tùy chỉnh từ mẫu có sẵn'),
                        ],
                        max_length=20,
                    ),
                ),
            ],
        ),
    ]
