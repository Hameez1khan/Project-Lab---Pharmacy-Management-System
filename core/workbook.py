import json
import math
import zipfile
from datetime import date,datetime
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from django.db import transaction
from django.core.exceptions import ValidationError
from openpyxl import Workbook,load_workbook
from openpyxl.styles import Font,PatternFill,Alignment
from . import models
from .inventory import snapshot
from .i18n import tr,CATALOG
from .purchasing import require_admin

VERSION="Khalis Dawa Web workbook v1"
MODELS=[models.User,models.Supplier,models.Product,models.Batch,models.Sale,models.SaleLine,models.Allocation,
    models.Prescription,models.SaleReturn,models.ReturnLine,models.ReturnAllocation,models.PurchaseOrder,
    models.PurchaseOrderLine,models.Delivery,models.DeliveryLine,models.AuditEvent,models.PerformanceMetric]
REGISTRY={model._meta.model_name:model for model in MODELS}
USER_FIELDS={"username","first_name","last_name","role"}

def fields_for(model):
    return [field for field in model._meta.fields if not field.primary_key and (model!=models.User or field.name in USER_FIELDS)]

def values_for(instance):
    data=snapshot(instance)
    for field in fields_for(type(instance)):
        value=getattr(instance,field.attname)
        if value is not None and hasattr(field,"decimal_places"):
            data[field.attname]=str(Decimal(value).quantize(Decimal(1).scaleb(-field.decimal_places)))
    return {field.attname:data[field.attname] for field in fields_for(type(instance))}

def safe_cell(value):
    if isinstance(value,str) and value.startswith(("=","+","-","@")):
        return "'"+value
    return value

def sheet(book,title,headers,rows,rtl=False):
    ws=book.create_sheet(title[:31]);ws.append(headers);ws.freeze_panes="A2";ws.sheet_view.rightToLeft=rtl
    for row in rows:ws.append([safe_cell(value) for value in row])
    for cell in ws[1]:cell.font=Font(bold=True,color="FFFFFF");cell.fill=PatternFill("solid",fgColor="137963")
    ws.auto_filter.ref=ws.dimensions
    for column in ws.columns:
        letter=column[0].column_letter;ws.column_dimensions[letter].width=min(45,max(12,max((len(str(c.value or "")) for c in column[:200]),default=12)+2))
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment=Alignment(vertical="top")
            if isinstance(cell.value,(float,Decimal)):cell.number_format='#,##0.00'
            elif isinstance(cell.value,datetime):cell.number_format='yyyy-mm-dd hh:mm:ss'
            elif isinstance(cell.value,date):cell.number_format='yyyy-mm-dd'
    return ws

def export_book(path,actor,language="en"):
    require_admin(actor)
    # Materialize one consistent snapshot; formatting/compression never holds the write lock.
    with transaction.atomic():
        origin,_=models.DataOrigin.objects.get_or_create(pk=1)
        origin_token=str(origin.token)
        records={model:list(model.objects.order_by("pk")) for model in MODELS}
    lookup={model:{item.pk:item for item in items} for model,items in records.items()}
    product=lambda pk:lookup[models.Product][pk].name
    supplier=lambda pk:lookup[models.Supplier][pk].name
    username=lambda pk:lookup[models.User][pk].username if pk else ""
    order=lambda pk:lookup[models.PurchaseOrder][pk].reference if pk else ""
    batch=lambda pk:lookup[models.Batch][pk].batch_number
    book=Workbook();book.remove(book.active)
    def visible(title,headers,rows):
        sheet(book,tr(title,language),["#"]+[tr(key,language) for key in headers],
            ((n,*row) for n,row in enumerate(rows,1)),language=="ar")
    visible("products",["name","dosage_form","barcode","category","manufacturer","selling_price","purchase_cost","min_stock","prescription_required","status"],
        ((p.name,p.dosage_form,p.barcode,p.category,p.manufacturer,p.selling_price,p.purchase_cost,p.min_stock,tr("yes" if p.prescription_required else "no",language),tr("active" if p.active else "inactive",language)) for p in records[models.Product]))
    visible("batches",["product","batch_number","expiry_date","quantity","purchase_cost","discount_percent","status"],
        ((product(b.product_id),b.batch_number,b.expiry_date,b.quantity,b.purchase_cost,b.discount_percent,tr("active" if b.active else "inactive",language)) for b in records[models.Batch]))
    visible("sales",["receipt","date","username","payment_method","total"],
        ((f"KD-{s.pk}",s.created_at.replace(tzinfo=None),username(s.cashier_id),tr(s.payment_method,language),s.total) for s in records[models.Sale]))
    visible("sale_lines",["receipt","product","quantity","unit_price","total"],
        ((f"KD-{line.sale_id}",line.product_name,line.quantity,line.unit_price,line.subtotal) for line in records[models.SaleLine]))
    visible("batch_allocations",["receipt","product","batch_number","expiry_date","quantity"],
        ((f"KD-{lookup[models.SaleLine][a.line_id].sale_id}",lookup[models.SaleLine][a.line_id].product_name,a.batch_number,a.expiry_date,a.quantity) for a in records[models.Allocation]))
    visible("suppliers",["name","contact_person","email","phone","address","lead_time_days"],
        ((s.name,s.contact_person,s.email,s.phone,s.address,s.lead_time_days) for s in records[models.Supplier]))
    visible("purchase_orders",["reference","supplier","order_date","expected_date","status","total","notes"],
        ((o.reference,supplier(o.supplier_id),o.order_date,o.expected_date,tr(o.status,language),o.total,o.notes) for o in records[models.PurchaseOrder]))
    visible("order_lines",["reference","product","quantity","received","outstanding","unit_cost"],
        ((order(line.order_id),product(line.product_id),line.quantity,line.received_quantity,line.outstanding,line.unit_cost) for line in records[models.PurchaseOrderLine]))
    visible("purchase_history",["reference","supplier","received_date","total","notes"],
        ((d.reference,supplier(d.supplier_id),d.received_date,d.total,d.notes) for d in records[models.Delivery]))
    visible("delivery_lines",["reference","product","batch_number","quantity","unit_cost","total"],
        ((lookup[models.Delivery][line.delivery_id].reference,product(line.product_id),batch(line.batch_id),line.quantity,line.unit_cost,line.subtotal) for line in records[models.DeliveryLine]))
    visible("returns",["receipt","date","username","total","reason"],
        ((f"KD-{r.sale_id}",r.created_at.replace(tzinfo=None),username(r.actor_id),r.total,r.reason) for r in records[models.SaleReturn]))
    visible("return_lines",["receipt","product","quantity","total"],
        ((f"KD-{lookup[models.SaleReturn][line.return_record_id].sale_id}",lookup[models.SaleLine][line.sale_line_id].product_name,line.quantity,line.subtotal) for line in records[models.ReturnLine]))
    visible("prescriptions",["receipt","product","customer_name","customer_identity"],
        ((f"KD-{lookup[models.SaleLine][p.line_id].sale_id}",lookup[models.SaleLine][p.line_id].product_name,p.customer_name,p.customer_identity) for p in records[models.Prescription]))
    visible("audit",["date","username","action","before","after"],
        ((a.created_at.replace(tzinfo=None),username(a.actor_id),tr(a.action,language) if a.action in CATALOG else a.action,json.dumps(a.before,ensure_ascii=False),json.dumps(a.after,ensure_ascii=False)) for a in records[models.AuditEvent]))
    visible("performance",["date","operation","phase","kind","duration_ms"],
        ((m.created_at.replace(tzinfo=None),tr(m.operation,language),tr("total_duration" if m.phase=="total" else m.phase,language),tr(m.kind,language),m.duration_ms) for m in records[models.PerformanceMetric]))
    manifest=book.create_sheet("Manifest");manifest.append([VERSION,origin_token])
    technical=book.create_sheet("_records");technical.append(["model","source_id","chunk","payload"])
    for model,items in records.items():
        for item in items:
            payload=json.dumps(values_for(item),ensure_ascii=True,sort_keys=True,allow_nan=False)
            for index,offset in enumerate(range(0,len(payload),30000)):
                technical.append([model._meta.model_name,item.pk,index,payload[offset:offset+30000]])
                technical.cell(technical.max_row,4).data_type="s"
        manifest.append([model._meta.model_name,len(items)])
    manifest.sheet_state=technical.sheet_state="hidden"
    book.save(path)
    return Path(path)
def inspect_zip(path):
    if Path(path).stat().st_size>20*1024*1024:raise ValueError("file_too_large")
    try:
        with zipfile.ZipFile(path) as archive:
            infos=archive.infolist()
            if len(infos)>5000 or sum(i.file_size for i in infos)>150*1024*1024:
                raise ValueError("file_too_large")
            if any(i.file_size>100*1024*1024 or i.flag_bits&1 for i in infos):raise ValueError("invalid_workbook")
    except zipfile.BadZipFile as exc:raise ValueError("invalid_workbook") from exc

def read_book(path):
    inspect_zip(path)
    book=load_workbook(path,read_only=True,data_only=False)
    try:
        for ws in book:
            for row in ws:
                if any(cell.data_type=="f" for cell in row):raise ValueError("workbook_formula")
        if "Manifest" not in book.sheetnames:raise ValueError("invalid_workbook")
        manifest=list(book["Manifest"].values)
        if not manifest or manifest[0][0]!=VERSION:raise ValueError("unsupported_workbook")
        import uuid
        origin=str(uuid.UUID(str(manifest[0][1])))
        counts={row[0]:row[1] for row in manifest[1:]}
        if len(counts)!=len(manifest)-1 or any(isinstance(count,bool) or not isinstance(count,int) or count<0 for count in counts.values()):raise ValueError("invalid_workbook")
        if set(counts)!=set(REGISTRY) or "_records" not in book.sheetnames:raise ValueError("invalid_workbook")
        rows=iter(book["_records"].values)
        if tuple(next(rows,()))!=("model","source_id","chunk","payload"):raise ValueError("invalid_workbook")
        chunks={}
        for model,source_id,index,payload in rows:
            if model not in REGISTRY or isinstance(source_id,bool) or not isinstance(source_id,int) or source_id<1 or isinstance(index,bool) or not isinstance(index,int) or not isinstance(payload,str):raise ValueError("invalid_workbook")
            key=(model,source_id);parts=chunks.setdefault(key,[])
            if index!=len(parts) or len(parts)>100:raise ValueError("invalid_workbook")
            parts.append(payload)
        def invalid_constant(value):raise ValueError("invalid_workbook")
        def unique_object(pairs):
            result={}
            for key,value in pairs:
                if key in result:raise ValueError("invalid_workbook")
                result[key]=value
            return result
        records={key:json.loads("".join(parts),parse_constant=invalid_constant,object_pairs_hook=unique_object) for key,parts in chunks.items()}
        for model,count in counts.items():
            if sum(key[0]==model for key in records)!=count:raise ValueError("invalid_workbook")
        return origin,records
    except (KeyError,TypeError,json.JSONDecodeError) as exc:raise ValueError("invalid_workbook") from exc
    finally:book.close()

def natural_lookup(model,payload):
    keys={models.User:("username",),models.Supplier:("name",),models.Product:("barcode",),models.Batch:("product_id","batch_number"),models.Sale:("token",),models.SaleLine:("sale_id","product_id"),models.Allocation:("line_id","batch_id"),models.Prescription:("line_id",),models.SaleReturn:("token",),models.ReturnLine:("return_record_id","sale_line_id"),models.ReturnAllocation:("return_line_id","allocation_id"),models.PurchaseOrder:("transfer_key",),models.PurchaseOrderLine:("order_id","product_id"),models.Delivery:("reference",),models.AuditEvent:("transfer_key",),models.PerformanceMetric:("transfer_key",)}.get(model)
    if model==models.DeliveryLine:
        return model.objects.filter(transfer_key=payload["transfer_key"]).first()
    return model.objects.filter(**{key:payload[key] for key in keys}).first() if keys else None

@transaction.atomic
def merge_records(origin,records,actor):
    require_admin(actor)
    local,_=models.DataOrigin.objects.get_or_create(pk=1)
    mapping={};added=skipped=0
    for model in MODELS:
        label=model._meta.model_name
        for (record_model,source_id),original in records.items():
            if record_model!=label:continue
            allowed={field.attname for field in fields_for(model)}
            if not isinstance(original,dict) or set(original)!=allowed:raise ValueError("invalid_workbook")
            payload=dict(original)
            for field in fields_for(model):
                value=payload[field.attname]
                if field.is_relation and value is not None:
                    if isinstance(value,bool) or not isinstance(value,int) or value<1:raise ValueError("invalid_workbook")
                    relation=(field.related_model._meta.model_name,value)
                    if relation not in mapping:raise ValueError("missing_relationship")
                    payload[field.attname]=mapping[relation]
                elif not field.is_relation:
                    try:payload[field.attname]=field.to_python(value)
                    except (ValidationError,ValueError,TypeError) as exc:raise ValueError("invalid_workbook") from exc
                    value=payload[field.attname]
                    if isinstance(value,(float,Decimal)) and not math.isfinite(value):raise ValueError("invalid_workbook")
            stored=models.TransferMap.objects.filter(origin=origin,model=label,source_id=source_id).first()
            existing=model.objects.filter(pk=source_id if origin==str(local.token) else stored.target_id if stored else -1).first()
            existing=existing or natural_lookup(model,payload)
            candidate=model(**payload)
            if model==models.User:candidate.set_unusable_password();candidate.is_active=False
            if existing:
                candidate.pk=existing.pk
                if values_for(existing)!=values_for(candidate):raise ValueError("import_conflict")
                mapping[(label,source_id)]=existing.pk;skipped+=1
            else:
                try:candidate.full_clean()
                except ValidationError as exc:raise ValueError("invalid_workbook") from exc
                candidate.save()
                automatic={field.attname:payload[field.attname] for field in fields_for(model) if getattr(field,"auto_now_add",False) or getattr(field,"auto_now",False)}
                if automatic:model.objects.filter(pk=candidate.pk).update(**automatic)
                mapping[(label,source_id)]=candidate.pk;added+=1
            models.TransferMap.objects.get_or_create(origin=origin,model=label,source_id=source_id,defaults={"target_id":mapping[(label,source_id)]})
    from .integrity import validate_business_integrity
    validate_business_integrity()
    return {"added":added,"skipped":skipped}

def import_book(path,actor):
    require_admin(actor)
    origin,records=read_book(path)
    return merge_records(origin,records,actor)
