from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from finadvisor_api.database import Base
from finadvisor_api.knowledge import (
    KNOWLEDGE_TOPICS,
    KnowledgeChunk,
    load_knowledge_documents,
    search_knowledge,
)


@pytest.fixture
def knowledge_db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        yield db
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_versioned_markdown_covers_each_topic_in_all_locales() -> None:
    for locale in ("en", "ru", "uz"):
        documents = load_knowledge_documents(locale)

        assert len(documents) == len(KNOWLEDGE_TOPICS)
        assert {document.source.rsplit("/", 1)[-1] for document in documents} == set(
            KNOWLEDGE_TOPICS
        )
        assert all(document.content.startswith("# ") for document in documents)
        assert all(f"/{locale}/" in document.source for document in documents)


def test_local_specific_knowledge_is_marked_for_verification() -> None:
    knowledge_root = Path(__file__).parents[1] / "src" / "finadvisor_api" / "knowledge_base"

    for path in knowledge_root.glob("v1/*/*.md"):
        content = path.read_text(encoding="utf-8").casefold()
        if any(term in content for term in ("uzbekistan", "ўзбекистон", "o‘zbek")):
            assert "todo(verify)" in content, path


@pytest.mark.parametrize(
    ("locale", "query", "expected_topic"),
    [
        (
            "en",
            "financial management cash inflows and outflows",
            "financial-management",
        ),
        ("ru", "финансовое управление поступления и выплаты", "financial-management"),
        ("uz", "moliyaviy boshqaruv pul kirimi va chiqimi", "financial-management"),
    ],
)
def test_search_retrieves_relevant_versioned_markdown_by_locale(
    knowledge_db: Session,
    locale: str,
    query: str,
    expected_topic: str,
) -> None:
    results = search_knowledge(knowledge_db, query, top_k=3, locale=locale)

    assert results
    assert any(expected_topic in result.source for result in results)
    assert all(f"/{locale}/" in result.source for result in results)
    assert all(result.content.startswith("# ") for result in results)

    chunk_count = knowledge_db.scalar(
        select(func.count()).select_from(KnowledgeChunk)
    )
    assert chunk_count == 15


def test_search_rejects_unsupported_locale(knowledge_db: Session) -> None:
    with pytest.raises(ValueError, match="Unsupported knowledge locale"):
        search_knowledge(knowledge_db, "pricing", locale="fr")
