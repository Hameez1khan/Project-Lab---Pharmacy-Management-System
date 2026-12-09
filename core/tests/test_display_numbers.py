from decimal import Decimal
from django.test import SimpleTestCase
from core.templatetags.words import grouped

class DisplayNumberTests(SimpleTestCase):
    def test_grouping_and_precision(self):
        self.assertEqual(grouped(382504), '382,504')
        self.assertEqual(grouped(19980), '19,980')
        self.assertEqual(grouped(Decimal('1234.50'), 2), '1,234.50')
        self.assertEqual(grouped(-12345, 0), '-12,345')
        self.assertEqual(grouped(0, 0), '0')
        self.assertEqual(grouped('2026-12-01'), '2026-12-01')
        self.assertEqual(grouped('Medicine'), 'Medicine')
