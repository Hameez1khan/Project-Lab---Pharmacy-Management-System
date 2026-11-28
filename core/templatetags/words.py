from django import template
from core.i18n import tr
register = template.Library()

@register.simple_tag(takes_context=True)
def t(context, key):
    return tr(key, context["request"].language)

@register.simple_tag(takes_context=True)
def field_errors(context, form, field_name):
    errors = form.errors.as_data().get(field_name, [])
    mapping = {"required": "required", "unique": "duplicate", "unique_together": "duplicate", "barcode": "barcode_error"}
    return " ".join(tr(mapping.get(error.code, "invalid_value"), context["request"].language) for error in errors)

@register.simple_tag(takes_context=True)
def page_link(context, page):
    query=context["request"].GET.copy()
    query["page"]=page
    return "?"+query.urlencode()
