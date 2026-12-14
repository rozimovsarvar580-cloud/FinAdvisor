from collections.abc import Iterator
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api import auth as auth_module
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-at-least-32-bytes-long")
    monkeypatch.setattr(auth_module, "send_auth_email", lambda *args: None)
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_db():
        with sessions() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


def headers(client: TestClient, email: str, role: str = "buxgalter") -> dict[str, str]:
    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "name": "Import test",
            "password": "StrongPass123!",
            "role": role,
        },
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.mark.parametrize("resource", ["sales", "expenses", "inventory"])
@pytest.mark.parametrize("file_format", ["csv", "xlsx"])
def test_download_import_templates(
    client: TestClient, resource: str, file_format: str
) -> None:
    expected_columns = {
        "sales": ("date", "amount", "category", "description"),
        "expenses": ("date", "amount", "category", "description"),
        "inventory": ("name", "quantity", "unit", "item_type"),
    }
    response = client.get(f"/accounting/templates/{resource}/{file_format}")

    assert response.status_code == 200
    assert f"finadvisor-{resource}-template.{file_format}" in response.headers[
        "content-disposition"
    ]
    if file_format == "csv":
        assert tuple(response.content.decode("utf-8-sig").splitlines()[0].split(",")) == (
            expected_columns[resource]
        )
    else:
        workbook = load_workbook(BytesIO(response.content), read_only=True)
        assert next(workbook.active.iter_rows(values_only=True)) == expected_columns[
            resource
        ]
        workbook.close()


def test_csv_import_saves_valid_rows_and_reports_row_errors(client: TestClient) -> None:
    accountant = headers(client, "csv-import@example.com")
    response = client.post(
        "/accounting/import/sales",
        headers=accountant,
        files={
            "file": (
                "sales.csv",
                (
                    "date,amount,category,description\n"
                    "2026-03-01,10000.25,Food,Lunch\n"
                    "not-a-date,NaN,Food,Invalid\n"
                ),
                "text/csv",
            )
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "imported_count": 1,
        "rejected_count": 1,
        "errors": [
            {
                "row": 3,
                "errors": [
                    {"field": "date", "code": "invalid_date"},
                    {"field": "amount", "code": "invalid_amount"},
                ],
            }
        ],
    }
    records = client.get("/accounting/sales", headers=accountant).json()["items"]
    assert len(records) == 1
    assert records[0]["data"]["amount"] == "10000.25"


def test_xlsx_inventory_import_is_owner_scoped_and_requires_accountant(
    client: TestClient,
) -> None:
    accountant = headers(client, "xlsx-import@example.com")
    other_owner = headers(client, "other-import@example.com")
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["name", "quantity", "unit", "item_type"])
    sheet.append(["Rice", 5, "kg", "goods"])
    output = BytesIO()
    workbook.save(output)

    response = client.post(
        "/accounting/import/inventory",
        headers=accountant,
        files={
            "file": (
                "inventory.xlsx",
                output.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )

    assert response.status_code == 200
    assert response.json()["imported_count"] == 1
    stored = client.get("/accounting/inventory", headers=accountant).json()["items"]
    assert stored[0]["data"]["quantity"] == "5"
    assert client.get("/accounting/inventory", headers=other_owner).json()["items"] == []

    owner = headers(client, "owner-import@example.com", role="tadbirkor")
    denied = client.post(
        "/accounting/import/inventory",
        headers=owner,
        files={"file": ("inventory.csv", "name,quantity,unit\nRice,5,kg\n", "text/csv")},
    )
    assert denied.status_code == 403
