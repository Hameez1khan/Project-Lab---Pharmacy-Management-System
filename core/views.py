import hashlib
from datetime import timedelta
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm, UserCreationForm
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST, require_http_methods
from .models import User, LoginAttempt, AuditEvent
from .forms import TeamUserEditForm, TeamPasswordResetForm, AdminPasswordChangeForm
from .permissions import admin_required

@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return redirect("home")
    error = None
    if request.method == "POST":
        username = request.POST.get("username", "")[:150]
        # Never store raw account names or addresses in throttle records.
        key = hashlib.sha256((request.META.get("REMOTE_ADDR", "") + ":" + username.casefold()).encode()).hexdigest()
        now = timezone.now()
        with transaction.atomic():
            attempt, _ = LoginAttempt.objects.get_or_create(key=key, defaults={"started_at": now})
            if attempt.started_at < now - timedelta(minutes=15):
                attempt.count, attempt.started_at = 0, now
            if attempt.count >= 5:
                error = "throttled"
            else:
                attempt.count += 1
                attempt.save()
        if error != "throttled":
            user = authenticate(request, username=username, password=request.POST.get("password", ""))
            if user:
                LoginAttempt.objects.filter(key=key).delete()
                language = request.language
                login(request, user)
                request.session["language"] = language
                AuditEvent.objects.create(actor=user, action="login")
                return redirect("home")
            error = "invalid_login"
    return render(request, "login.html", {"error_key": error}, status=429 if error == "throttled" else 200)

@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        AuditEvent.objects.create(actor=request.user, action="logout")
    language = request.language
    logout(request)
    request.session["language"] = language
    return redirect("login")

@require_POST
def language_view(request):
    language = request.POST.get("language")
    if language not in ("en", "hu", "ar"):
        return JsonResponse({"error": "invalid_language"}, status=400)
    request.session["language"] = language
    destination = request.POST.get("next", "/")
    # Only application-relative paths, never a scheme/host or backslash.
    if not destination.startswith("/") or destination.startswith("//") or "\\" in destination:
        destination = "/"
    return redirect(destination)

@login_required
def home(request):
    return render(request, "home.html")

@login_required
def session_view(request):
    return JsonResponse({"username": request.user.username, "role": request.user.role, "language": request.language})

@login_required
@require_http_methods(["GET", "POST"])
def settings_view(request):
    form_class = AdminPasswordChangeForm if request.user.is_admin else PasswordChangeForm
    form = form_class(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = form.save()
            AuditEvent.objects.create(actor=request.user,
                action="password_changed" if user.pk == request.user.pk else "user_password_reset",
                entity="user", entity_id=str(user.pk))
        if user.pk == request.user.pk:
            update_session_auth_hash(request, user)
        messages.success(request, "saved")
        return redirect("settings")
    return render(request, "settings.html", {"form": form})

class TeamUserForm(UserCreationForm):
    class Meta:
        model = User
        fields = ("username", "role")

@admin_required
@require_http_methods(["GET", "POST"])
def users_view(request):
    form = TeamUserForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = form.save()
            AuditEvent.objects.create(actor=request.user, action="user_created", entity="user", entity_id=str(user.pk),
                                      after={"username": user.username, "role": user.role})
        messages.success(request, "saved")
        return redirect("users")
    return render(request, "users.html", {"team": User.objects.order_by("username"), "form": form})

def _would_remove_last_admin(member, role, active, was_admin=None):
    keeps_admin = active and (role == User.Role.ADMIN or member.is_superuser)
    return ((member.is_admin if was_admin is None else was_admin) and not keeps_admin
            and not User.objects.filter(is_active=True, role=User.Role.ADMIN).exclude(pk=member.pk).exists())

@admin_required
@require_http_methods(["GET", "POST"])
def user_edit(request, pk):
    member = get_object_or_404(User, pk=pk)
    before = {"username": member.username, "role": member.role, "is_active": member.is_active}
    was_admin = member.is_admin
    form = TeamUserEditForm(request.POST or None, instance=member)
    if request.method == "POST" and form.is_valid():
        role = form.cleaned_data["role"]
        active = form.cleaned_data["is_active"]
        if _would_remove_last_admin(member, role, active, was_admin):
            form.add_error(None, "last_admin")
        else:
            with transaction.atomic():
                updated = form.save()
                AuditEvent.objects.create(actor=request.user, action="user_updated", entity="user", entity_id=str(updated.pk), before=before,
                    after={"username": updated.username, "role": updated.role, "is_active": updated.is_active})
            messages.success(request, "saved")
            return redirect("users")
    return render(request, "user_edit.html", {"form": form, "member": member})

@admin_required
@require_http_methods(["GET", "POST"])
def user_password_reset(request, pk):
    member = get_object_or_404(User, pk=pk)
    form = TeamPasswordResetForm(member, request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            form.save()
            AuditEvent.objects.create(actor=request.user, action="user_password_reset", entity="user", entity_id=str(member.pk),
                after={"username": member.username})
        messages.success(request, "saved")
        return redirect("users")
    return render(request, "user_password_reset.html", {"form": form, "member": member})

def csrf_failure(request, reason=""):
    if not hasattr(request, "language"):
        request.language = request.session.get("language", "en")
    return render(request, "error.html", {"error_key": "csrf"}, status=403)
