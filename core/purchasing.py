from datetime import date,timedelta
from decimal import Decimal,InvalidOperation,ROUND_CEILING
from django.db import transaction
from django.db.models import Sum,F
from django.utils import timezone
from .models import Supplier,Product,Batch,PurchaseOrder,PurchaseOrderLine,Delivery,DeliveryLine,SaleLine,ReturnLine
from .inventory import audit,snapshot,products_with_stock
from .sales import amount

TRANSITIONS={"draft":{"pending","cancelled"},"pending":{"draft","ordered","cancelled"},"ordered":{"cancelled"},"partially_received":set(),"fully_received":set(),"cancelled":set()}

def require_admin(actor):
    if not actor.is_admin:
        raise PermissionError("forbidden")

def unit_cost(value):
    try:
        value=Decimal(str(value))
        if not value.is_finite() or not 0 <= value <= Decimal("9999999999.99") or value != value.quantize(Decimal("0.01")):
            raise ValueError("invalid_cost")
    except (InvalidOperation,TypeError):
        raise ValueError("invalid_cost")
    return value

def day(value):
    try:
        return date.fromisoformat(str(value))
    except (TypeError,ValueError):
        raise ValueError("invalid_date")

def validate_lines(items):
    if not isinstance(items,list) or not 1 <= len(items) <= 200:
        raise ValueError("invalid_cart")
    result=[]
    for item in items:
        if not isinstance(item,dict):raise ValueError("invalid_cart")
        product_id,quantity=item.get("product_id"),item.get("quantity")
        if isinstance(product_id,bool) or not isinstance(product_id,int) or isinstance(quantity,bool) or not isinstance(quantity,int) or not 1 <= quantity <= 1000000:
            raise ValueError("invalid_cart")
        product=Product.objects.filter(pk=product_id,active=True).first()
        if not product:raise ValueError("product_unavailable")
        cost=unit_cost(item.get("unit_cost",product.purchase_cost))
        result.append({**item,"product":product,"quantity":quantity,"unit_cost":cost,"subtotal":amount(cost*quantity)})
    return result

def order_snapshot(order):
    return {**snapshot(order), "lines": [snapshot(line) for line in order.lines.order_by("pk")]}

@transaction.atomic
def save_order(supplier_id,order_date,expected_date,items,actor,notes="",order_id=None):
    require_admin(actor)
    supplier=Supplier.objects.filter(pk=supplier_id,active=True).first()
    if not supplier:raise ValueError("supplier_required")
    ordered,expected=day(order_date),day(expected_date)
    if expected < ordered or ordered > timezone.localdate():raise ValueError("invalid_date")
    if len(notes)>2000:raise ValueError("invalid_form")
    lines=validate_lines(items)
    if len({line["product"].pk for line in lines}) != len(lines):raise ValueError("duplicate")
    total=amount(sum((line["subtotal"] for line in lines),Decimal(0)))
    order=PurchaseOrder.objects.filter(pk=order_id).first() if order_id else None
    if order_id and (not order or order.status not in ("draft","pending")):raise ValueError("order_locked")
    before=order_snapshot(order) if order else {}
    if not order:order=PurchaseOrder(actor=actor)
    order.supplier=supplier;order.order_date=ordered;order.expected_date=expected;order.total=total;order.notes=notes
    order.save()
    order.lines.all().delete()
    for line in lines:
        PurchaseOrderLine.objects.create(order=order,product=line["product"],quantity=line["quantity"],unit_cost=line["unit_cost"])
    audit(actor,"order_saved",order,before,after=order_snapshot(order))
    return order

@transaction.atomic
def transition_order(order_id,status,actor):
    require_admin(actor)
    order=PurchaseOrder.objects.filter(pk=order_id).first()
    if not order or status not in TRANSITIONS.get(order.status,set()):raise ValueError("order_locked")
    if status=="cancelled" and order.lines.filter(received_quantity__gt=0).exists():raise ValueError("order_locked")
    before=snapshot(order)
    order.status=status;order.save(update_fields=["status"])
    audit(actor,"order_status",order,before)
    return order

@transaction.atomic
def receive_delivery(supplier_id,reference,received_date,items,actor,notes="",order_id=None):
    require_admin(actor)
    supplier=Supplier.objects.filter(pk=supplier_id,active=True).first()
    if not supplier:raise ValueError("supplier_required")
    reference=reference.strip().upper()
    if not 1 <= len(reference) <=80 or len(notes)>2000:raise ValueError("invalid_form")
    received=day(received_date)
    if received > timezone.localdate():raise ValueError("invalid_date")
    if Delivery.objects.filter(reference__iexact=reference).exists():raise ValueError("duplicate_delivery")
    order=PurchaseOrder.objects.filter(pk=order_id).first() if order_id else None
    if order_id and (not order or order.supplier_id!=supplier.pk or order.status not in ("ordered","partially_received")):
        raise ValueError("order_locked")
    lines=validate_lines(items)
    total=amount(sum((line["subtotal"] for line in lines),Decimal(0)))
    delivery=Delivery.objects.create(supplier=supplier,order=order,reference=reference,received_date=received,notes=notes,actor=actor,total=total)
    for line in lines:
        number=str(line.get("batch_number","")).strip().upper()
        expiry=day(line.get("expiry_date"))
        if not 1<=len(number)<=80 or expiry<=received:raise ValueError("invalid_date")
        order_line=None
        if order:
            order_line=order.lines.filter(pk=line.get("order_line_id"),product=line["product"]).first()
            if not order_line or line["quantity"]>order_line.outstanding:raise ValueError("excess_delivery")
            if order.lines.filter(pk=order_line.pk,received_quantity=order_line.received_quantity).update(received_quantity=F("received_quantity")+line["quantity"])!=1:
                raise ValueError("stock_changed")
        batch=Batch.objects.filter(product=line["product"],batch_number__iexact=number).first()
        before=snapshot(batch) if batch else {}
        if batch:
            if batch.expiry_date!=expiry or not batch.active:raise ValueError("batch_conflict")
            quantity=batch.quantity+line["quantity"]
            batch.purchase_cost=amount((batch.quantity*batch.purchase_cost+line["subtotal"])/quantity)
            batch.quantity=quantity;batch.save(update_fields=["quantity","purchase_cost"])
        else:
            batch=Batch.objects.create(product=line["product"],batch_number=number,expiry_date=expiry,quantity=line["quantity"],purchase_cost=line["unit_cost"])
        DeliveryLine.objects.create(delivery=delivery,order_line=order_line,product=line["product"],batch=batch,quantity=line["quantity"],unit_cost=line["unit_cost"],subtotal=line["subtotal"])
        audit(actor,"delivery_stock",batch,before,reference)
    if order:
        before=snapshot(order)
        order.status="partially_received" if order.lines.filter(received_quantity__lt=F("quantity")).exists() else "fully_received"
        order.save(update_fields=["status"])
        audit(actor,"order_status",order,before)
    audit(actor,"delivery_received",delivery)
    return delivery

def reorder_suggestions(period_days=30,safety_days=7,supplier_id=None):
    if period_days not in (7,30,60,90) or not isinstance(safety_days,int) or not 0<=safety_days<=365:raise ValueError("invalid_form")
    supplier=Supplier.objects.filter(pk=supplier_id,active=True).first() if supplier_id else None
    if supplier_id and not supplier:raise ValueError("supplier_required")
    lead=supplier.lead_time_days if supplier else 7
    today=timezone.localdate();start=today-timedelta(days=period_days-1)
    result=[]
    for product in products_with_stock().filter(active=True):
        sold=SaleLine.objects.filter(product=product,sale__created_at__date__range=(start,today)).aggregate(n=Sum("quantity"))["n"] or 0
        returned=ReturnLine.objects.filter(sale_line__product=product,return_record__created_at__date__range=(start,today)).aggregate(n=Sum("quantity"))["n"] or 0
        net=max(0,sold-returned);daily=Decimal(net)/period_days
        outstanding=PurchaseOrderLine.objects.filter(product=product,order__status__in=("pending","ordered","partially_received")).aggregate(n=Sum(F("quantity")-F("received_quantity")))["n"] or 0
        point=max(product.min_stock,int((daily*(lead+safety_days)).to_integral_value(rounding=ROUND_CEILING)))
        target=max(point,int((daily*(lead+safety_days+period_days)).to_integral_value(rounding=ROUND_CEILING)))
        result.append({"product":product,"net_units":net,"daily":daily.quantize(Decimal("0.01")),"usable_stock":product.usable_stock,
            "outstanding":outstanding,"reorder_point":point,"target":target,"suggested":max(0,target-product.usable_stock-outstanding),
            "movement":"no_history" if not net else "fast" if daily>=1 else "slow","lead_days":lead,"safety_days":safety_days,"period_days":period_days})
    return result
