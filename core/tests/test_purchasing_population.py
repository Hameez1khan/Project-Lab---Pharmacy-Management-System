from django.test import TestCase
from django.urls import reverse
from core.models import User, Product, PurchaseOrder, Delivery, Batch
from core.management.commands.populate_purchasing import populate


class PurchasingPopulationTests(TestCase):
    def test_population_is_consistent_and_repeatable(self):
        admin = User.objects.create_user('manager', role='admin')
        for index in range(3):
            Product.objects.create(name=f'Medicine {index}', barcode=f'12345678900{index}',
                selling_price=1000, purchase_cost=600, min_stock=10)
        self.assertEqual(populate(admin), 12)
        self.assertEqual(Delivery.objects.count(), 4)
        self.assertEqual(set(PurchaseOrder.objects.values_list('status', flat=True)),
            {'draft', 'pending', 'ordered', 'partially_received', 'fully_received', 'cancelled'})
        quantities = list(Batch.objects.values_list('pk', 'quantity'))
        self.assertEqual(populate(admin), 0)
        self.assertEqual(list(Batch.objects.values_list('pk', 'quantity')), quantities)
        for order in PurchaseOrder.objects.all():
            self.assertEqual(order.total, sum(line.quantity * line.unit_cost for line in order.lines.all()))
        self.client.force_login(admin)
        self.assertContains(self.client.get(reverse('orders')), 'Danube Medical Supply')
