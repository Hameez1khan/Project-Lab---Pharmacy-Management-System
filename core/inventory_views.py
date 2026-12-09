from datetime import timedelta
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction, IntegrityError
from django.db.models import Q, Sum, F
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404, redirect, render
from django.http import Http404
from django.utils import timezone
from django.views.decorators.http import require_POST, require_http_methods
from .forms import ProductForm, BatchForm, AdjustmentForm
from .models import Product, Batch, AuditEvent
from .inventory import products_with_stock, snapshot, audit, adjust_stock
from .permissions import admin_required
from .audit_display import describe_event
from .i18n import CATALOG, tr

@login_required
def products(request):
    rows = products_with_stock().filter(active=True)
    search = request.GET.get("q", "").strip()[:180]
    category = request.GET.get("category", "")[:100]
    if search:
        rows = rows.filter(Q(name__icontains=search) | Q(barcode__icontains=search) | Q(manufacturer__icontains=search))
    if category:
        rows = rows.filter(category=category)
    active = products_with_stock().filter(active=True)
    summary = {"count": active.count(), "stock": active.aggregate(total=Coalesce(Sum("usable_stock"), 0))["total"],
        "low": active.filter(usable_stock__gt=0,usable_stock__lt=F("min_stock")).count(), "out": active.filter(usable_stock=0).count(),
        "category_count":Product.objects.filter(active=True).exclude(category='').values('category').distinct().count(),
        "batch_count":Batch.objects.filter(active=True,product__active=True,quantity__gt=0,expiry_date__gte=timezone.localdate()).count()}
    return render(request, "products.html", {"page": Paginator(rows, 25).get_page(request.GET.get("page")),
        "search": search, "category": category, "can_manage": request.user.is_admin,
        "summary": summary,
        "categories": Product.objects.filter(active=True).order_by("category").values_list("category", flat=True).distinct()})

@login_required
def batches(request):
    rows = Batch.objects.select_related("product").filter(active=True, product__active=True)
    search = request.GET.get("q", "").strip()[:180]
    expiry = request.GET.get("expiry", "")
    today = timezone.localdate()
    if search:
        rows = rows.filter(Q(product__name__icontains=search) | Q(batch_number__icontains=search))
    if expiry == "expired":
        rows = rows.filter(expiry_date__lt=today)
    elif expiry in ("30", "60", "90"):
        rows = rows.filter(expiry_date__gte=today, expiry_date__lte=today+timedelta(days=int(expiry)))
    summary = {"count": rows.model.objects.filter(active=True, product__active=True).count(),
        "stock": rows.filter(expiry_date__gte=today).aggregate(total=Coalesce(Sum("quantity"), 0))["total"],
        "near": rows.filter(expiry_date__gte=today, expiry_date__lte=today + timedelta(days=30)).count(),
        "expired": rows.filter(expiry_date__lt=today).count()}
    page=Paginator(rows,25).get_page(request.GET.get('page'))
    for batch in page:
        sell=batch.product.selling_price
        batch.gross_margin=100*(sell-batch.purchase_cost)/sell if sell>0 and batch.purchase_cost>0 else None
        batch.expiry_status='expired' if batch.expiry_date<today else 'expiring_soon' if batch.expiry_date<=today+timedelta(days=30) else 'batch_valid'
    return render(request, "batches.html", {"page": page,
        "search":search, "expiry":expiry, "today":today, "summary":summary, "can_manage": request.user.is_admin})

@login_required
def product_detail(request, pk):
    product = get_object_or_404(products_with_stock().filter(active=True), pk=pk)
    batches = product.batches.filter(active=True).order_by("expiry_date", "pk")
    return render(request, "product_detail.html", {"product": product, "batches": batches, "can_manage": request.user.is_admin})

@login_required
def batch_detail(request, pk):
    batch = get_object_or_404(Batch.objects.select_related("product").filter(active=True, product__active=True), pk=pk)
    return render(request, "batch_detail.html", {"batch": batch, "can_manage": request.user.is_admin})

@admin_required
@require_http_methods(["GET", "POST"])
def product_edit(request, pk=None):
    return edit_record(request, Product, ProductForm, "products", pk)

@admin_required
@require_http_methods(["GET", "POST"])
def batch_edit(request, pk=None):
    return edit_record(request, Batch, BatchForm, "batches", pk)

def edit_record(request, model, form_type, destination, pk):
    with transaction.atomic():
        item = get_object_or_404(model, pk=pk, active=True) if pk else None
        before = snapshot(item) if item else {}
        form = form_type(request.POST or None, instance=item)
        if request.method == "POST" and form.is_valid():
            try:
                with transaction.atomic():
                    item = form.save()
                    audit(request.user, "updated" if pk else "created", item, before)
            except IntegrityError:
                form.add_error(None, "duplicate")
            else:
                messages.success(request, "saved")
                return redirect(destination)
    return render(request, "edit.html", {"form":form, "title_key":destination, "back":destination})

@admin_required
@require_http_methods(["GET", "POST"])
def adjustment(request, pk):
    batch = get_object_or_404(Batch, pk=pk, active=True)
    form = AdjustmentForm(request.POST or None)
    error = None
    if request.method == "POST" and form.is_valid():
        try:
            adjust_stock(pk, form.cleaned_data["change"], form.cleaned_data["reason"], request.user)
        except ValueError as exc:
            error = str(exc)
        else:
            messages.success(request, "saved")
            return redirect("batches")
    return render(request,"edit.html", {"form":form,"title_key":"adjust_stock","back":"batches","subtitle":str(batch),"error_key":error})

@admin_required
@require_POST
def archive(request, kind, pk):
    if kind not in ("product", "batch"):
        raise Http404
    model = Product if kind == "product" else Batch
    destination = "products" if kind == "product" else "batches"
    with transaction.atomic():
        item = get_object_or_404(model, pk=pk, active=True)
        has_stock = item.batches.filter(quantity__gt=0).exists() if kind == "product" else item.quantity > 0
        if has_stock:
            messages.error(request, "archive_stock")
        else:
            before = snapshot(item)
            item.active = False
            item.save(update_fields=["active"])
            audit(request.user, "archived", item, before)
            messages.success(request,"saved")
    return redirect(destination)

@admin_required
def audit_history(request):
    rows = AuditEvent.objects.select_related("actor").order_by("-created_at", "-pk")
    search = request.GET.get("q", "")[:180]
    if search:
        actions = [key for key in CATALOG if search.casefold() in tr(key, request.language).casefold()]
        roles = [role for role, key in [('admin', 'admin'), ('pharmacist', 'pharmacist')]
                 if key in CATALOG and search.casefold() in tr(key, request.language).casefold()]
        rows = rows.filter(Q(actor__username__icontains=search) | Q(actor__role__icontains=search)
            | Q(actor__role__in=roles) | Q(action__icontains=search) | Q(action__in=actions)
            | Q(entity__icontains=search) | Q(entity_id__icontains=search)
            | Q(before__icontains=search) | Q(after__icontains=search))
    page = Paginator(rows,25).get_page(request.GET.get("page"))
    for event in page:
        event.description = describe_event(event, request.language)
    return render(request,"audit.html", {"page":page,"search":search})
