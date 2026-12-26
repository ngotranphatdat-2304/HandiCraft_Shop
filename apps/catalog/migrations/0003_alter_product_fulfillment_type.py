# Generated for CUSTOMIZE_FROM_STOCK fulfillment_type change

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('catalog', '0002_alter_category_options_alter_product_options_and_more'),
    ]

    # The existing SQL schema owns these tables. Update migration state only.
    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.AlterField(
                    model_name='product',
                    name='fulfillment_type',
                    field=models.CharField(
                        choices=[
                            ('IN_STOCK', 'Có sẵn'),
                            ('CUSTOMIZE_FROM_STOCK', 'Tùy chỉnh từ mẫu có sẵn'),
                        ],
                        default='IN_STOCK',
                        max_length=20,
                    ),
                ),
            ],
        ),
    ]
