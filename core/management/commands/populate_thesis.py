"""Populate a local thesis installation through validated application operations."""
import random
import sqlite3
from collections import Counter
from datetime import datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from core.forms import ProductForm, BatchForm
from core.inventory import audit
from core.models import Product, Sale, User
from core.sales import checkout, return_sale

CATALOG = [
    ('Loratadine 10 mg', 'Tablet', 'Allergy', 1490),
    ('Fexofenadine 120 mg', 'Tablet', 'Allergy', 2190),
    ('Dexpanthenol 5%', 'Cream', 'Skin care', 1890),
    ('Zinc oxide 10%', 'Cream', 'Skin care', 1190),
    ('Vitamin D3 1000 IU', 'Tablet', 'Supplements', 1790),
    ('Magnesium 250 mg', 'Tablet', 'Supplements', 2390),
    ('Calcium 500 mg', 'Tablet', 'Supplements', 1590),
    ('Folic acid 400 mcg', 'Tablet', 'Supplements', 1290),
    ('Sodium chloride 0.9%', 'Spray', 'Nasal care', 1390),
    ('Artificial tears 0.2%', 'Drops', 'Eye care', 2490),
    ('Dexpanthenol lip balm', 'Balm', 'Skin care', 990),
    ('Oral electrolyte powder', 'Sachet', 'Digestive care', 690),
    ('Simethicone 80 mg', 'Tablet', 'Digestive care', 1690),
    ('Antiseptic wound spray', 'Spray', 'First aid', 1990),
    ('Sterile gauze 10 cm', 'Dressing', 'First aid', 790),
    ('Elastic support bandage', 'Bandage', 'First aid', 1190),
    ('Digital fever thermometer', 'Device', 'Devices', 3490),
    ('Vitamin B complex', 'Tablet', 'Supplements', 2290),
]


class Command(BaseCommand):
    help = 'Add realistic historical activity to the local thesis database without replacing existing records.'

    def handle(self, *args, **options):
        marker = uuid5(NAMESPACE_URL, 'khalis-thesis-activity-v1-0')
        if Sale.objects.filter(token=marker).exists():
            self.stdout.write('Activity already populated; no duplicates added.')
            return
        actor = User.objects.filter(is_active=True, role='admin').first()
        if not actor:
            raise CommandError('An active administrator is required.')
        db = Path(settings.DATABASES['default']['NAME'])
        backup = db.with_name(db.stem + '-before-thesis-' + timezone.now().strftime('%Y%m%d%H%M%S') + '.sqlite3')
        with sqlite3.connect(str(db)) as source, sqlite3.connect(str(backup)) as target:
            source.backup(target)
        self.stdout.write(f'Backup: {backup}')
        today = timezone.localdate()
        rng = random.Random(20261208)
        plans = []
        demand = Counter()
        for offset in range(60):
            date = today - timedelta(days=59-offset)
            for number in range(rng.randint(3, 10)):
                lines = [(index, rng.randint(1, 3)) for index in rng.sample(range(len(CATALOG)), rng.randint(1, 3))]
                demand.update(dict(lines))
                stamp = timezone.make_aware(datetime.combine(date, time(9, 0))) + timedelta(minutes=number*43+rng.randint(0, 20))
                if date == today:
                    stamp = min(stamp, timezone.now()-timedelta(minutes=20-number))
                plans.append((stamp, lines, rng.choice(['cash', 'card'])))
        with transaction.atomic():
            products = []
            opening = timezone.make_aware(datetime.combine(today-timedelta(days=60), time(8)))
            with patch('django.utils.timezone.now', return_value=opening):
                for index, (name, form, category, price) in enumerate(CATALOG):
                    barcode = str(5998100000000+index)
                    if Product.objects.filter(barcode=barcode).exists():
                        raise CommandError('Catalogue barcode collision; no changes committed.')
                    product_form = ProductForm(data=dict(name=name, dosage_form=form, barcode=barcode,
                        category=category, manufacturer='', selling_price=price,
                        purchase_cost=Decimal(price)*Decimal('0.55'), min_stock=25, prescription_required=False))
                    if not product_form.is_valid():
                        raise CommandError(str(product_form.errors))
                    product = product_form.save()
                    audit(actor, 'created', product)
                    products.append(product)
                    ending = rng.randint(3, 12) if index < 8 else rng.randint(65, 180)
                    batch_form = BatchForm(data=dict(product=product.pk, batch_number=f'KD-{today.year}-{index+1:03}',
                        expiry_date=today+timedelta(days=(index+1)*3 if index < 8 else 240+index*15),
                        quantity=demand[index]+ending, purchase_cost=product.purchase_cost, discount_percent=0))
                    if not batch_form.is_valid():
                        raise CommandError(str(batch_form.errors))
                    batch = batch_form.save()
                    audit(actor, 'created', batch)
            refunds = 0
            for index, (stamp, lines, payment) in enumerate(plans):
                with patch('django.utils.timezone.now', return_value=stamp):
                    sale = checkout([{'product_id':products[p].pk,'quantity':q} for p,q in lines],
                        payment, actor, uuid5(NAMESPACE_URL, f'khalis-thesis-activity-v1-{index}'))
                if index % 17 == 9:
                    with patch('django.utils.timezone.now', return_value=stamp+timedelta(minutes=10)):
                        return_sale(sale.pk, [{'sale_line_id':sale.lines.first().pk,'quantity':1}], actor,
                            uuid5(NAMESPACE_URL, f'khalis-thesis-return-v1-{index}'),
                            'Unopened item returned with receipt; wrong item purchased.')
                    refunds += 1
        self.stdout.write(self.style.SUCCESS(f'Added {len(products)} medicines and batches, {len(plans)} sales, {refunds} returns.'))
