from .i18n import CATALOG, tr


def describe_event(event, language):
    before = event.before if isinstance(event.before, dict) else {}
    after = event.after if isinstance(event.after, dict) else {}
    label = tr(event.action, language) if event.action in CATALOG else event.action.replace('_', ' ').capitalize()
    name = after.get('batch_number') or before.get('batch_number') or after.get('name') or before.get('name') or after.get('username') or before.get('username')
    reference = name or (f'{event.entity} #{event.entity_id}' if event.entity_id else '')
    parts = [label + (f' - {reference}' if reference else '')]
    if 'quantity' in before and 'quantity' in after and before['quantity'] != after['quantity']:
        parts.append(f"{before['quantity']} → {after['quantity']} {tr('audit_units', language)}")
    total = after.get('total', before.get('total'))
    if total is not None:
        parts.append(f'HUF {total}')
    reason = after.get('reason')
    if reason:
        parts.append(str(reason))
    return ' · '.join(parts)
