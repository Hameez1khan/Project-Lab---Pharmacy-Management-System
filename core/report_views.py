from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone
from .reporting import report_data,dashboard_data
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

