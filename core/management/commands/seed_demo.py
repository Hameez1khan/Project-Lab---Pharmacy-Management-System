"""Create a small, synthetic demonstration dataset for a fresh local installation."""
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from core.models import Batch, Product, Sale, User
from core.sales import checkout


CATALOG = (
    ("Paracetamol 500 mg", "Tablet", "5990000000001", "Pain relief", "MediHealth", "890.00", "420.00", 30, False),
    ("Ibuprofen 400 mg", "Tablet", "5990000000002", "Pain relief", "MediHealth", "1120.00", "560.00", 25, False),
    ("Amoxicillin 500 mg", "Capsule", "5990000000003", "Antibiotic", "PharmaCare", "1980.00", "990.00", 20, True),
    ("Cetirizine 10 mg", "Tablet", "5990000000004", "Allergy", "Northstar", "1380.00", "650.00", 20, False),
    ("Omeprazole 20 mg", "Capsule", "5990000000005", "Digestive", "PharmaCare", "1650.00", "780.00", 18, False),
    ("Vitamin C 1000 mg", "Effervescent tablet", "5990000000006", "Supplements", "Wellness Labs", "1290.00", "540.00", 25, False),
    ("Saline Nasal Spray", "Spray", "5990000000007", "Respiratory", "ClearAir", "1540.00", "720.00", 15, False),
    ("Lubricating Eye Drops", "Drops", "5990000000008", "Eye care", "ClearView", "2100.00", "980.00", 12, False),
    ("Digital Thermometer", "Device", "5990000000009", "Devices", "CareTech", "3850.00", "2100.00", 8, False),
    ("Blood Glucose Test Strips", "Strips", "5990000000010", "Diagnostic", "CareTech", "6400.00", "3700.00", 10, False),
    ("Hydrocortisone 1%", "Cream", "5990000000011", "Dermatology", "Dermalab", "1750.00", "810.00", 12, False),
    ("Oral Rehydration Salts", "Sachet", "5990000000012", "Digestive", "Wellness Labs", "760.00", "290.00", 25, False),
)


class Command(BaseCommand):
    help = "Create a synthetic Khalis Dawa demonstration catalogue and recent sales."

    def add_arguments(self, parser):
        parser.add_argument("--username", required=True, help="Administrator username to create or use.")
        parser.add_argument("--password", required=True, help="Password only used when creating the administrator.")
        parser.add_argument("--with-sales", action="store_true", help="Add synthetic sales over the past 14 days.")

    @transaction.atomic
    def handle(self, *args, **options):
        username = options["username"].strip()
        if not username:
            raise CommandError("Username is required.")
        actor, created = User.objects.get_or_create(username=username, defaults={"role": User.Role.ADMIN})
        if created:
            actor.set_password(options["password"])
            actor.save(update_fields=["password"])
        elif not actor.is_admin:
            raise CommandError("The selected account is not an active administrator.")

        today = timezone.localdate()
        products = []
        for index, row in enumerate(CATALOG, 1):
            name, form, barcode, category, maker, selling, cost, minimum, rx = row
            product, _ = Product.objects.get_or_create(
                barcode=barcode,
                defaults={"name": name, "dosage_form": form, "category": category,
                          "manufacturer": maker, "selling_price": Decimal(selling),
                          "purchase_cost": Decimal(cost), "min_stock": minimum,
                          "prescription_required": rx},
            )
            products.append(product)
            for suffix, expiry, quantity, discount in (
                ("A", today + timedelta(days=35 + index), 140, 0),
                ("B", today + timedelta(days=365 + index), 100, 10 if index in (2, 4, 7) else 0),
            ):
                Batch.objects.get_or_create(product=product, batch_number=f"KD{today:%y%m}-{index:02d}{suffix}",
                    defaults={"expiry_date": expiry, "quantity": quantity, "purchase_cost": Decimal(cost), "discount_percent": discount})

        added_sales = 0
        if options["with_sales"] and not Sale.objects.exists():
            for day in range(14, 0, -1):
                first = products[day % len(products)]
                second = products[(day * 3) % len(products)]
                sale = checkout([
                    {"product_id": first.pk, "quantity": 1 + day % 3},
                    {"product_id": second.pk, "quantity": 1},
                ], "cash" if day % 2 else "card", actor, uuid4(),
                    "Demo Customer" if first.prescription_required or second.prescription_required else "",
                    "123456789" if first.prescription_required or second.prescription_required else "")
                Sale.objects.filter(pk=sale.pk).update(created_at=timezone.now() - timedelta(days=day))
                added_sales += 1

        self.stdout.write(self.style.SUCCESS(
            f"Synthetic dataset ready: {len(products)} catalogue products; {added_sales} recent sales; administrator {'created' if created else 'reused'}: {username}."
        ))
