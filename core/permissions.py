from functools import wraps
from django.contrib.auth.decorators import login_required
from django.shortcuts import render

def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(request, *args, **kwargs):
        if not request.user.is_admin:
            return render(request, "error.html", {"error_key": "forbidden"}, status=403)
        return view(request, *args, **kwargs)
    return wrapped
