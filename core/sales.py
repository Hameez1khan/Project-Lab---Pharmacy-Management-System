import hashlib
import json
import re
import uuid
import time
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from django.db.models import F, Sum
from django.utils import timezone
from .models import Product, Batch, Sale, SaleLine, Allocation, Prescription, SaleReturn, ReturnLine, ReturnAllocation, AuditEvent
from .inventory import snapshot, audit
from .performance import measured,record_phase

def amount(value):
    value=Decimal(value)
    if not value.is_finite() or value < 0 or value > Decimal("999999999999.99"):
        raise ValueError("money_limit")
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def normalized_lines(items, key):
    if not isinstance(items, list) or not 1 <= len(items) <= 200:
        raise ValueError("invalid_cart")
    result = {}
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("invalid_cart")
        ident, quantity = item.get(key), item.get("quantity")
        if isinstance(ident, bool) or not isinstance(ident,int) or ident < 1 or isinstance(quantity,bool) or not isinstance(quantity,int) or not 1 <= quantity <= 100000:
            raise ValueError("invalid_cart")
        result[ident] = result.get(ident,0) + quantity
        if result[ident] > 100000:
            raise ValueError("invalid_cart")
    return sorted(result.items())

def price_for(product, batches):
    discount = max((batch.discount_percent for batch in batches),default=0)
    return amount(product.selling_price * (Decimal(100)-discount)/100)

def fingerprint(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

@measured("checkout")
@transaction.atomic
def checkout(items, payment_method, actor, token, customer_name="", customer_identity=""):
    if not actor.is_authenticated or not actor.is_active:
        raise PermissionError("forbidden")
    lines = normalized_lines(items,"product_id")
    try:
        token = uuid.UUID(str(token))
    except ValueError as exc:
        raise ValueError("invalid_cart") from exc
    if payment_method not in ("cash","card"):
        raise ValueError("invalid_payment")
    customer_name, customer_identity = customer_name.strip(),customer_identity.strip()
    request_hash=fingerprint([lines,payment_method,actor.pk,customer_name,customer_identity])
    existing=Sale.objects.filter(token=token).first()
    if existing:
        if existing.request_hash != request_hash:
            raise ValueError("duplicate_request")
        return existing
    today=timezone.localdate()
    plan=[]
    total=Decimal(0)
    for product_id,quantity in lines:
        product=Product.objects.filter(pk=product_id,active=True).first()
        if product is None:
            raise ValueError("product_unavailable")
        if product.prescription_required and (not 1 <= len(customer_name) <= 120 or not re.fullmatch(r"[0-9]{9}",customer_identity)):
            raise ValueError("identity_required")
        stock_started=time.perf_counter()
        batches=list(Batch.objects.filter(product=product,active=True,quantity__gt=0,expiry_date__gte=today).order_by("expiry_date","pk"))
        record_phase("checkout","stock_verification",stock_started)
        unit_price=price_for(product,batches)
        allocation_started=time.perf_counter()
        remaining=quantity
        allocations=[]
        for batch in batches:
            take=min(remaining,batch.quantity)
            if take:
                allocations.append((batch,take))
                remaining-=take
        if remaining:
            raise ValueError("sale_insufficient")
        record_phase("checkout","fefo",allocation_started)
        subtotal=amount(unit_price*quantity)
        total=amount(total+subtotal)
        plan.append((product,quantity,unit_price,subtotal,allocations))
    write_started=time.perf_counter()
    sale=Sale.objects.create(cashier=actor,payment_method=payment_method,total=total,token=token,request_hash=request_hash)
    for product,quantity,unit_price,subtotal,allocations in plan:
        line=SaleLine.objects.create(sale=sale,product=product,product_name=product.name,quantity=quantity,unit_price=unit_price,subtotal=subtotal)
        if product.prescription_required:
            Prescription.objects.create(line=line,customer_name=customer_name,customer_identity=customer_identity)
        for batch,take in allocations:
            before=snapshot(batch)
            if Batch.objects.filter(pk=batch.pk,quantity__gte=take).update(quantity=F("quantity")-take) != 1:
                raise ValueError("stock_changed")
            Allocation.objects.create(line=line,batch=batch,quantity=take,expiry_date=batch.expiry_date,batch_number=batch.batch_number)
            batch.refresh_from_db()
            audit(actor,"sale_stock",batch,before,f"Sale {sale.pk}")
    AuditEvent.objects.create(actor=actor,action="sale_completed",entity="sale",entity_id=str(sale.pk),after={"total":str(total)})
    record_phase("checkout","transaction_writes",write_started)
    return sale

@transaction.atomic
def return_sale(sale_id,items,actor,token,reason):
    if not actor.is_authenticated or not actor.is_active:
        raise PermissionError("forbidden")
    lines=normalized_lines(items,"sale_line_id")
    try:
        token=uuid.UUID(str(token))
    except ValueError as exc:
        raise ValueError("invalid_cart") from exc
    if not 3 <= len(reason.strip()) <= 500:
        raise ValueError("invalid_form")
    request_hash=fingerprint([sale_id,lines,actor.pk,reason.strip()])
    existing=SaleReturn.objects.filter(token=token).first()
    if existing:
        if existing.request_hash != request_hash:
            raise ValueError("duplicate_request")
        return existing
    sale=Sale.objects.filter(pk=sale_id).first()
    today=timezone.localdate()
    if not sale or today > timezone.localtime(sale.created_at).date()+timedelta(days=3):
        raise ValueError("return_expired")
    plan=[]
    total=Decimal(0)
    for line_id,quantity in lines:
        line=SaleLine.objects.filter(pk=line_id,sale=sale,product__active=True).first()
        if not line:
            raise ValueError("invalid_cart")
        already=line.returns.aggregate(total=Sum("quantity"))["total"] or 0
        if quantity > line.quantity-already:
            raise ValueError("return_excess")
        remaining=quantity
        allocations=[]
        for allocation in line.allocations.select_related("batch").order_by("pk"):
            if allocation.expiry_date < today or allocation.batch.expiry_date < today or not allocation.batch.active:
                continue
            returned=allocation.returns.aggregate(total=Sum("quantity"))["total"] or 0
            take=min(remaining,allocation.quantity-returned)
            if take > 0:
                allocations.append((allocation,take))
                remaining-=take
        if remaining:
            raise ValueError("return_excess")
        subtotal=amount(line.unit_price*quantity)
        total=amount(total+subtotal)
        plan.append((line,quantity,subtotal,allocations))
    record=SaleReturn.objects.create(sale=sale,actor=actor,total=total,reason=reason.strip(),token=token,request_hash=request_hash)
    for line,quantity,subtotal,allocations in plan:
        returned_line=ReturnLine.objects.create(return_record=record,sale_line=line,quantity=quantity,subtotal=subtotal)
        for allocation,take in allocations:
            batch=allocation.batch
            before=snapshot(batch)
            Batch.objects.filter(pk=batch.pk).update(quantity=F("quantity")+take)
            ReturnAllocation.objects.create(return_line=returned_line,allocation=allocation,quantity=take)
            batch.refresh_from_db()
            audit(actor,"return_stock",batch,before,f"Return {record.pk}")
    AuditEvent.objects.create(actor=actor,action="return_completed",entity="return",entity_id=str(record.pk),after={"total":str(total)})
    return record
