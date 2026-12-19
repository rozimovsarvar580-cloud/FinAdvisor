import hashlib
import ipaddress
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Protocol
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from finadvisor_api.ai_client import AI_CONFIG_PATH
from finadvisor_api.auth import get_current_user
from finadvisor_api.config import get_settings
from finadvisor_api.database import get_db
from finadvisor_api.legacy.rate_limit import rate_limiter
from finadvisor_api.models import ResearchCacheEntry, User

router = APIRouter(prefix="/research", tags=["research"])
TAVILY_API_URL = "https://api.tavily.com"
CACHE_TTL = timedelta(minutes=30)
RATE_LIMIT = 10
RATE_WINDOW_SECONDS = 60
MAX_CONTENT_CHARS = 20_000


class ResearchProviderError(Exception):
    pass


class ResearchConfigurationError(Exception):
    pass


class ResearchSource(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    url: str = Field(min_length=1, max_length=2048)
    title: str = Field(min_length=1, max_length=500)
    content: str = Field(max_length=MAX_CONTENT_CHARS)
    retrieved_at: datetime


class ResearchSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    query: str = Field(min_length=2, max_length=500)
    max_results: int = Field(default=5, ge=1, le=10)


class ResearchFetchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    url: str = Field(min_length=1, max_length=2048)


class ResearchSearchResponse(BaseModel):
    cached: bool
    items: list[ResearchSource]


class ResearchFetchResponse(BaseModel):
    cached: bool
    item: ResearchSource


class ResearchProvider(Protocol):
    async def search(self, query: str, max_results: int) -> list[ResearchSource]: ...

    async def fetch_page(self, url: str) -> ResearchSource: ...


class FakeResearchProvider:
    def __init__(self, sources: list[ResearchSource] | None = None) -> None:
        self.sources = sources or []
        self.search_calls: list[tuple[str, int]] = []
        self.fetch_calls: list[str] = []

    async def search(self, query: str, max_results: int) -> list[ResearchSource]:
        self.search_calls.append((query, max_results))
        return self.sources[:max_results]

    async def fetch_page(self, url: str) -> ResearchSource:
        self.fetch_calls.append(url)
        result = next((source for source in self.sources if source.url == url), None)
        if result is None:
            raise ResearchProviderError("The requested page was not returned by the fake provider")
        return result


def _read_research_config() -> tuple[str, str] | None:
    path: Path = AI_CONFIG_PATH
    config_text: str | None = None
    try:
        config_text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        config = None
    except OSError as error:
        raise ResearchConfigurationError("Research configuration cannot be read") from error

    if config_text is not None:
        try:
            config = json.loads(config_text)
        except json.JSONDecodeError as error:
            raise ResearchConfigurationError(
                "Research configuration is not valid JSON"
            ) from error
        if not isinstance(config, dict):
            raise ResearchConfigurationError(
                "Research configuration must be a JSON object"
            )

    research = config.get("research") if config is not None else None
    if research is None:
        api_key = get_settings().tavily_api_key
        return ("tavily", api_key) if api_key else None
    if not isinstance(research, dict):
        raise ResearchConfigurationError("Research configuration must be an object")

    provider = research.get("provider")
    api_key = research.get("api_key")
    if provider is None and api_key is None:
        environment_key = get_settings().tavily_api_key
        return ("tavily", environment_key) if environment_key else None
    if not isinstance(provider, str) or not provider.strip():
        return None
    if not isinstance(api_key, str) or not api_key.strip():
        environment_key = get_settings().tavily_api_key
        return (
            (provider.strip().lower(), environment_key)
            if environment_key
            else None
        )
    return provider.strip().lower(), api_key


def research_provider_connected() -> bool:
    try:
        config = _read_research_config()
    except ResearchConfigurationError:
        return False
    return bool(config and config[0] == "tavily" and config[1].strip())


def get_research_provider() -> ResearchProvider | None:
    try:
        config = _read_research_config()
    except ResearchConfigurationError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="research.configuration_unavailable",
        ) from error
    if config is None:
        return None
    provider, api_key = config
    if provider != "tavily":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="research.provider_not_supported",
        )
    return TavilyResearchProvider(api_key)


class TavilyResearchProvider:
    def __init__(self, api_key: str) -> None:
        self._api_key = api_key

    async def _post(self, endpoint: str, payload: dict[str, object]) -> dict[str, object]:
        request_payload = {"api_key": self._api_key, **payload}
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.post(
                    f"{TAVILY_API_URL}/{endpoint}",
                    json=request_payload,
                )
                response.raise_for_status()
                body = response.json()
        except httpx.HTTPError:
            raise ResearchProviderError("The research provider request failed") from None
        except ValueError:
            raise ResearchProviderError("The research provider returned invalid JSON") from None
        if not isinstance(body, dict):
            raise ResearchProviderError("The research provider returned an invalid response")
        return body

    async def search(self, query: str, max_results: int) -> list[ResearchSource]:
        body = await self._post(
            "search",
            {
                "query": query,
                "search_depth": "basic",
                "include_answer": False,
                "include_raw_content": False,
                "max_results": max_results,
            },
        )
        raw_results = body.get("results")
        if not isinstance(raw_results, list):
            raise ResearchProviderError("The research provider returned invalid search results")

        retrieved_at = datetime.now(UTC)
        sources = []
        for item in raw_results:
            if not isinstance(item, dict):
                raise ResearchProviderError("The research provider returned an invalid search result")
            url = item.get("url")
            title = item.get("title")
            content = item.get("content")
            if not all(isinstance(value, str) for value in (url, title, content)):
                raise ResearchProviderError("The research provider returned an incomplete search result")
            if len(url) > 2048 or not is_public_research_url(url):
                continue
            sources.append(
                ResearchSource(
                    url=url,
                    title=title[:500] or url,
                    content=content[:MAX_CONTENT_CHARS],
                    retrieved_at=retrieved_at,
                )
            )
        return sources

    async def fetch_page(self, url: str) -> ResearchSource:
        body = await self._post(
            "extract",
            {"urls": [url], "format": "text"},
        )
        raw_results = body.get("results")
        if not isinstance(raw_results, list):
            raise ResearchProviderError("The research provider returned invalid extracted content")
        result = next(
            (
                item for item in raw_results
                if isinstance(item, dict) and item.get("url") == url
            ),
            None,
        )
        if result is None:
            raise ResearchProviderError("The research provider could not extract the requested page")
        content = result.get("raw_content")
        if not isinstance(content, str) or not content:
            raise ResearchProviderError("The research provider returned empty page content")
        return ResearchSource(
            url=url,
            title=url,
            content=content[:MAX_CONTENT_CHARS],
            retrieved_at=datetime.now(UTC),
        )


def is_public_research_url(url: str) -> bool:
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError:
        return False
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        return False
    if port is not None and not 1 <= port <= 65535:
        return False
    hostname = parsed.hostname.lower().rstrip(".")
    if hostname == "localhost" or hostname.endswith((".localhost", ".local", ".internal")):
        return False
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        return True
    return address.is_global


def _cache_key(operation: str, value: str, max_results: int | None = None) -> str:
    key_data = json.dumps(
        [operation, value.strip(), max_results],
        ensure_ascii=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(key_data.encode("utf-8")).hexdigest()


def enforce_research_rate_limit(user: User) -> None:
    if not rate_limiter.allow(
        f"research:{user.id}",
        limit=RATE_LIMIT,
        window_seconds=RATE_WINDOW_SECONDS,
    ):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="research.rate_limited",
            headers={"Retry-After": str(RATE_WINDOW_SECONDS)},
        )


def _cached_entry(
    db: Session,
    owner_id: str,
    operation: str,
    cache_key: str,
) -> ResearchCacheEntry | None:
    now = datetime.now(UTC)
    db.execute(
        delete(ResearchCacheEntry).where(
            ResearchCacheEntry.owner_id == owner_id,
            ResearchCacheEntry.expires_at <= now,
        )
    )
    entry = db.scalar(
        select(ResearchCacheEntry).where(
            ResearchCacheEntry.owner_id == owner_id,
            ResearchCacheEntry.operation == operation,
            ResearchCacheEntry.cache_key == cache_key,
            ResearchCacheEntry.expires_at > now,
        )
    )
    db.commit()
    return entry


def _cache_results(
    db: Session,
    owner_id: str,
    operation: str,
    cache_key: str,
    query: str,
    results: list[ResearchSource],
) -> None:
    entry = db.scalar(
        select(ResearchCacheEntry).where(
            ResearchCacheEntry.owner_id == owner_id,
            ResearchCacheEntry.operation == operation,
            ResearchCacheEntry.cache_key == cache_key,
        )
    )
    if entry is None:
        entry = ResearchCacheEntry(
            owner_id=owner_id,
            operation=operation,
            cache_key=cache_key,
            query=query,
            results=[],
            expires_at=datetime.now(UTC) + CACHE_TTL,
        )
        db.add(entry)
    entry.query = query
    entry.results = [item.model_dump(mode="json") for item in results]
    entry.expires_at = datetime.now(UTC) + CACHE_TTL
    db.commit()


def _require_provider(provider: ResearchProvider | None) -> ResearchProvider:
    if provider is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="research.not_configured",
        )
    return provider


def _provider_failure() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="research.provider_failed",
    )


@router.post("/search", response_model=ResearchSearchResponse)
async def search_research(
    data: ResearchSearchRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    provider: Annotated[ResearchProvider | None, Depends(get_research_provider)],
) -> ResearchSearchResponse:
    enforce_research_rate_limit(user)
    provider = _require_provider(provider)
    cache_key = _cache_key("search", data.query.casefold(), data.max_results)
    cached = _cached_entry(db, user.id, "search", cache_key)
    if cached is not None:
        return ResearchSearchResponse(
            cached=True,
            items=[ResearchSource.model_validate(item) for item in cached.results],
        )

    try:
        results = await provider.search(data.query, data.max_results)
    except ResearchProviderError:
        raise _provider_failure() from None
    _cache_results(db, user.id, "search", cache_key, data.query, results)
    return ResearchSearchResponse(cached=False, items=results)


@router.post("/fetch", response_model=ResearchFetchResponse)
async def fetch_research_page(
    data: ResearchFetchRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    provider: Annotated[ResearchProvider | None, Depends(get_research_provider)],
) -> ResearchFetchResponse:
    if not is_public_research_url(data.url):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="research.invalid_url",
        )
    enforce_research_rate_limit(user)
    provider = _require_provider(provider)
    cache_key = _cache_key("fetch", data.url)
    cached = _cached_entry(db, user.id, "fetch", cache_key)
    if cached is not None:
        source = ResearchSource.model_validate(cached.results[0])
        return ResearchFetchResponse(cached=True, item=source)

    try:
        source = await provider.fetch_page(data.url)
    except ResearchProviderError:
        raise _provider_failure() from None
    _cache_results(db, user.id, "fetch", cache_key, data.url, [source])
    return ResearchFetchResponse(cached=False, item=source)
