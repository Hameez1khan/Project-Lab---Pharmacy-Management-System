from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone
from .reporting import report_data,dashboard_data
from .performance import performance_statistics
from .permissions import admin_required
from .i18n import CATALOG,tr

REPORT_TYPES=("daily","monthly","movement","fast","slow","low_stock","reorder","expiry","inventory","suppliers","returns")

@login_required
def dashboard(request):
    return render(request,"dashboard.html",dashboard_data())

@admin_required
def reports(request):
    today=timezone.localdate()
    start=request.GET.get("start",today.replace(day=1).isoformat());end=request.GET.get("end",today.isoformat());kind=request.GET.get("kind","daily")
    try:data=report_data(start,end,kind)
    except ValueError:return render(request,"reports.html",{"error_key":"invalid_date","types":REPORT_TYPES,"start":start,"end":end,"kind":kind},status=400)
    return render(request,"reports.html",{**data,"types":REPORT_TYPES,"job_strings":{key:tr(key,request.language) for key in CATALOG}})

@admin_required
def performance(request):
    try:days=int(request.GET.get("days","30"));rows=performance_statistics(days)
    except (ValueError,TypeError):return render(request,"error.html",{"error_key":"invalid_form"},status=400)
    return render(request,"performance.html",{"rows":rows,"days":str(days)})
