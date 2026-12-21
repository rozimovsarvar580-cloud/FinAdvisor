import json
import re
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from finadvisor_api.models import (
    AccountingRecord,
    LedgerEntry,
    SavedBusinessPlan,
    User,
)
from finadvisor_api.sectors import find_sector

MAX_ADVISOR_CONTEXT_CHARS = 16_000

PII_KEYS = frozenset(
    {
        "email",
        "e_mail",
        "phone",
        "phone_number",
        "mobile",
        "full_name",
        "owner_name",
        "name",
        "address",
        "avatar_url",
        "password",
        "password_hash",
        "tax_id",
        "passport",
        "inn",
        "owner_id",
        "user_id",
        "share_token",
        "share_token_hash",
    }
)
EMAIL_PATTERN = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
PHONE_PATTERN = re.compile(r"(?<!\w)(?:\+?998[-.\s]?)?(?:\(?\d{2}\)?[-.\s]?)?\d{3}[-.\s]?\d{2}[-.\s]?\d{2}(?!\w)")


def strip_pii(value: Any, key: str | None = None) -> Any:
    """Remove direct PII keys and obvious PII values from prompt context."""
    if key is not None and key.lower() in PII_KEYS:
        return "[REDACTED]"
    if isinstance(value, dict):
        return {
            str(child_key): strip_pii(child_value, str(child_key))
            for child_key, child_value in value.items()
        }
    if isinstance(value, list):
        return [strip_pii(item) for item in value]
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, str):
        scrubbed = EMAIL_PATTERN.sub("[REDACTED_EMAIL]", value)
        return PHONE_PATTERN.sub("[REDACTED_PHONE]", scrubbed)
    return value


def _json_safe(value: Any) -> Any:
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _compact(context: dict[str, Any], max_chars: int) -> dict[str, Any]:
    def encoded(obj: Any) -> str:
        return json.dumps(obj, ensure_ascii=False, allow_nan=False)

    result = strip_pii(_json_safe(context))
    if len(encoded(result)) <= max_chars:
        return result

    accounting = result.get("accounting")
    if isinstance(accounting, dict):
        accounting["records"] = []
        accounting["record_count"] = (
            context.get("accounting", {}).get("record_count", 0)
            if isinstance(context.get("accounting"), dict)
            else 0
        )
        accounting["truncated"] = True
    if len(encoded(result)) <= max_chars:
        result["_size_limited"] = True
        return result

    result["plan"] = {
        key: value
        for key, value in result.get("plan", {}).items()
        if key in {"sector_id", "business_name", "location", "available"}
    }
    result["sector"] = {
        key: value
        for key, value in result.get("sector", {}).items()
        if key in {"id", "name", "revenue_model_type", "available"}
    }
    result["user_supplied_inputs"] = {}
    result["_size_limited"] = True
    if len(encoded(result)) <= max_chars:
        return result

    minimal = {
        "locale": result.get("locale", "uz"),
        "plan": {
            "available": result.get("plan", {}).get("available", False),
            "sector_id": result.get("plan", {}).get("sector_id"),
        },
        "sector": {
            "available": result.get("sector", {}).get("available", False),
            "id": result.get("sector", {}).get("id"),
        },
        "accounting": {
            "available": result.get("accounting", {}).get("available", False),
        },
        "missing_data": result.get("missing_data", []),
        "_size_limited": True,
    }
    while len(encoded(minimal)) > max_chars:
        for key in ("missing_data",):
            value = minimal.get(key)
            if isinstance(value, list) and len(value) > 1:
                minimal[key] = value[: len(value) // 2]
            elif isinstance(value, list):
                minimal[key] = []
        if len(encoded(minimal)) <= max_chars:
            break
        minimal = {
            "locale": "uz",
            "missing_data": [],
            "accounting": {"available": False},
            "_size_limited": True,
        }
        break
    return minimal


def _accounting_summary(records: list[AccountingRecord], ledger: list[LedgerEntry]) -> dict[str, Any]:
    resources: dict[str, int] = {}
    sales: list[Any] = []
    expenses: list[Any] = []
    for record in records:
        if isinstance(record, dict):
            resource = str(record.get("resource", ""))
            data = strip_pii(record.get("data", record))
        else:
            resource = record.resource
            data = strip_pii(record.data)
        resources[resource] = resources.get(resource, 0) + 1
        if resource == "sales":
            sales.append(data)
        elif resource == "expenses":
            expenses.append(data)

    def money_summary(items: list[Any]) -> dict[str, Any]:
        total = Decimal(0)
        values_seen = 0
        for item in items:
            if not isinstance(item, dict):
                continue
            raw = next(
                (item[key] for key in ("amount", "total", "revenue", "expense") if key in item),
                None,
            )
            if raw is None:
                continue
            try:
                parsed = Decimal(str(raw).replace(",", "").replace(" ", ""))
                if parsed.is_finite():
                    total += parsed
                    values_seen += 1
            except (InvalidOperation, TypeError, ValueError):
                continue
        return {"count": values_seen, "total": format(total, "f")}

    ledger_entries: list[dict[str, Any]] = []
    for entry in ledger[:30]:
        if isinstance(entry, dict):
            ledger_entries.append(
                {
                    "entry_date": str(entry.get("entry_date", "")),
                    "category": entry.get("category"),
                    "amount": str(entry.get("amount", "0")),
                    "currency": entry.get("currency", "UZS"),
                }
            )
        else:
            ledger_entries.append(
                {
                    "entry_date": entry.entry_date.isoformat(),
                    "category": entry.category,
                    "amount": format(entry.amount, "f"),
                    "currency": entry.currency,
                }
            )
    ledger_summary = {"count": len(ledger), "entries": ledger_entries}
    return {
        "available": bool(records or ledger),
        "record_count": len(records),
        "ledger_entry_count": len(ledger),
        "resources": resources,
        "sales": money_summary(sales),
        "expenses": money_summary(expenses),
        "ledger": ledger_summary,
    }


def build_advisor_context(
    plan: SavedBusinessPlan | dict[str, Any] | None = None,
    sector: Any = None,
    user_inputs: dict[str, Any] | None = None,
    accounting: Any = None,
    locale: str = "uz",
    *,
    db: Session | None = None,
    user: User | None = None,
    plan_id: str | None = None,
    max_chars: int = MAX_ADVISOR_CONTEXT_CHARS,
    max_size: int | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """Build compact, PII-scrubbed business context for AI advisor prompts."""
    limit = max_chars if max_size is None else min(max_chars, max_size)
    limit = max(1, min(limit, MAX_ADVISOR_CONTEXT_CHARS))

    if accounting is None:
        accounting_data = kwargs.get("accounting_data")
        if accounting_data is not None:
            accounting = accounting_data
        elif kwargs.get("accounting_records") is not None or kwargs.get("ledger_entries") is not None:
            accounting = {
                "records": kwargs.get("accounting_records") or [],
                "ledger": kwargs.get("ledger_entries") or [],
            }

    if db is not None and user is not None:
        if plan is None and plan_id is not None:
            plan = db.scalar(
                select(SavedBusinessPlan).where(
                    SavedBusinessPlan.id == plan_id,
                    SavedBusinessPlan.owner_id == user.id,
                )
            )
        elif plan is None:
            plan = db.scalars(
                select(SavedBusinessPlan)
                .where(SavedBusinessPlan.owner_id == user.id)
                .order_by(SavedBusinessPlan.created_at.desc())
                .limit(1)
            ).first()
        if accounting is None:
            records = db.scalars(
                select(AccountingRecord)
                .where(AccountingRecord.owner_id == user.id)
                .order_by(AccountingRecord.created_at.desc())
                .limit(100)
            ).all()
            ledger = db.scalars(
                select(LedgerEntry)
                .where(LedgerEntry.owner_id == user.id)
                .order_by(LedgerEntry.entry_date.desc())
                .limit(100)
            ).all()
            accounting = {"records": list(records), "ledger": list(ledger)}

    missing: list[str] = []
    plan_context: dict[str, Any] = {"available": False}
    if isinstance(plan, SavedBusinessPlan):
        sector_id = plan.sector_id
        selected_inputs = dict(plan.inputs or {})
        plan_context = {
            "available": True,
            "id": plan.id,
            "business_name": plan.business_name,
            "location": plan.location,
            "sector_id": sector_id,
            "user_inputs": selected_inputs,
            "generated_plan": strip_pii(plan.generated_plan or {}),
        }
        if not selected_inputs:
            missing.append("plan_user_inputs")
        if not plan.generated_plan:
            missing.append("prepared_plan")
    elif isinstance(plan, dict):
        sector_id = str(plan.get("sector_id") or plan.get("sector") or "")
        selected_inputs = user_inputs if user_inputs is not None else plan.get("inputs")
        if not isinstance(selected_inputs, dict):
            selected_inputs = {}
        generated = plan.get("generated_plan", plan.get("calculations"))
        plan_context = {
            "available": True,
            "id": plan.get("id"),
            "business_name": plan.get("business_name"),
            "location": plan.get("location"),
            "sector_id": sector_id,
            "user_inputs": selected_inputs,
            "generated_plan": generated if isinstance(generated, dict) else {},
        }
        if not selected_inputs:
            missing.append("plan_user_inputs")
        if not generated:
            missing.append("prepared_plan")
    else:
        sector_id = kwargs.get("sector_id")
        sector_id = str(sector_id) if sector_id is not None else ""
        selected_inputs = user_inputs or {}
        missing.append("plan")
        if not selected_inputs:
            missing.append("plan_user_inputs")

    if sector is None and sector_id:
        sector = find_sector(sector_id)

    sector_context: dict[str, Any] = {"available": False}
    if isinstance(sector, dict):
        names = sector.get("names")
        questions = sector.get("questions")
        sector_context = {
            "available": True,
            "id": sector.get("id", sector_id),
            "name": (
                names.get(locale, names.get("uz"))
                if isinstance(names, dict)
                else sector.get("name")
            ),
            "revenue_model_type": sector.get("revenue_model_type"),
            "cost_categories": list(sector.get("cost_categories", [])),
            "staff_roles": list(sector.get("staff_roles", [])),
            "inventory_cogs_behavior": dict(sector.get("inventory_cogs_behavior", {})),
            "kpis": list(sector.get("kpis", [])),
            "questions": (
                questions.get(locale, questions.get("uz", []))
                if isinstance(questions, dict)
                else list(sector.get("questions", []))
            ),
            "licenses_regulations": list(sector.get("licenses_regulations", [])),
        }
    elif sector is not None:
        sector_context = {
            "available": True,
            "id": getattr(sector, "id", sector_id),
            "name": (
                getattr(sector, "names", {}).get(locale)
                or getattr(sector, "names", {}).get("uz")
                if hasattr(sector, "names")
                else sector_id
            ),
            "revenue_model_type": getattr(sector, "revenue_model_type", None),
            "cost_categories": list(getattr(sector, "cost_categories", [])),
            "staff_roles": list(getattr(sector, "staff_roles", [])),
            "inventory_cogs_behavior": dict(getattr(sector, "inventory_cogs_behavior", {})),
            "kpis": list(getattr(sector, "kpis", [])),
            "questions": list(
                getattr(sector, "questions", {}).get(locale)
                or getattr(sector, "questions", {}).get("uz")
                or []
            ),
            "licenses_regulations": list(getattr(sector, "licenses_regulations", [])),
        }
    else:
        missing.append("sector_definition")

    if isinstance(accounting, dict) and "records" in accounting:
        record_value = accounting.get("records")
        ledger_value = accounting.get("ledger", [])
        records = record_value if isinstance(record_value, list) else []
        ledger = ledger_value if isinstance(ledger_value, list) else []
        accounting_context = _accounting_summary(records, ledger)
    elif isinstance(accounting, (list, tuple)):
        accounting_context = _accounting_summary(
            [item for item in accounting if isinstance(item, AccountingRecord)],
            [],
        )
    elif accounting is None:
        accounting_context = {
            "available": False,
            "record_count": 0,
            "ledger_entry_count": 0,
            "resources": {},
            "sales": {"count": 0, "total": "0"},
            "expenses": {"count": 0, "total": "0"},
            "ledger": {"count": 0, "entries": []},
        }
    else:
        accounting_context = _json_safe(accounting)
        if not isinstance(accounting_context, dict):
            accounting_context = {"available": True, "summary": accounting_context}

    if not accounting_context.get("available"):
        missing.append("accounting_data")

    if not selected_inputs:
        missing.append("user_supplied_inputs")
    if locale not in {"uz", "ru", "en"}:
        locale = "uz"

    context = {
        "locale": locale,
        "plan": plan_context,
        "sector": sector_context,
        "user_supplied_inputs": strip_pii(selected_inputs),
        "accounting": accounting_context,
        "missing_data": list(dict.fromkeys(missing)),
    }
    return _compact(context, limit)


build_business_context = build_advisor_context
assemble_advisor_context = build_advisor_context
