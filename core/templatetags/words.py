from django import template
from core.i18n import tr
register = template.Library()

@register.filter
def grouped(value, places=None):
    """Group display numbers without modifying identifiers or submitted values."""
    from decimal import Decimal, InvalidOperation
    if value is None or isinstance(value, bool):
        return value
    try:
        number = Decimal(str(value))
        if not number.is_finite():
            return value
        if places is not None:
            return format(number, f",.{int(places)}f")
        return format(number, ",f")
    except (InvalidOperation, ValueError, TypeError):
        return value

@register.simple_tag(takes_context=True)
def lucide_actions(context):
    from core.i18n import CATALOG
    names = {"search": "search", "edit": "pencil", "delete": "trash", "download": "download",
             "save": "save", "add": "plus", "archive": "archive", "logout": "log-out",
             "cancel": "x", "previous": "arrow-left", "next": "arrow-right",
             "details": "eye", "return_items": "undo-2", "checkout": "shopping-cart",
             "receipt": "receipt", "confirm_refund": "check", "adjust_stock": "sliders-horizontal",
             "export_report": "download", "export_data": "download", "backup": "save",
             "merge_data": "package", "desktop_inventory": "package", "restore": "undo-2",
             "purchase_history": "receipt", "purchase_orders": "truck", "reset_password": "settings"}
    return {tr(key, context["request"].language): value for key, value in names.items() if key in CATALOG}

@register.simple_tag(takes_context=True)
def t(context, key):
    return tr(key, context["request"].language)

@register.simple_tag(takes_context=True)
def field_errors(context, form, field_name):
    errors = form.errors.as_data().get(field_name, [])
    mapping = {"required": "required", "unique": "duplicate", "unique_together": "duplicate", "barcode": "barcode_error"}
    mapping.update({"password_too_common": "password_common_error",
                    "password_too_short": "password_short_error",
                    "password_too_similar": "password_similar_error",
                    "password_entirely_numeric": "password_numeric_error",
                    "password_mismatch": "password_match_error",
                    "password_incorrect": "password_current_error"})
    return " ".join(tr(mapping.get(error.code, "invalid_value"), context["request"].language) for error in errors)

@register.simple_tag(takes_context=True)
def page_link(context, page):
    query=context["request"].GET.copy()
    query["page"]=page
    return "?"+query.urlencode()
