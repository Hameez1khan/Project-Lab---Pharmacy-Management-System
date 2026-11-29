from decimal import Decimal
import re
from django.db.models import Sum
from . import models
from .sales import amount

def validate_business_integrity(using="default"):
    for sale in models.Sale.objects.using(using).annotate(line_total=Sum("lines__subtotal")):
        if amount(sale.line_total or 0)!=sale.total:raise ValueError("invalid_workbook")
    for line in models.SaleLine.objects.using(using).annotate(allocated=Sum("allocations__quantity")):
        if line.quantity<=0 or line.allocated!=line.quantity or amount(line.unit_price*line.quantity)!=line.subtotal:raise ValueError("invalid_workbook")
    for prescription in models.Prescription.objects.using(using).all():
        if not prescription.customer_name.strip() or not re.fullmatch(r"[0-9]{9}", prescription.customer_identity):raise ValueError("invalid_workbook")
    for allocation in models.Allocation.objects.using(using).select_related("line","batch").annotate(returned=Sum("returns__quantity")):
        if allocation.quantity<=0 or (allocation.returned or 0)>allocation.quantity or allocation.batch.product_id!=allocation.line.product_id:raise ValueError("invalid_workbook")
    for record in models.SaleReturn.objects.using(using).annotate(line_total=Sum("lines__subtotal")):
        if amount(record.line_total or 0)!=record.total:raise ValueError("invalid_workbook")
    for line in models.ReturnLine.objects.using(using).select_related("sale_line","return_record").annotate(allocated=Sum("allocations__quantity")):
        if line.quantity<=0 or line.allocated!=line.quantity or line.sale_line.sale_id!=line.return_record.sale_id or amount(line.sale_line.unit_price*line.quantity)!=line.subtotal:raise ValueError("invalid_workbook")
    for allocation in models.ReturnAllocation.objects.using(using).select_related("return_line","allocation"):
        if allocation.quantity<=0 or allocation.return_line.sale_line_id!=allocation.allocation.line_id:raise ValueError("invalid_workbook")
    for order in models.PurchaseOrder.objects.using(using).prefetch_related("lines"):
        lines=list(order.lines.all())
        if not lines or any(line.quantity<=0 or line.received_quantity>line.quantity for line in lines):raise ValueError("invalid_workbook")
        if amount(sum((line.quantity*line.unit_cost for line in lines),Decimal(0)))!=order.total:raise ValueError("invalid_workbook")
        received=sum(line.received_quantity for line in lines);quantity=sum(line.quantity for line in lines)
        if order.status not in ("draft","pending","ordered","partially_received","fully_received","cancelled"):raise ValueError("invalid_workbook")
        if order.status=="fully_received" and received!=quantity or order.status=="partially_received" and not 0<received<quantity or order.status in ("draft","pending","ordered","cancelled") and received!=0:raise ValueError("invalid_workbook")
    for delivery in models.Delivery.objects.using(using).annotate(line_total=Sum("lines__subtotal")):
        if amount(delivery.line_total or 0)!=delivery.total:raise ValueError("invalid_workbook")
    for line in models.DeliveryLine.objects.using(using).select_related("delivery__order","order_line","batch"):
        if line.quantity<=0 or amount(line.unit_cost*line.quantity)!=line.subtotal or line.product_id!=line.batch.product_id:raise ValueError("invalid_workbook")
        if not line.delivery.order_id and line.order_line_id:raise ValueError("invalid_workbook")
        if line.delivery.order_id and (not line.order_line_id or line.order_line.order_id!=line.delivery.order_id or line.order_line.product_id!=line.product_id or line.delivery.supplier_id!=line.delivery.order.supplier_id):raise ValueError("invalid_workbook")
    for line in models.PurchaseOrderLine.objects.using(using).annotate(delivered=Sum("deliveryline__quantity")):
        if (line.delivered or 0)!=line.received_quantity:raise ValueError("invalid_workbook")
    for metric in models.PerformanceMetric.objects.using(using).all():
        if metric.operation not in ("checkout","receipt","cart","product_search","barcode_lookup") or metric.phase not in ("total","lookup","stock_verification","fefo","transaction_writes","cart_elapsed") or metric.kind not in ("processing","wall_clock") or metric.duration_ms<0:raise ValueError("invalid_workbook")
