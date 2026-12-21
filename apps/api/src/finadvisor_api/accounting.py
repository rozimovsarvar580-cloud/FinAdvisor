<<<<<<< HEAD
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
=======
import csv
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from io import BytesIO, StringIO
from typing import Annotated, Any, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import Response
from finance_engine.money import accounting_totals, quantize_money, sum_decimal_amounts
from openpyxl import Workbook, load_workbook
from pydantic import BaseModel, Field
>>>>>>> loop/work
from sqlalchemy import select
from sqlalchemy.orm import Session

from finadvisor_api.auth import get_current_user
<<<<<<< HEAD
from finadvisor_api.database import get_db
from finadvisor_api.models import LedgerEntry, User
from finadvisor_api.schemas import LedgerEntryCreateRequest, LedgerEntryResponse

router = APIRouter(prefix="/accounting", tags=["accounting"])
ACCOUNTING_ROLES = {"tadbirkor", "buxgalter"}
=======
from finadvisor_api.businesses import require_owned_business
from finadvisor_api.database import get_db
from finadvisor_api.models import (
    AccountingPreference,
    AccountingRecord,
    LedgerEntry,
    User,
)
from finadvisor_api.schemas import LedgerEntryCreateRequest, LedgerEntryResponse
from finadvisor_api.team import resolve_accounting_owner_id
from finadvisor_api.upload_safety import (
    MAX_UPLOAD_BYTES,
    UploadSafetyError,
    count_csv_data_rows,
    count_xlsx_data_rows,
    validate_upload,
)

router = APIRouter(prefix="/accounting", tags=["accounting"])
reports_router = APIRouter(prefix="/reports", tags=["reports"])
ACCOUNTING_ROLES = {"tadbirkor", "buxgalter"}
RESOURCES = {"inventory", "stock-movements", "sales", "expenses", "employees"}
REPORT_PERIODS = {"day", "week", "month", "year"}
IMPORT_TEMPLATE_COLUMNS = {
    "sales": ("date", "amount", "category", "description"),
    "expenses": ("date", "amount", "category", "description"),
    "inventory": ("name", "quantity", "unit", "item_type"),
}
IMPORT_REQUIRED_COLUMNS = {
    "sales": {"date", "amount", "category"},
    "expenses": {"date", "amount", "category"},
    "inventory": {"name", "quantity", "unit"},
}
IMPORT_ALLOWED_COLUMNS = {
    "sales": {"date", "amount", "category", "description"},
    "expenses": {"date", "amount", "category", "description"},
    "inventory": {"name", "quantity", "unit", "item_type"},
}
IMPORT_FORMATS = {
    "csv": ("text/csv; charset=utf-8", ".csv"),
    "xlsx": (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ".xlsx",
    ),
}


def _report_dates(period: str, today: date) -> tuple[date, date]:
    if period == "day":
        return today, today
    if period == "week":
        start = today - timedelta(days=today.weekday())
        return start, start + timedelta(days=6)
    if period == "month":
        start = today.replace(day=1)
        next_month = date(today.year + (today.month == 12), today.month % 12 + 1, 1)
        return start, next_month - timedelta(days=1)
    if period == "year":
        return date(today.year, 1, 1), date(today.year, 12, 31)
    raise HTTPException(status_code=404, detail="reports.period_not_found")


def _amount(data: dict[str, Any], *keys: str) -> Decimal:
    raw = next((data[key] for key in keys if key in data), "0")
    try:
        value = Decimal(str(raw))
    except (InvalidOperation, ValueError):
        return Decimal(0)
    return value if value.is_finite() else Decimal(0)


def _record_date(data: dict[str, Any]) -> date | None:
    raw = data.get("date") or data.get("entry_date") or data.get("occurred_at")
    try:
        return date.fromisoformat(str(raw)[:10]) if raw else None
    except ValueError:
        return None


def _build_report(db: Session, user: User, period: str, today: date) -> dict[str, Any]:
    start, end = _report_dates(period, today)
    owner_id = resolve_accounting_owner_id(db, user)
    records = db.scalars(select(AccountingRecord).where(
        AccountingRecord.owner_id == owner_id,
        AccountingRecord.resource.in_(("sales", "expenses", "stock-movements", "inventory")),
    )).all()
    selected = [r for r in records if (d := _record_date(r.data)) is not None and start <= d <= end]
    sales = [r for r in selected if r.resource == "sales"]
    expenses = [r for r in selected if r.resource == "expenses"]
    movements = [r for r in selected if r.resource == "stock-movements"]
    inventory = [r for r in records if r.resource == "inventory"]
    totals = accounting_totals(
        (_amount(r.data, "amount", "total", "revenue") for r in sales),
        (_amount(r.data, "amount", "total", "expense") for r in expenses),
        (_amount(r.data, "tax_amount", "tax") for r in sales + expenses),
    )
    stock_in = sum_decimal_amounts(_amount(r.data, "quantity", "amount") for r in movements
                                   if str(r.data.get("direction", r.data.get("type", ""))).lower() in {"in", "stock_in", "purchase"})
    stock_sold = sum_decimal_amounts(_amount(r.data, "quantity", "amount") for r in movements
                                     if str(r.data.get("direction", r.data.get("type", ""))).lower() in {"sold", "sale", "out"})
    remaining = sum_decimal_amounts(_amount(r.data, "quantity", "remaining", "stock") for r in inventory)
    return {"period": period, "start_date": start.isoformat(), "end_date": end.isoformat(), "currency": "UZS",
            "revenue": format(totals["revenue"], "f"), "expenses": format(totals["expenses"], "f"),
            "profit": format(totals["profit"], "f"), "taxes": format(totals["taxes"], "f"),
            "stock": {"in": format(quantize_money(stock_in), "f"), "sold": format(quantize_money(stock_sold), "f"),
                      "remaining": format(quantize_money(remaining), "f")}}


class AccountingSyncRequest(BaseModel):
    client_id: str = Field(min_length=1, max_length=128)
    data: dict[str, Any]
    business_id: str | None = Field(default=None, min_length=1, max_length=36)


class AccountingPreferenceRequest(BaseModel):
    business_type: Literal["goods", "services", "mixed"]


def _require_role(user: User, roles: set[str]) -> None:
    if user.role not in roles:
        raise HTTPException(status_code=403, detail="accounting.role_required")
>>>>>>> loop/work


def _require_accounting_role(user: User) -> None:
    if user.role not in ACCOUNTING_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="accounting.role_required",
        )


def _entry_response(entry: LedgerEntry) -> LedgerEntryResponse:
    return LedgerEntryResponse(
        id=entry.id,
<<<<<<< HEAD
=======
        business_id=entry.business_id,
>>>>>>> loop/work
        entry_date=entry.entry_date,
        category=entry.category,
        amount=format(entry.amount, "f"),
        currency="UZS",
        description=entry.description,
    )


@router.get("/entries", response_model=dict[str, list[LedgerEntryResponse]])
def list_entries(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
<<<<<<< HEAD
) -> dict[str, list[LedgerEntryResponse]]:
    _require_accounting_role(user)
    entries = db.scalars(
        select(LedgerEntry)
        .where(LedgerEntry.owner_id == user.id)
        .order_by(LedgerEntry.entry_date.desc(), LedgerEntry.created_at.desc())
    ).all()
=======
    business_id: str | None = None,
) -> dict[str, list[LedgerEntryResponse]]:
    _require_accounting_role(user)
    owner_id = resolve_accounting_owner_id(db, user)
    require_owned_business(db, business_id, owner_id)
    query = select(LedgerEntry).where(LedgerEntry.owner_id == owner_id)
    if business_id is not None:
        query = query.where(LedgerEntry.business_id == business_id)
    entries = db.scalars(query.order_by(
        LedgerEntry.entry_date.desc(), LedgerEntry.created_at.desc()
    )).all()
>>>>>>> loop/work
    return {"items": [_entry_response(entry) for entry in entries]}


@router.post(
    "/entries",
    response_model=LedgerEntryResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_entry(
    payload: LedgerEntryCreateRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> LedgerEntryResponse:
    _require_accounting_role(user)
<<<<<<< HEAD
    entry = LedgerEntry(
        id=f"ledger-{uuid4().hex}",
        owner_id=user.id,
=======
    owner_id = resolve_accounting_owner_id(db, user)
    business = require_owned_business(db, payload.business_id, owner_id)
    entry = LedgerEntry(
        id=f"ledger-{uuid4().hex}",
        owner_id=owner_id,
        business_id=business.id if business is not None else None,
>>>>>>> loop/work
        entry_date=payload.entry_date,
        category=payload.category,
        amount=payload.amount,
        currency="UZS",
        description=payload.description,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return _entry_response(entry)
<<<<<<< HEAD
=======


@router.get("/preferences")
def get_accounting_preferences(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    _require_role(user, ACCOUNTING_ROLES)
    owner_id = resolve_accounting_owner_id(db, user)
    preference = db.get(AccountingPreference, owner_id)
    return {"business_type": preference.business_type if preference else "goods"}


@router.put("/preferences")
def update_accounting_preferences(
    payload: AccountingPreferenceRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    _require_role(user, ACCOUNTING_ROLES)
    owner_id = resolve_accounting_owner_id(db, user)
    preference = db.get(AccountingPreference, owner_id)
    if preference is None:
        preference = AccountingPreference(
            owner_id=owner_id, business_type=payload.business_type
        )
        db.add(preference)
    else:
        preference.business_type = payload.business_type
    db.commit()
    return {"business_type": preference.business_type}


@router.get("/{resource}")
def list_resource(
    resource: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    business_id: str | None = None,
) -> dict[str, list[dict[str, Any]]]:
    _require_role(user, ACCOUNTING_ROLES)
    if resource not in RESOURCES:
        raise HTTPException(status_code=404, detail="accounting.resource_not_found")
    owner_id = resolve_accounting_owner_id(db, user)
    require_owned_business(db, business_id, owner_id)
    query = select(AccountingRecord).where(
        AccountingRecord.owner_id == owner_id, AccountingRecord.resource == resource
    )
    if business_id is not None:
        query = query.where(AccountingRecord.business_id == business_id)
    records = db.scalars(query.order_by(AccountingRecord.created_at)).all()
    return {
        "items": [
            {
                "id": record.id,
                "client_id": record.client_id,
                "data": record.data,
                "business_id": record.business_id,
                **(
                    {
                        "item_type": record.item_type,
                        "unit": record.unit,
                        "service_duration_minutes": record.service_duration_minutes,
                        "tracks_inventory": record.tracks_inventory,
                    }
                    if resource == "inventory"
                    else {}
                ),
            }
            for record in records
        ]
    }


def _catalog_metadata(
    data: dict[str, Any], business_type: str
) -> tuple[str | None, str | None, int | None, bool | None]:
    item_type = data.get("item_type")
    if item_type is None:
        item_type = "service" if business_type == "services" else "goods"
    if item_type not in {"goods", "service"}:
        raise HTTPException(status_code=422, detail="accounting.item_type_invalid")
    if business_type == "goods" and item_type != "goods":
        raise HTTPException(status_code=422, detail="accounting.item_type_business_mismatch")
    if business_type == "services" and item_type != "service":
        raise HTTPException(status_code=422, detail="accounting.item_type_business_mismatch")

    unit = data.get("unit")
    if "item_type" in data and (
        not isinstance(unit, str) or not unit.strip() or len(unit.strip()) > 32
    ):
        raise HTTPException(status_code=422, detail="accounting.unit_invalid")
    if unit is not None and (
        not isinstance(unit, str) or not unit.strip() or len(unit.strip()) > 32
    ):
        raise HTTPException(status_code=422, detail="accounting.unit_invalid")

    duration = data.get("service_duration_minutes")
    if duration is not None:
        if isinstance(duration, bool):
            raise HTTPException(
                status_code=422, detail="accounting.service_duration_invalid"
            )
        try:
            service_duration = int(str(duration))
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=422, detail="accounting.service_duration_invalid"
            ) from None
        if service_duration <= 0 or item_type != "service":
            raise HTTPException(
                status_code=422, detail="accounting.service_duration_invalid"
            )
    else:
        service_duration = None
    return item_type, unit.strip() if isinstance(unit, str) else None, service_duration, item_type == "goods"


def _validate_custom_category(resource: str, data: dict[str, Any]) -> None:
    if resource not in {"sales", "expenses"} or "category" not in data:
        return
    category = data["category"]
    if not isinstance(category, str) or not category.strip() or len(category.strip()) > 64:
        raise HTTPException(status_code=422, detail="accounting.category_invalid")


def _import_cell_text(value: Any) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return "" if value is None else str(value).strip()


def _read_import_rows(content: bytes, extension: str) -> list[list[Any]]:
    if extension == ".csv":
        try:
            return list(
                csv.reader(
                    StringIO(content.decode("utf-8-sig"), newline=""), strict=True
                )
            )
        except (csv.Error, UnicodeDecodeError) as error:
            raise UploadSafetyError("invalid_file") from error

    workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    try:
        return list(workbook.active.iter_rows(values_only=True))
    finally:
        workbook.close()


def _parse_import_decimal(value: str) -> str | None:
    try:
        parsed = Decimal(value)
    except (InvalidOperation, ValueError):
        return None
    if not parsed.is_finite() or parsed < 0:
        return None
    return format(parsed, "f")


@router.get("/templates/{resource}/{file_format}")
def download_import_template(resource: str, file_format: str) -> Response:
    if resource not in IMPORT_TEMPLATE_COLUMNS:
        raise HTTPException(status_code=404, detail="accounting.resource_not_found")
    if file_format not in IMPORT_FORMATS:
        raise HTTPException(status_code=404, detail="accounting.import_format_not_found")

    media_type, extension = IMPORT_FORMATS[file_format]
    columns = IMPORT_TEMPLATE_COLUMNS[resource]
    if file_format == "csv":
        output = StringIO(newline="")
        csv.writer(output, lineterminator="\n").writerow(columns)
        content = output.getvalue().encode("utf-8-sig")
    else:
        workbook = Workbook()
        workbook.active.title = resource.title()
        workbook.active.append(columns)
        output = BytesIO()
        workbook.save(output)
        content = output.getvalue()
    return Response(
        content,
        media_type=media_type,
        headers={
            "Content-Disposition": (
                f'attachment; filename="finadvisor-{resource}-template{extension}"'
            )
        },
    )


@router.post("/import/{resource}")
async def import_accounting_rows(
    resource: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    file: Annotated[UploadFile, File()],
    business_id: str | None = None,
) -> dict[str, Any]:
    _require_role(user, {"buxgalter"})
    if resource not in IMPORT_TEMPLATE_COLUMNS:
        raise HTTPException(status_code=404, detail="accounting.resource_not_found")

    content = await file.read(MAX_UPLOAD_BYTES + 1)
    try:
        extension = validate_upload(file.filename or "", content)
        if extension == ".csv":
            count_csv_data_rows(content)
        else:
            count_xlsx_data_rows(content)
        rows = _read_import_rows(content, extension)
    except UploadSafetyError as error:
        raise HTTPException(
            status_code=422, detail={"code": error.code}
        ) from error

    if not rows:
        raise HTTPException(status_code=422, detail={"code": "accounting.import_headers_invalid"})
    headers = [_import_cell_text(value).lower() for value in rows[0]]
    allowed = IMPORT_ALLOWED_COLUMNS[resource]
    required = IMPORT_REQUIRED_COLUMNS[resource]
    if (
        len(headers) != len(set(headers))
        or not required.issubset(headers)
        or not set(headers).issubset(allowed)
    ):
        raise HTTPException(status_code=422, detail={"code": "accounting.import_headers_invalid"})

    owner_id = resolve_accounting_owner_id(db, user)
    business = require_owned_business(db, business_id, owner_id)
    preference = db.get(AccountingPreference, owner_id)
    business_type = preference.business_type if preference else "goods"
    records: list[AccountingRecord] = []
    errors: list[dict[str, Any]] = []
    for row_number, row in enumerate(rows[1:], start=2):
        values = [_import_cell_text(value) for value in row]
        if not any(values):
            continue
        row_errors: list[dict[str, str]] = []
        if len(values) != len(headers):
            errors.append({"row": row_number, "errors": [{"code": "column_count_mismatch"}]})
            continue
        data = dict(zip(headers, values, strict=True))
        for field in required:
            if not data[field]:
                row_errors.append({"field": field, "code": "required"})

        if resource in {"sales", "expenses"}:
            if data.get("date"):
                try:
                    data["date"] = date.fromisoformat(data["date"]).isoformat()
                except ValueError:
                    row_errors.append({"field": "date", "code": "invalid_date"})
            if data.get("amount"):
                amount = _parse_import_decimal(data["amount"])
                if amount is None:
                    row_errors.append({"field": "amount", "code": "invalid_amount"})
                else:
                    data["amount"] = amount
            category = data.get("category", "")
            if category and (len(category) > 64):
                row_errors.append({"field": "category", "code": "invalid_category"})
        else:
            if data.get("quantity"):
                quantity = _parse_import_decimal(data["quantity"])
                if quantity is None:
                    row_errors.append({"field": "quantity", "code": "invalid_quantity"})
                else:
                    data["quantity"] = quantity
            if data.get("name") and len(data["name"]) > 255:
                row_errors.append({"field": "name", "code": "invalid_name"})
            if not data.get("item_type"):
                data.pop("item_type", None)
            try:
                metadata = _catalog_metadata(data, business_type)
            except HTTPException as error:
                field = "unit" if error.detail == "accounting.unit_invalid" else "item_type"
                row_errors.append({"field": field, "code": str(error.detail)})
            else:
                item_metadata = metadata

        if row_errors:
            errors.append({"row": row_number, "errors": row_errors})
            continue
        if resource == "inventory":
            item_type, unit, duration, tracks_inventory = item_metadata
        else:
            item_type, unit, duration, tracks_inventory = (None, None, None, None)
        records.append(
            AccountingRecord(
                id=f"accounting-{uuid4().hex}",
                owner_id=owner_id,
                business_id=business.id if business is not None else None,
                resource=resource,
                client_id=f"import-{uuid4().hex}",
                data=data,
                item_type=item_type,
                unit=unit,
                service_duration_minutes=duration,
                tracks_inventory=tracks_inventory,
            )
        )

    if records:
        db.add_all(records)
        db.commit()
    return {
        "imported_count": len(records),
        "rejected_count": len(errors),
        "errors": errors,
    }


@router.post("/sync/{resource}", status_code=status.HTTP_200_OK)
def sync_resource(
    resource: str,
    payload: AccountingSyncRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    _require_role(user, {"buxgalter"})
    if resource not in RESOURCES:
        raise HTTPException(status_code=404, detail="accounting.resource_not_found")
    owner_id = resolve_accounting_owner_id(db, user)
    business = require_owned_business(db, payload.business_id, owner_id)
    preference = db.get(AccountingPreference, owner_id)
    business_type = preference.business_type if preference else "goods"
    if resource == "stock-movements" and business_type == "services":
        raise HTTPException(status_code=422, detail="accounting.inventory_disabled")
    _validate_custom_category(resource, payload.data)
    metadata = (None, None, None, None)
    if resource == "inventory":
        metadata = _catalog_metadata(payload.data, business_type)
    record = db.scalar(select(AccountingRecord).where(
        AccountingRecord.owner_id == owner_id,
        AccountingRecord.resource == resource,
        AccountingRecord.client_id == payload.client_id,
    ))
    if record is not None:
        if record.data != payload.data or record.business_id != (
            business.id if business is not None else None
        ):
            raise HTTPException(status_code=409, detail="accounting.client_id_conflict")
        return {
            "id": record.id,
            "client_id": record.client_id,
            "data": record.data,
            "business_id": record.business_id,
        }
    record = AccountingRecord(id=f"accounting-{uuid4().hex}", owner_id=owner_id,
        business_id=business.id if business is not None else None,
        resource=resource, client_id=payload.client_id, data=payload.data,
        item_type=metadata[0], unit=metadata[1],
        service_duration_minutes=metadata[2], tracks_inventory=metadata[3])
    db.add(record)
    db.commit()
    db.refresh(record)
    return {
        "id": record.id,
        "client_id": record.client_id,
        "data": record.data,
        "business_id": record.business_id,
    }


@reports_router.get("/{period}")
def get_report(
    period: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    _require_accounting_role(user)
    return _build_report(db, user, period, datetime.now(UTC).date())


@reports_router.get("/{period}/export.{format}")
def export_report(
    period: str,
    format: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    _require_accounting_role(user)
    report = _build_report(db, user, period, datetime.now(UTC).date())
    if format == "xlsx":
        from openpyxl import Workbook

        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Report"
        sheet.append(["Metric", "Value", "Currency"])
        for key in ("revenue", "expenses", "profit", "taxes"):
            sheet.append([key, report[key], report["currency"]])
        for key, value in report["stock"].items():
            sheet.append([f"stock_{key}", value, "units"])
        output = BytesIO()
        workbook.save(output)
        return Response(output.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f'attachment; filename="report-{period}.xlsx"'})
    if format == "pdf":
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas

        output = BytesIO()
        page = canvas.Canvas(output, pagesize=letter)
        page.drawString(72, 740, f"FinAdvisor {period} report ({report['start_date']} – {report['end_date']})")
        y = 710
        for key in ("revenue", "expenses", "profit", "taxes"):
            page.drawString(72, y, f"{key}: {report[key]} {report['currency']}")
            y -= 20
        for key, value in report["stock"].items():
            page.drawString(72, y, f"stock {key}: {value}")
            y -= 20
        page.save()
        return Response(output.getvalue(), media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="report-{period}.pdf"'})
    raise HTTPException(status_code=404, detail="reports.format_not_found")


>>>>>>> loop/work
