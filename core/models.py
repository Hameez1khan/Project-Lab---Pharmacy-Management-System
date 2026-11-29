from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q, F
from django.core.validators import MinValueValidator, RegexValidator
import uuid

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
    transfer_key = models.UUIDField(default=uuid.uuid4,unique=True)
    actor = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=80)
    entity = models.CharField(max_length=80, blank=True)
    entity_id = models.CharField(max_length=80, blank=True)
    before = models.JSONField(default=dict,blank=True)
    after = models.JSONField(default=dict,blank=True)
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

class Supplier(models.Model):
    name = models.CharField(max_length=150, unique=True)
    contact_person = models.CharField(max_length=120, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    address = models.CharField(max_length=250, blank=True)
    lead_time_days = models.PositiveSmallIntegerField(default=7)
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

class PurchaseOrder(models.Model):
    transfer_key = models.UUIDField(default=uuid.uuid4,unique=True)
    supplier = models.ForeignKey(Supplier,on_delete=models.PROTECT,related_name="orders")
    order_date = models.DateField()
    expected_date = models.DateField()
    status = models.CharField(max_length=24,default="draft")
    notes = models.TextField(blank=True,max_length=2000)
    actor = models.ForeignKey(User,on_delete=models.PROTECT)
    total = models.DecimalField(max_digits=14,decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def reference(self):
        return f"PO-{self.order_date:%Y%m%d}-{self.pk:05d}"

class PurchaseOrderLine(models.Model):
    order = models.ForeignKey(PurchaseOrder,on_delete=models.CASCADE,related_name="lines")
    product = models.ForeignKey(Product,on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField()
    received_quantity = models.PositiveIntegerField(default=0)
    unit_cost = models.DecimalField(max_digits=12,decimal_places=2)

    class Meta:
        constraints=[models.CheckConstraint(condition=Q(received_quantity__lte=F("quantity")),name="order_no_overdelivery")]

    @property
    def outstanding(self):
        return self.quantity-self.received_quantity

class Delivery(models.Model):
    supplier = models.ForeignKey(Supplier,on_delete=models.PROTECT,related_name="deliveries")
    order = models.ForeignKey(PurchaseOrder,null=True,blank=True,on_delete=models.PROTECT,related_name="deliveries")
    reference = models.CharField(max_length=80,unique=True)
    received_date = models.DateField()
    notes = models.TextField(blank=True,max_length=2000)
    actor = models.ForeignKey(User,on_delete=models.PROTECT)
    total = models.DecimalField(max_digits=14,decimal_places=2)

class DeliveryLine(models.Model):
    transfer_key = models.UUIDField(default=uuid.uuid4,unique=True)
    delivery = models.ForeignKey(Delivery,on_delete=models.PROTECT,related_name="lines")
    order_line = models.ForeignKey(PurchaseOrderLine,null=True,blank=True,on_delete=models.PROTECT)
    product = models.ForeignKey(Product,on_delete=models.PROTECT)
    batch = models.ForeignKey(Batch,on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField()
    unit_cost = models.DecimalField(max_digits=12,decimal_places=2)
    subtotal = models.DecimalField(max_digits=14,decimal_places=2)

class PerformanceMetric(models.Model):
    transfer_key = models.UUIDField(default=uuid.uuid4,unique=True)
    operation = models.CharField(max_length=40)
    phase = models.CharField(max_length=40)
    kind = models.CharField(max_length=16,default="processing")
    duration_ms = models.FloatField()
    succeeded = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

class DataOrigin(models.Model):
    token = models.UUIDField(default=uuid.uuid4,unique=True)

class TransferMap(models.Model):
    origin = models.CharField(max_length=80)
    model = models.CharField(max_length=80)
    source_id = models.PositiveBigIntegerField()
    target_id = models.PositiveBigIntegerField()

    class Meta:
        constraints=[models.UniqueConstraint(fields=["origin","model","source_id"],name="unique_transfer_source")]
