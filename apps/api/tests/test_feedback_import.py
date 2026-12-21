import csv
import io
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api import feedback_import
from finadvisor_api.auth import get_current_user
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
from finadvisor_api.models import FeedbackImport, FeedbackItem, User

client = TestClient(app)


@pytest.fixture
def feedback_database(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    owner = User(
        id="feedback-owner",
        email="feedback-owner@example.com",
        name="Feedback Owner",
        role="tadbirkor",
    )
    other_owner = User(
        id="feedback-other-owner",
        email="feedback-other-owner@example.com",
        name="Other Feedback Owner",
        role="tadbirkor",
    )
    with session_factory() as db:
        db.add_all([owner, other_owner])
        db.commit()

    def override_get_db():
        with session_factory() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: owner)
    yield session_factory, owner, other_owner
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_text_import_scrubs_names_emails_phones_and_handles_before_storage(
    feedback_database,
):
    session_factory, _owner, _other_owner = feedback_database
    original = (
        "Jane Doe says the lunch was great. Contact jane@example.com, "
        "call +998 90 123 45 67, or message @janedoe."
    )

    response = client.post(
        "/feedback/import",
        json={"source_format": "text", "content": original},
    )

    assert response.status_code == 201
    imported = response.json()
    sanitized = imported["items"][0]
    assert "Jane Doe" not in sanitized["text"]
    assert "jane@example.com" not in sanitized["text"]
    assert "+998 90 123 45 67" not in sanitized["text"]
    assert "@janedoe" not in sanitized["text"]
    assert set(sanitized["redacted_types"]) == {
        "email",
        "phone",
        "handle",
        "name",
    }

    with session_factory() as db:
        original_record = db.scalar(
            select(FeedbackImport).where(FeedbackImport.id == imported["id"])
        )
        sanitized_record = db.scalar(select(FeedbackItem))
        assert original_record is not None
        assert original_record.original_content == original
        assert sanitized_record is not None
        assert "Jane Doe" not in sanitized_record.sanitized_text
        assert "jane@example.com" not in sanitized_record.sanitized_text


def test_csv_import_scrubs_pii_columns_and_comment_text(feedback_database):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(
        output,
        fieldnames=["name", "email", "phone", "handle", "review"],
    )
    writer.writeheader()
    writer.writerow(
        {
            "name": "Jane Doe",
            "email": "jane@example.com",
            "phone": "+998901234567",
            "handle": "@janedoe",
            "review": "Jane Doe says the service was warm; contact @janedoe.",
        }
    )

    response = client.post(
        "/feedback/import",
        json={"source_format": "csv", "content": output.getvalue()},
    )

    assert response.status_code == 201
    item = response.json()["items"][0]
    assert "Jane Doe" not in item["text"]
    assert "@janedoe" not in item["text"]
    assert "jane@example.com" not in item["text"]
    assert "998901234567" not in item["text"]
    assert set(item["redacted_types"]) == {"name", "handle"}


def test_original_feedback_is_separate_and_only_available_to_its_owner(
    feedback_database,
    monkeypatch: pytest.MonkeyPatch,
):
    session_factory, _owner, other_owner = feedback_database
    original = "Jane Doe says the food is excellent."
    imported = client.post(
        "/feedback/import",
        json={"source_format": "text", "content": original},
    ).json()

    listing = client.get("/feedback/imports")
    assert listing.status_code == 200
    assert listing.json()["items"][0]["id"] == imported["id"]
    sanitized = client.get(f"/feedback/imports/{imported['id']}/items")
    assert sanitized.status_code == 200
    assert "Jane Doe" not in sanitized.json()["items"][0]["text"]
    raw = client.get(f"/feedback/imports/{imported['id']}/original")
    assert raw.status_code == 200
    assert raw.json()["original_content"] == original

    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: other_owner)
    unauthorized = client.get(
        f"/feedback/imports/{imported['id']}/original"
    )
    assert unauthorized.status_code == 404
    assert unauthorized.json()["detail"] == "feedback.import_not_found"

    with session_factory() as db:
        feedback_import_record = db.scalar(
            select(FeedbackImport).where(FeedbackImport.id == imported["id"])
        )
        assert feedback_import_record is not None
        assert feedback_import_record.owner_id == "feedback-owner"


def test_import_rejects_csv_without_a_review_column(feedback_database):
    response = client.post(
        "/feedback/import",
        json={
            "source_format": "csv",
            "content": "name,email\nJane Doe,jane@example.com\n",
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "feedback.csv_text_column_required"


def test_scrubber_redacts_known_names_and_leading_single_names():
    result = feedback_import.scrub_feedback_text(
        "Ali says the experience improved for customer Jane Doe. I met Ali later.",
        [("Jane Doe", "name")],
    )

    assert "Ali" not in result.text
    assert "Jane Doe" not in result.text
    assert result.redacted_types == ["name"]
