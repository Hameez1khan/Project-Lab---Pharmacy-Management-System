import uuid
import time
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from .models import Product, Batch, Sale, Prescription, SaleReturn
from .inventory import products_with_stock
from .sales import checkout, return_sale, price_for
from .performance import measured,record_phase
from .models import PerformanceMetric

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
        rows.append({"product":product,"quantity":quantity,"price":price,"subtotal":subtotal})
        total+=subtotal
    return rows,total

@login_required
@measured("product_search")
def pos(request):
    search_started=time.perf_counter()
    query=request.GET.get("q","").strip()[:180]
    rows=products_with_stock().filter(active=True)
    if query:
        rows=rows.filter(Q(name__icontains=query)|Q(barcode=query))
    page=Paginator(rows,20).get_page(request.GET.get("page"))
    for product in page:
        eligible=Batch.objects.filter(product=product,active=True,quantity__gt=0,expiry_date__gte=timezone.localdate())
        product.pos_price=price_for(product,eligible)
    if query.isascii() and query.isdigit():record_phase("barcode_lookup","lookup",search_started)
    cart,total=cart_details(request)
    if "checkout_token" not in request.session:
        request.session["checkout_token"]=str(uuid.uuid4())
    return render(request,"pos.html",{"page":page,"search":query,
        "cart":cart,"total":total,"token":request.session["checkout_token"],"requires_identity":any(r["product"].prescription_required for r in cart)})

@login_required
@require_POST
@measured("cart")
def cart_update(request):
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
    started=request.session.pop("cart_started",None)
    if started:
        from django.db import DatabaseError
        try:PerformanceMetric.objects.create(operation="checkout",phase="cart_elapsed",kind="wall_clock",duration_ms=max(0,(time.time()-started)*1000))
        except DatabaseError:pass
    request.session.pop("checkout_token",None)
    return redirect("receipt",pk=sale.pk)

@login_required
def sales_history(request):
    rows=Sale.objects.select_related("cashier").order_by("-created_at","-pk")
    query=request.GET.get("q","").strip()[:80]
    if query:
        rows=rows.filter(pk=int(query)) if query.isdigit() else rows.none()
    return render(request,"sales.html",{"page":Paginator(rows,25).get_page(request.GET.get("page")),"search":query})

@login_required
@measured("receipt")
def receipt(request,pk):
    sale=get_object_or_404(Sale.objects.prefetch_related("lines__allocations"),pk=pk)
    response=render(request,"receipt.html",{"sale":sale})
    if request.GET.get("download")=="1":
        response["Content-Disposition"]=f'attachment; filename="KD-{sale.pk:06d}.html"'
    return response

@login_required
def return_view(request,pk):
    sale=get_object_or_404(Sale.objects.prefetch_related("lines"),pk=pk)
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
    response=render(request,"return_receipt.html",{"record":record})
    if request.GET.get("download")=="1":
        response["Content-Disposition"]=f'attachment; filename="KR-{record.pk:06d}.html"'
    return response

@login_required
def prescriptions(request):
    rows=Prescription.objects.select_related("line__sale").order_by("-pk")
    query=request.GET.get("q","").strip()[:120]
    if query:
        rows=rows.filter(Q(customer_name__icontains=query)|Q(customer_identity=query)|Q(line__product_name__icontains=query))
    return render(request,"prescriptions.html",{"page":Paginator(rows,25).get_page(request.GET.get("page")),"search":query})
