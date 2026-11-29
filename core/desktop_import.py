"""Explicit inventory-only adapter. Never imports desktop users or transactions."""
import uuid
from datetime import datetime
from decimal import Decimal
from openpyxl import load_workbook
from .workbook import inspect_zip,merge_records
from .purchasing import require_admin

def integer(value):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or int(value)!=value or value<0:raise ValueError("invalid_workbook")
    return int(value)

def desktop_inventory(path,actor):
    require_admin(actor);inspect_zip(path)
    book=load_workbook(path,read_only=True,data_only=False)
    try:
        for ws in book:
            for row in ws:
                if any(cell.data_type=="f" for cell in row):raise ValueError("workbook_formula")
        if "Manifest" not in book.sheetnames:raise ValueError("invalid_workbook")
        meta=list(book["Manifest"].values)
        versions={f"Pharmacy workbook v{i}" for i in range(1,5)}
        if not meta or meta[0][0] not in versions or not meta[0][1]:raise ValueError("unsupported_workbook")
        prefix="" if meta[0][0]=="Pharmacy workbook v1" else "_data_"
        counts={row[0]:integer(row[1]) for row in meta[1:]}
        if not {"products","batches"}.issubset(counts):raise ValueError("invalid_workbook")
        data={}
        for table in ("products","batches"):
            if prefix+table not in book.sheetnames:raise ValueError("invalid_workbook")
            rows=iter(book[prefix+table].values);headers=next(rows,())
            if not headers or len(set(headers))!=len(headers):raise ValueError("invalid_workbook")
            data[table]=[];seen=set()
            for values in rows:
                record={name:(value[2:] if isinstance(value,str) and value.startswith("''") else value) for name,value in zip(headers,values)}
                identifier=integer(record.get("id"))
                if not identifier or identifier in seen:raise ValueError("invalid_workbook")
                seen.add(identifier);data[table].append(record)
            if len(data[table])!=counts[table]:raise ValueError("invalid_workbook")
        records={}
        for product in data["products"]:
            cost=product.get("purchase_cost")
            if cost is None:
                costs=[b.get("purchase_unit_cost") for b in data["batches"] if b.get("product_id")==product["id"] and b.get("purchase_unit_cost") is not None]
                if not costs:raise ValueError("desktop_missing_cost")
                cost=costs[-1]
            records[("product",product["id"])]=dict(name=product["name"],dosage_form=product.get("dosage_form") or "",barcode=str(product["barcode"]),category=product.get("category") or "",manufacturer=product.get("manufacturer") or "",selling_price=str(product["selling_price"]),purchase_cost=str(cost),min_stock=integer(product.get("min_stock_level",0)),prescription_required=bool(integer(product.get("prescription_required",0))),active=True)
        for batch in data["batches"]:
            expiry=datetime.strptime(batch["expiry_date"],"%Y-%m-%d").date().isoformat()
            records[("batch",batch["id"])]=dict(product_id=integer(batch["product_id"]),batch_number=batch["batch_number"],expiry_date=expiry,quantity=integer(batch["quantity"]),purchase_cost=str(batch["purchase_unit_cost"]),discount_percent=integer(batch.get("discount_percent",0)),active=True)
        origin=str(uuid.uuid5(uuid.NAMESPACE_URL,"desktop:"+str(meta[0][1])))
        result=merge_records(origin,records,actor)
        return {**result,"inventory_only":True,"excluded_records":sum(count for name,count in counts.items() if name not in ("products","batches"))}
    except (KeyError,TypeError,OverflowError) as exc:raise ValueError("invalid_workbook") from exc
    finally:book.close()
