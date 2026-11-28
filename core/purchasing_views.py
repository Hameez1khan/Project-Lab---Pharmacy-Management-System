from datetime import timedelta
import re
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F
from django.forms import formset_factory
from django.shortcuts import render,redirect,get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST,require_http_methods
from .models import Supplier,Product,PurchaseOrder,Delivery
from .forms import SupplierForm,OrderForm,OrderLineForm,DeliveryForm,DeliveryLineForm
from .permissions import admin_required
from .inventory import snapshot,audit
from .purchasing import save_order,transition_order,receive_delivery,reorder_suggestions,TRANSITIONS

@admin_required
def suppliers(request):
    rows=Supplier.objects.order_by("name")
    query=request.GET.get("q","")[:150]
    if query:rows=rows.filter(name__icontains=query)
    return render(request,"suppliers.html",{"page":Paginator(rows,25).get_page(request.GET.get("page")),"search":query})

@admin_required
@require_http_methods(["GET","POST"])
def supplier_edit(request,pk=None):
    with transaction.atomic():
        instance=get_object_or_404(Supplier,pk=pk) if pk else None
        before=snapshot(instance) if instance else {}
        form=SupplierForm(request.POST or None,instance=instance)
        if request.method=="POST" and form.is_valid():
            item=form.save();audit(request.user,"supplier_saved",item,before)
            return redirect("suppliers")
    return render(request,"edit.html",{"form":form,"title_key":"suppliers","back":"suppliers"})

@admin_required
def orders(request):
    rows=PurchaseOrder.objects.select_related("supplier").prefetch_related("lines").order_by("-pk")
    query=request.GET.get("q","")[:150]; status=request.GET.get("status",""); supplier=request.GET.get("supplier","")
    if query:
        reference=re.fullmatch(r"PO-([0-9]{8})-([0-9]+)",query.upper())
        if reference:
            rows=rows.filter(pk=int(reference.group(2)))
        elif query.isdigit():rows=rows.filter(pk=int(query))
        else:rows=rows.filter(supplier__name__icontains=query)
    if status in TRANSITIONS:rows=rows.filter(status=status)
    if supplier.isdigit():rows=rows.filter(supplier_id=int(supplier))
    return render(request,"orders.html",{"page":Paginator(rows,25).get_page(request.GET.get("page")),"search":query,"statuses":TRANSITIONS,"selected_status":status})

def form_items(formset):
    items=[]
    for form in formset:
        data=form.cleaned_data
        if not data or data.get("DELETE"):continue
        product=data["product"]
        item={key:value for key,value in data.items() if key not in ("product","DELETE")}
        item["product_id"]=product.pk
        if item.get("unit_cost") is None:item["unit_cost"]=product.purchase_cost
        items.append(item)
    return items

@admin_required
@require_http_methods(["GET","POST"])
def order_edit(request,pk=None):
    order=get_object_or_404(PurchaseOrder,pk=pk) if pk else None
    if order and order.status not in ("draft","pending"):
        messages.error(request,"order_locked");return redirect("order_detail",pk=pk)
    initial=[{"product":line.product_id,"quantity":line.quantity,"unit_cost":line.unit_cost} for line in order.lines.all()] if order else []
    today=timezone.localdate()
    form=OrderForm(request.POST or None,instance=order,initial={"order_date":today,"expected_date":today+timedelta(days=7)} if not order else None)
    Lines=formset_factory(OrderLineForm,extra=1,max_num=100,validate_max=True,can_delete=True)
    formset=Lines(request.POST or None,initial=initial,prefix="lines")
    error=None
    if request.method=="POST" and form.is_valid() and formset.is_valid():
        data=form.cleaned_data
        try:
            saved=save_order(data["supplier"].pk,data["order_date"],data["expected_date"],form_items(formset),request.user,data["notes"],pk)
            return redirect("order_detail",pk=saved.pk)
        except ValueError as exc:error=str(exc)
    return render(request,"purchase_form.html",{"form":form,"formset":formset,"error_key":error,"title_key":"purchase_orders","costs":{str(p.pk):str(p.purchase_cost) for p in Product.objects.filter(active=True)}})

@admin_required
def order_detail(request,pk):
    order=get_object_or_404(PurchaseOrder.objects.select_related("supplier").prefetch_related("lines__product","deliveries"),pk=pk)
    return render(request,"order_detail.html",{"order":order,"transitions":TRANSITIONS.get(order.status,set())})

@admin_required
@require_POST
def order_status(request,pk):
    try:transition_order(pk,request.POST.get("status"),request.user)
    except ValueError as exc:messages.error(request,str(exc))
    return redirect("order_detail",pk=pk)

@admin_required
@require_http_methods(["GET","POST"])
def receive(request,order_id=None):
    order=get_object_or_404(PurchaseOrder,pk=order_id) if order_id else None
    initial=[]
    if order:
        for line in order.lines.filter(received_quantity__lt=F("quantity")):
            initial.append({"product":line.product_id,"quantity":line.outstanding,"unit_cost":line.product.purchase_cost,"order_line_id":line.pk})
    form=DeliveryForm(request.POST or None,initial={"supplier":order.supplier_id if order else None,"received_date":timezone.localdate()})
    Lines=formset_factory(DeliveryLineForm,extra=0 if order else 1,max_num=100,validate_max=True,can_delete=True)
    formset=Lines(request.POST or None,initial=initial,prefix="lines")
    error=None
    if request.method=="POST" and form.is_valid() and formset.is_valid():
        data=form.cleaned_data
        try:
            delivery=receive_delivery(data["supplier"].pk,data["reference"],data["received_date"],form_items(formset),request.user,data["notes"],order_id)
            return redirect("delivery_detail",pk=delivery.pk)
        except ValueError as exc:error=str(exc)
    return render(request,"purchase_form.html",{"form":form,"formset":formset,"error_key":error,"title_key":"receive_stock","costs":{str(p.pk):str(p.purchase_cost) for p in Product.objects.filter(active=True)}})

@admin_required
def deliveries(request):
    rows=Delivery.objects.select_related("supplier").order_by("-received_date","-pk")
    supplier=request.GET.get("supplier","")
    if supplier.isdigit():rows=rows.filter(supplier_id=int(supplier))
    return render(request,"deliveries.html",{"page":Paginator(rows,25).get_page(request.GET.get("page"))})

@admin_required
def delivery_detail(request,pk):
    delivery=get_object_or_404(Delivery.objects.select_related("supplier","order").prefetch_related("lines__product","lines__batch"),pk=pk)
    return render(request,"delivery_detail.html",{"delivery":delivery})

@admin_required
def reorder(request):
    data=request.POST if request.method=="POST" else request.GET
    error=None;rows=[]
    try:
        period=int(data.get("period","30"));safety=int(data.get("safety","7"));supplier_id=int(data["supplier"]) if data.get("supplier") else None
        rows=reorder_suggestions(period,safety,supplier_id)
        if request.method=="POST":
            items=[]
            for row in rows:
                product=row["product"]
                if data.get(f"select_{product.pk}"):
                    items.append({"product_id":product.pk,"quantity":int(data.get(f"quantity_{product.pk}",0)),"unit_cost":product.purchase_cost})
            today=timezone.localdate();supplier=get_object_or_404(Supplier,pk=supplier_id)
            order=save_order(supplier_id,today,today+timedelta(days=supplier.lead_time_days),items,request.user)
            return redirect("order_detail",pk=order.pk)
    except (ValueError,TypeError):error="invalid_form"
    return render(request,"reorder.html",{"rows":rows,"suppliers":Supplier.objects.filter(active=True),"error_key":error,"period":data.get("period","30"),"safety":data.get("safety","7"),"selected_supplier":data.get("supplier","")})
