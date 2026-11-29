from decimal import Decimal
from uuid import UUID
from django.db import transaction
from django.db.models import Q, Sum, F
from django.db.models.functions import Coalesce
from django.utils import timezone
from .models import Product, Batch, AuditEvent

def products_with_stock():
    return Product.objects.annotate(usable_stock=Coalesce(Sum("batches__quantity", filter=Q(
        batches__active=True, batches__expiry_date__gte=timezone.localdate())), 0)).order_by("name", "pk")

def snapshot(instance):
    result = {}
    for field in instance._meta.fields:
        value = getattr(instance, field.attname)
        result[field.attname] = str(value) if isinstance(value, (Decimal,UUID)) or hasattr(value, "isoformat") else value
    return result

def audit(actor, action, instance, before=None, reason="", after=None):
    AuditEvent.objects.create(actor=actor, action=action, entity=instance._meta.model_name,
        entity_id=str(instance.pk), before=before or {}, after={**(snapshot(instance) if after is None else after), "reason": reason})

@transaction.atomic
def adjust_stock(batch_id, change, reason, actor):
    if not actor.is_admin:
        raise PermissionError("forbidden")
    if isinstance(change, bool) or not isinstance(change, int) or change == 0 or not reason.strip():
        raise ValueError("invalid_form")
    batch = Batch.objects.select_related("product").get(pk=batch_id, active=True)
    before = snapshot(batch)
    if not batch.product.active or batch.quantity + change < 0:
        raise ValueError("insufficient_stock")
    updated = Batch.objects.filter(pk=batch.pk, quantity=batch.quantity).update(quantity=F("quantity") + change)
    if updated != 1:
        raise ValueError("stock_changed")
    batch.refresh_from_db()
    audit(actor, "stock_adjusted", batch, before, reason)
    return batch
