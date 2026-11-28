from django import template
from core.i18n import tr
register = template.Library()

@register.simple_tag(takes_context=True)
def t(context, key):
    return tr(key, context["request"].language)
