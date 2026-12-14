import hashlib
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pgvector.sqlalchemy import Vector
from sqlalchemy import Integer, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from finadvisor_api.database import Base

EMBEDDING_DIMENSIONS = 16
KNOWLEDGE_BASE = Path(__file__).with_name("knowledge_base") / "v1"
KNOWLEDGE_VERSION = "v1"
SUPPORTED_LOCALES = ("en", "ru", "uz")
KNOWLEDGE_TOPICS = (
    "financial-management",
    "pricing-basics",
    "marketing-basics",
    "customer-research",
    "competitor-analysis",
)
KNOWLEDGE_SOURCE_PREFIX = f"FinAdvisor knowledge base {KNOWLEDGE_VERSION}"
KnowledgeLocale = Literal["en", "ru", "uz"]


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(300))
    source_url: Mapped[str] = mapped_column(String(2048))
    content: Mapped[str] = mapped_column(String(5000))
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSIONS))


@dataclass(frozen=True)
class KnowledgeResult:
    source: str
    source_url: str
    content: str
    score: float


@dataclass(frozen=True)
class KnowledgeDocument:
    source: str
    source_url: str
    content: str


def embed_text(text: str) -> tuple[float, ...]:
    vector = [0.0] * EMBEDDING_DIMENSIONS
    tokens = re.findall(r"\w+", text.casefold())
    for token in tokens:
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=16).digest()
        index = int.from_bytes(digest[:4], "big") % EMBEDDING_DIMENSIONS
        vector[index] += 1.0 if digest[4] & 1 else -1.0
    magnitude = math.sqrt(sum(value * value for value in vector))
    if magnitude == 0:
        return tuple(vector)
    return tuple(value / magnitude for value in vector)


def cosine_similarity(left: tuple[float, ...], right: tuple[float, ...]) -> float:
    if len(left) != len(right):
        raise ValueError("Embedding vectors must have equal dimensions")
    left_magnitude = math.sqrt(sum(value * value for value in left))
    right_magnitude = math.sqrt(sum(value * value for value in right))
    if left_magnitude == 0 or right_magnitude == 0:
        return 0.0
    return sum(a * b for a, b in zip(left, right, strict=True)) / (
        left_magnitude * right_magnitude
    )


def load_knowledge_documents(locale: str) -> list[KnowledgeDocument]:
    if locale not in SUPPORTED_LOCALES:
        raise ValueError(f"Unsupported knowledge locale: {locale}")

    documents = []
    for topic in KNOWLEDGE_TOPICS:
        path = KNOWLEDGE_BASE / locale / f"{topic}.md"
        content = path.read_text(encoding="utf-8").strip()
        if not content:
            raise ValueError(f"Knowledge document is empty: {path.name}")
        documents.append(
            KnowledgeDocument(
                source=f"{KNOWLEDGE_SOURCE_PREFIX}/{locale}/{topic}",
                source_url="",
                content=content,
            )
        )
    return documents


def _seed_knowledge_base(db: Session) -> None:
    for locale in SUPPORTED_LOCALES:
        for document in load_knowledge_documents(locale):
            db.add(
                KnowledgeChunk(
                    source=document.source,
                    source_url=document.source_url,
                    content=document.content,
                    embedding=list(embed_text(document.content)),
                )
            )
    db.flush()


def search_knowledge(
    db: Session,
    query: str,
    top_k: int = 5,
    locale: KnowledgeLocale = "en",
) -> list[KnowledgeResult]:
    if not query.strip():
        raise ValueError("Knowledge search query must not be empty")
    if not 1 <= top_k <= 10:
        raise ValueError("top_k must be between 1 and 10")
    if locale not in SUPPORTED_LOCALES:
        raise ValueError(f"Unsupported knowledge locale: {locale}")

    chunk_count = db.scalar(
        select(func.count())
        .select_from(KnowledgeChunk)
        .where(KnowledgeChunk.source.like(f"{KNOWLEDGE_SOURCE_PREFIX}/%"))
    )
    if chunk_count == 0:
        _seed_knowledge_base(db)

    query_vector = list(embed_text(query))
    statement = select(KnowledgeChunk).where(
        KnowledgeChunk.source.like(f"{KNOWLEDGE_SOURCE_PREFIX}/{locale}/%")
    )
    if db.get_bind().dialect.name == "sqlite":
        chunks = db.scalars(statement).all()
        chunks.sort(
            key=lambda chunk: cosine_similarity(
                tuple(chunk.embedding),
                tuple(query_vector),
            ),
            reverse=True,
        )
        chunks = chunks[:top_k]
    else:
        distance = KnowledgeChunk.embedding.cosine_distance(query_vector)
        chunks = db.scalars(statement.order_by(distance).limit(top_k)).all()
    return [
        KnowledgeResult(
            source=chunk.source,
            source_url=chunk.source_url,
            content=chunk.content,
            score=cosine_similarity(tuple(chunk.embedding), tuple(query_vector)),
        )
        for chunk in chunks
    ]
