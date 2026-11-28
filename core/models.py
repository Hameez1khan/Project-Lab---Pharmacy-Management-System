from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q
from django.core.validators import MinValueValidator, RegexValidator

class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Administrator"
        PHARMACIST = "pharmacist", "Pharmacist"
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.PHARMACIST)

    @property
    def is_admin(self):
        return self.is_active and (self.role == self.Role.ADMIN or self.is_superuser)

class LoginAttempt(models.Model):
    key = models.CharField(max_length=64, unique=True)
    count = models.PositiveIntegerField(default=0)
    started_at = models.DateTimeField()

class AuditEvent(models.Model):
    actor = models.ForeignKey(User, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=80)
    entity = models.CharField(max_length=80, blank=True)
    entity_id = models.CharField(max_length=80, blank=True)
    before = models.JSONField(default=dict)
    after = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

class Product(models.Model):
    name = models.CharField(max_length=180)
    dosage_form = models.CharField(max_length=100)
    barcode = models.CharField(max_length=14, unique=True, validators=[RegexValidator(r"^[0-9]{8,14}$", code="barcode")])
    category = models.CharField(max_length=100)
    manufacturer = models.CharField(max_length=120, blank=True)
    selling_price = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    purchase_cost = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    min_stock = models.PositiveIntegerField(default=10)
    prescription_required = models.BooleanField(default=False)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name", "pk"]
        constraints = [models.CheckConstraint(condition=Q(selling_price__gte=0) & Q(purchase_cost__gte=0), name="product_nonnegative_prices")]

    def __str__(self):
        return self.name

class Batch(models.Model):
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="batches")
    batch_number = models.CharField(max_length=80)
    expiry_date = models.DateField()
    quantity = models.PositiveIntegerField(default=0)
    purchase_cost = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    discount_percent = models.PositiveSmallIntegerField(default=0)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["expiry_date", "pk"]
        constraints = [models.UniqueConstraint(fields=["product", "batch_number"], name="unique_product_batch"),
            models.CheckConstraint(condition=Q(purchase_cost__gte=0) & Q(discount_percent__lte=100), name="batch_valid_cost_discount")]

    def __str__(self):
        return f"{self.product.name} / {self.batch_number}"

class Sale(models.Model):
    cashier = models.ForeignKey(User, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    payment_method = models.CharField(max_length=10, choices=[("cash","Cash"),("card","Card")])
    total = models.DecimalField(max_digits=14, decimal_places=2)
    token = models.UUIDField(unique=True)
    request_hash = models.CharField(max_length=64)

class SaleLine(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.PROTECT, related_name="lines")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    product_name = models.CharField(max_length=180)
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    subtotal = models.DecimalField(max_digits=14, decimal_places=2)

class Allocation(models.Model):
    line = models.ForeignKey(SaleLine, on_delete=models.PROTECT, related_name="allocations")
    batch = models.ForeignKey(Batch, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField()
    expiry_date = models.DateField()
    batch_number = models.CharField(max_length=80)

class Prescription(models.Model):
    line = models.OneToOneField(SaleLine, on_delete=models.PROTECT, related_name="prescription")
    customer_name = models.CharField(max_length=120)
    customer_identity = models.CharField(max_length=9)

class SaleReturn(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.PROTECT, related_name="returns")
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    total = models.DecimalField(max_digits=14, decimal_places=2)
    reason = models.CharField(max_length=500)
    token = models.UUIDField(unique=True)
    request_hash = models.CharField(max_length=64)

class ReturnLine(models.Model):
    return_record = models.ForeignKey(SaleReturn, on_delete=models.PROTECT, related_name="lines")
    sale_line = models.ForeignKey(SaleLine, on_delete=models.PROTECT, related_name="returns")
    quantity = models.PositiveIntegerField()
    subtotal = models.DecimalField(max_digits=14, decimal_places=2)

class ReturnAllocation(models.Model):
    return_line = models.ForeignKey(ReturnLine, on_delete=models.PROTECT, related_name="allocations")
    allocation = models.ForeignKey(Allocation, on_delete=models.PROTECT, related_name="returns")
    quantity = models.PositiveIntegerField()
