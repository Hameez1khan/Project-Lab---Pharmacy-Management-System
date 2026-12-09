import uuid
import time
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q, Sum, Avg, F
from django.db import transaction
from .permissions import admin_required
from .inventory import audit, snapshot
from .models import Allocation, AuditEvent
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from .models import Product, Batch, Sale, Prescription, SaleReturn
from .inventory import products_with_stock
from .sales import checkout, return_sale, price_for, discount_for

def cart_details(request):
    cart=request.session.get("cart",{})
    rows=[]
    total=Decimal(0)
    for key,quantity in cart.items():
        product=products_with_stock().filter(pk=int(key),active=True).first()
        if not product:
            continue
        batches=Batch.objects.filter(product=product,active=True,quantity__gt=0,expiry_date__gte=timezone.localdate())
        price=price_for(product,batches)
        subtotal=price*quantity
        remaining=quantity
        picking=[]
        for batch in batches.order_by('expiry_date','pk'):
            take=min(remaining,batch.quantity)
            if take:
                picking.append({'batch':batch,'quantity':take})
                remaining-=take
        rows.append({"product":product,"quantity":quantity,"price":price,"subtotal":subtotal,"picking":picking,"shortage":remaining})
        total+=subtotal
    return rows,total

@login_required
def pos(request):
    query=request.GET.get("q","").strip()[:180]
    rows=products_with_stock().filter(active=True)
    category=request.GET.get('category','').strip()[:100]
    categories=Product.objects.filter(active=True).order_by('category').values_list('category',flat=True).distinct()
    if category:
        rows=rows.filter(category=category)
    if query:
        rows=rows.filter(Q(name__icontains=query)|Q(barcode=query))
    page=Paginator(rows,20).get_page(request.GET.get("page"))
    for product in page:
        eligible=Batch.objects.filter(product=product,active=True,quantity__gt=0,expiry_date__gte=timezone.localdate())
        product.pos_price=price_for(product,eligible)
        product.pos_discount=discount_for(eligible)
    cart,total=cart_details(request)
    if "checkout_token" not in request.session:
        request.session["checkout_token"]=str(uuid.uuid4())
    completed_id=request.session.pop('completed_sale_id',None)
    completed_sale=Sale.objects.filter(pk=completed_id,cashier=request.user).first() if completed_id else None
    return render(request,"pos.html",{"page":page,"search":query,"categories":categories,"category":category,"completed_sale":completed_sale,
        "cart":cart,"total":total,"token":request.session["checkout_token"],"requires_identity":any(r["product"].prescription_required for r in cart)})

@login_required
@require_POST
def cart_update(request):
    if request.POST.get('operation')=='clear':
        request.session['cart']={}
        request.session.pop('cart_started',None)
        request.session['checkout_token']=str(uuid.uuid4())
        return redirect('pos')
    try:
        product_id=int(request.POST.get("product_id",""))
        quantity=int(request.POST.get("quantity",""))
        product=get_object_or_404(products_with_stock(),pk=product_id,active=True)
        cart=request.session.get("cart",{}).copy()
        if request.POST.get("operation")=="add":
            quantity+=cart.get(str(product_id),0)
        if not 0 <= quantity <= min(product.usable_stock,100000):
            raise ValueError
        if quantity:
            cart[str(product_id)]=quantity
        else:
            cart.pop(str(product_id),None)
        if not request.session.get("cart") and cart:request.session["cart_started"]=time.time()
        request.session["cart"]=cart
        request.session["checkout_token"]=str(uuid.uuid4())
    except (ValueError,TypeError):
        messages.error(request,"sale_insufficient")
    return redirect("pos")

@login_required
@require_POST
def finalize(request):
    items=[{"product_id":int(key),"quantity":value} for key,value in request.session.get("cart",{}).items()]
    try:
        sale=checkout(items,request.POST.get("payment_method"),request.user,request.POST.get("token"),
                      request.POST.get("customer_name",""),request.POST.get("customer_identity",""))
    except ValueError as exc:
        messages.error(request,str(exc))
        return redirect("pos")
    request.session["cart"]={}
    request.session.pop("cart_started",None)
    request.session.pop("checkout_token",None)
    request.session['completed_sale_id']=sale.pk
    return redirect("pos")

@login_required
def sales_history(request):
    rows=Sale.objects.select_related("cashier").annotate(refunded_total=Sum("returns__total")).order_by("-created_at","-pk")
    query=request.GET.get("q","").strip()[:80]
    if query:
        rows=rows.filter(pk=int(query)) if query.isdigit() else rows.none()
    today=timezone.localdate()
    daily=Sale.objects.filter(created_at__date=today)
    refunds=SaleReturn.objects.filter(created_at__date=today)
    totals=daily.aggregate(gross=Sum('total'),average=Avg('total'))
    page=Paginator(rows.prefetch_related('lines'),25).get_page(request.GET.get('page'))
    for sale in page:
        sale.item_quantity=sum(line.quantity for line in sale.lines.all())
    return render(request,"sales.html",{"page":page,"search":query,
        'daily_gross':totals['gross'] or 0,'daily_average':totals['average'] or 0,'daily_count':daily.count(),
        'daily_refunds':refunds.aggregate(n=Sum('total'))['n'] or 0,'refund_count':refunds.values('sale_id').distinct().count()})

@admin_required
def delete_sale(request,pk):
    sale=get_object_or_404(Sale,pk=pk)
    if request.method=='POST':
        with transaction.atomic():
            sale=Sale.objects.select_for_update().get(pk=pk)
            if sale.returns.exists():
                messages.error(request,'delete_sale_blocked')
                return redirect('sales')
            for allocation in Allocation.objects.filter(line__sale=sale).select_related('batch'):
                batch=allocation.batch
                before=snapshot(batch)
                Batch.objects.filter(pk=batch.pk).update(quantity=F('quantity')+allocation.quantity)
                batch.refresh_from_db()
                audit(request.user,'sale_reversed_stock',batch,before,f'Sale {sale.pk}')
            AuditEvent.objects.create(actor=request.user,action='sale_deleted',entity='sale',entity_id=str(sale.pk),before={'total':str(sale.total)})
            Prescription.objects.filter(line__sale=sale).delete()
            Allocation.objects.filter(line__sale=sale).delete()
            sale.lines.all().delete()
            sale.delete()
        messages.success(request,'sale_deleted')
        return redirect('sales')
    return render(request,'delete_sale.html',{'sale':sale})

@login_required
def receipt(request,pk):
    sale=get_object_or_404(Sale.objects.prefetch_related("lines__allocations"),pk=pk)
    receipt_id=f"KD-{timezone.localtime(sale.created_at):%Y%m%d}-{sale.pk:05d}"
    response=render(request,"sale_document.html" if request.GET.get("download")=="1" else "receipt.html",{"sale":sale,"receipt_id":receipt_id})
    if request.GET.get("download")=="1":
        response["Content-Disposition"]=f'attachment; filename="Receipt-{receipt_id}.html"'
    return response

@login_required
def return_view(request,pk):
    sale=get_object_or_404(Sale.objects.prefetch_related("lines"),pk=pk)
    for line in sale.lines.all():
        returned=line.returns.aggregate(total=Sum("quantity"))["total"] or 0
        line.returned_quantity=returned
        line.eligible_quantity=max(0,line.quantity-returned)
    error=None
    token=request.POST.get("token") or str(uuid.uuid4())
    if request.method=="POST":
        try:
            items=[]
            for line in sale.lines.all():
                value=int(request.POST.get(f"quantity_{line.pk}","0") or "0")
                if value:
                    items.append({"sale_line_id":line.pk,"quantity":value})
            record=return_sale(sale.pk,items,request.user,token,request.POST.get("reason",""))
            return redirect("return_receipt",pk=record.pk)
        except ValueError as exc:
            error=str(exc) if str(exc) in ("invalid_cart","duplicate_request","return_expired","return_excess","invalid_form") else "invalid_form"
    return render(request,"return_form.html",{"sale":sale,"token":token,"error_key":error})

@login_required
def returns_history(request):
    rows=SaleReturn.objects.select_related("sale","actor").order_by("-created_at","-pk")
    return render(request,"returns.html",{"page":Paginator(rows,25).get_page(request.GET.get("page"))})

@login_required
def return_receipt(request,pk):
    record=get_object_or_404(SaleReturn.objects.prefetch_related("lines__sale_line"),pk=pk)
    refund_status="Full refund" if record.total >= record.sale.total else "Partial refund"
    receipt_id=f"RT-{timezone.localtime(record.created_at):%Y%m%d}-{record.pk:05d}"
    context={"record":record,"refund_status":refund_status,"receipt_id":receipt_id,
        "returned_units":sum(line.quantity for line in record.lines.all())}
    response=render(request,"return_document.html" if request.GET.get("download")=="1" else "return_receipt.html",context)
    if request.GET.get("download")=="1":
        response["Content-Disposition"]=f'attachment; filename="Return-{receipt_id}.html"'
    return response

@login_required
def prescriptions(request):
    rows=Prescription.objects.select_related("line__sale__cashier").prefetch_related('line__allocations').order_by("-pk")
    query=request.GET.get("q","").strip()[:120]
    if query:
        rows=rows.filter(Q(customer_name__icontains=query)|Q(customer_identity=query)|Q(line__product_name__icontains=query))
    page = Paginator(rows,25).get_page(request.GET.get("page"))
    for item in page.object_list:
        item.masked_identity = f"•••• {item.customer_identity[-4:]}"
    return render(request,"prescriptions.html",{"page":page,"search":query})

@login_required
def prescription_download(request,pk):
    import base64
    from barcode import Code128
    from barcode.writer import SVGWriter
    record=get_object_or_404(Prescription.objects.select_related('line__sale'),pk=pk)
    barcode=base64.b64encode(Code128(record.customer_identity,writer=SVGWriter()).render()).decode('ascii')
    response=render(request,'prescription_document.html',{'record':record,'barcode_image':barcode})
    response['Content-Disposition']=f'attachment; filename="Prescription-RX-{record.pk:05d}.html"'
    response['Cache-Control']='private, no-store'
    return response
