"""Add repeatable thesis purchasing records through the normal business services."""
import sqlite3
from pathlib import Path
from datetime import timedelta
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from core.models import User, Supplier, Product, PurchaseOrder
from core.inventory import audit
from core.purchasing import save_order, transition_order, receive_delivery


@transaction.atomic
def populate(actor):
    products = list(Product.objects.filter(active=True, purchase_cost__gt=0).exclude(name__icontains='debug').order_by('name'))
    if len(products) < 3:
        raise CommandError('At least three active medicines with purchase costs are required.')
    suppliers = []
    for name, contact, lead in [
        ('Danube Medical Supply', 'Anna Varga', 3),
        ('Pannon Healthcare Distribution', 'Peter Szabo', 5),
        ('Central Pharma Logistics', 'Eszter Kovacs', 4),
        ('Buda Health Wholesale', 'Daniel Toth', 7),
    ]:
        supplier, created = Supplier.objects.get_or_create(name=name, defaults={
            'contact_person': contact, 'lead_time_days': lead, 'active': True})
        if created:
            audit(actor, 'supplier_saved', supplier)
        suppliers.append(supplier)
    statuses = ['fully_received', 'fully_received', 'partially_received', 'cancelled',
                'ordered', 'ordered', 'partially_received', 'pending', 'pending', 'draft', 'draft', 'ordered']
    today = timezone.localdate()
    added = 0
    for index, status in enumerate(statuses):
        notes = f'Scheduled replenishment / purchasing reference RP-{index+1:03d}.'
        if PurchaseOrder.objects.filter(notes=notes).exists():
            continue
        supplier = suppliers[index % len(suppliers)]
        ordered = today - timedelta(days=14-index)
        items = []
        for offset in range(3):
            product = products[(index*3+offset) % len(products)]
            items.append({'product_id': product.pk, 'quantity': [12, 24, 36, 48][(index+offset)%4],
                          'unit_cost': product.purchase_cost})
        order = save_order(supplier.pk, ordered, ordered+timedelta(days=supplier.lead_time_days),
                           items, actor, notes)
        if status != 'draft':
            transition_order(order.pk, 'pending', actor)
        if status in ('ordered', 'partially_received', 'fully_received'):
            transition_order(order.pk, 'ordered', actor)
        if status == 'cancelled':
            transition_order(order.pk, 'cancelled', actor)
        if status in ('partially_received', 'fully_received'):
            received = []
            for line in order.lines.all():
                received.append({'product_id': line.product_id, 'order_line_id': line.pk,
                    'quantity': line.quantity if status == 'fully_received' else line.quantity//2,
                    'unit_cost': line.unit_cost, 'batch_number': f'RP-{index+1:03d}-{line.product_id}',
                    'expiry_date': today+timedelta(days=365+index*20)})
            receive_delivery(supplier.pk, f'DN-RP-{index+1:03d}', today, received, actor,
                             'Supplier delivery checked against the purchase order.', order.pk)
        added += 1
    return added


class Command(BaseCommand):
    help = 'Populate realistic purchasing activity without replacing existing records.'

    def handle(self, *args, **options):
        actor = User.objects.filter(is_active=True, role='admin').order_by('pk').first()
        if not actor:
            raise CommandError('An active administrator is required.')
        database = Path(settings.DATABASES['default']['NAME'])
        backup = database.with_name(f'purchasing-before-{timezone.now():%Y%m%d-%H%M%S}.sqlite3')
        with sqlite3.connect(database) as source, sqlite3.connect(backup) as destination:
            source.backup(destination)
        self.stdout.write(f'Backup: {backup}')
        self.stdout.write(self.style.SUCCESS(f'Added {populate(actor)} purchase orders.'))
