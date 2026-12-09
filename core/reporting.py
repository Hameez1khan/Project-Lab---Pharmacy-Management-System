from datetime import timedelta
from decimal import Decimal
from django.db.models import Sum,F,Count
from django.db.models.functions import TruncDate,TruncMonth
from django.utils import timezone
from .models import Product,Batch,Sale,SaleReturn,SaleLine,ReturnLine,Delivery,PurchaseOrder
from .inventory import products_with_stock
from .purchasing import reorder_suggestions,day

def report_data(start,end,kind="daily"):
    start,end=day(start),day(end)
    if start>end or (end-start).days>3660:raise ValueError("invalid_date")
    sales=Sale.objects.filter(created_at__date__range=(start,end))
    refunds=SaleReturn.objects.filter(created_at__date__range=(start,end))
    summary={"receipts":sales.count(),"gross_sales":sales.aggregate(n=Sum("total"))["n"] or Decimal(0),"refunds":refunds.aggregate(n=Sum("total"))["n"] or Decimal(0)}
    summary["net_sales"]=summary["gross_sales"]-summary["refunds"]
    rows=[]
    if kind in ("daily","monthly"):
        truncate=TruncDate if kind=="daily" else TruncMonth
        grouped={}
        for query,is_refund in ((sales,False),(refunds,True)):
            for row in query.annotate(period=truncate("created_at")).values("period").annotate(total=Sum("total"),count=Count("id")):
                key=row["period"].strftime("%Y-%m-%d" if kind=="daily" else "%Y-%m")
                value=grouped.setdefault(key,[key,0,Decimal(0),Decimal(0),Decimal(0)])
                if is_refund:value[3]=row["total"]
                else:value[1]=row["count"];value[2]=row["total"]
                value[4]=value[2]-value[3]
        headers=["date","receipts","gross_sales","refunds","net_sales"];rows=[grouped[key] for key in sorted(grouped)]
    elif kind in ("movement","fast","slow"):
        headers=["product","sold_units","returned_units","net_units","net_sales"]
        sold={r["product_id"]:r for r in SaleLine.objects.filter(sale__in=sales).values("product_id").annotate(qty=Sum("quantity"),value=Sum("subtotal"))}
        returned={r["sale_line__product_id"]:r for r in ReturnLine.objects.filter(return_record__in=refunds).values("sale_line__product_id").annotate(qty=Sum("quantity"),value=Sum("subtotal"))}
        for product in Product.objects.all():
            s=sold.get(product.pk,{"qty":0,"value":0});r=returned.get(product.pk,{"qty":0,"value":0})
            rows.append([product.name,s["qty"],r["qty"],s["qty"]-r["qty"],s["value"]-r["value"]])
        rows.sort(key=lambda row:(row[3],row[0]),reverse=kind!="slow")
    elif kind in ("reorder","low_stock"):
        headers=["product","usable_stock","outstanding","reorder_point","target","suggested"]
        rows=[[r["product"].name,r["usable_stock"],r["outstanding"],r["reorder_point"],r["target"],r["suggested"]] for r in reorder_suggestions() if kind=="reorder" or r["usable_stock"]<r["product"].min_stock]
    elif kind=="expiry":
        headers=["product","batch_number","expiry_date","quantity","stock_value"]
        rows=[[b.product.name,b.batch_number,b.expiry_date,b.quantity,b.quantity*b.purchase_cost] for b in Batch.objects.select_related("product").filter(active=True,quantity__gt=0,expiry_date__lte=timezone.localdate()+timedelta(days=30))]
    elif kind=="inventory":
        headers=["product","barcode","usable_stock","min_stock","purchase_cost","selling_price"]
        rows=[[p.name,p.barcode,p.usable_stock,p.min_stock,p.purchase_cost,p.selling_price] for p in products_with_stock().filter(active=True)]
    elif kind=="suppliers":
        headers=["supplier","reference","received_date","total"]
        rows=[[d.supplier.name,d.reference,d.received_date,d.total] for d in Delivery.objects.select_related("supplier").filter(received_date__range=(start,end))]
    elif kind=="returns":
        headers=["receipt","date","refund"]
        rows=[[r.pk,timezone.localtime(r.created_at).date(),r.total] for r in refunds]
    else:raise ValueError("invalid_form")
    return {"headers":headers,"rows":rows,"summary":summary,"start":start,"end":end,"kind":kind}

def dashboard_data():
    today=timezone.localdate();start=today-timedelta(days=29)
    report=report_data(start,today)
    month_start=today.replace(day=1)
    previous_end=month_start-timedelta(days=1)
    previous_start=previous_end.replace(day=1)
    comparable_end=previous_start+timedelta(days=min(today.day,previous_end.day)-1)
    month_summary=report_data(month_start,today)["summary"]
    previous_net=report_data(previous_start,comparable_end)["summary"]["net_sales"]
    growth=(month_summary["net_sales"]-previous_net)/abs(previous_net)*100 if previous_net else None
    card_data={"month_summary":month_summary,"sales_growth":growth,
        "today_receipts":Sale.objects.filter(created_at__date=today).count(),
        "available_units":sum(p.usable_stock for p in products_with_stock().filter(active=True)),
        "month_returns":SaleReturn.objects.filter(created_at__date__range=(month_start,today)).count(),
        "returned_units":ReturnLine.objects.filter(return_record__created_at__date__range=(month_start,today)).aggregate(n=Sum("quantity"))["n"] or 0}
    by_day={row[0]:row[4] for row in report["rows"]}
    trend=[{"date":(start+timedelta(days=i)).isoformat(),"net":float(by_day.get((start+timedelta(days=i)).isoformat(),0))} for i in range(30)]
    low=products_with_stock().filter(active=True,usable_stock__lt=F("min_stock"))
    expired=Batch.objects.filter(active=True,quantity__gt=0,expiry_date__lt=today)
    healthy=Batch.objects.filter(active=True,product__active=True,quantity__gt=0,expiry_date__gt=today+timedelta(days=30)).count()
    health_expired=expired.filter(product__active=True).count()
    health_soon=Batch.objects.filter(active=True,product__active=True,quantity__gt=0,expiry_date__range=(today,today+timedelta(days=30))).count()
    health_total=healthy+health_expired+health_soon
    card_data.update(health_counts=[healthy,health_expired,health_soon],healthy_batches=healthy,
        health_expired=health_expired,health_soon=health_soon,health_total=health_total,
        health_percent=100*healthy/health_total if health_total else 0)
    expiring=Batch.objects.select_related("product").filter(active=True,quantity__gt=0,expiry_date__range=(today,today+timedelta(days=30)))
    return {**card_data,"summary":report["summary"],"product_count":Product.objects.filter(active=True).count(),"low_count":low.count(),"expired_count":expired.count(),"expiring_count":expiring.count(),
        "open_orders":PurchaseOrder.objects.filter(status__in=("pending","ordered","partially_received")).count(),"return_count":SaleReturn.objects.filter(created_at__date__range=(start,today)).count(),
        "trend":trend,"low_stock":low[:8],"expiring":expiring[:8],"recent_sales":Sale.objects.order_by("-created_at")[:6]}
