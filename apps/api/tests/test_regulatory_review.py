import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path

import pytest

from finadvisor_api.ai_client import AIProvider
from finadvisor_api.regulatory_review import (
    load_rule,
    review_regulatory_rule,
)
from finadvisor_api.research import ResearchProvider, ResearchProviderError, ResearchSource


class FakeResearchProvider(ResearchProvider):
    def __init__(
        self,
        *,
        search_results: list[ResearchSource],
        fetched: dict[str, ResearchSource],
    ) -> None:
        self.search_results = search_results
        self.fetched = fetched
        self.fetch_calls: list[str] = []

    async def search(self, query: str, max_results: int) -> list[ResearchSource]:
        assert query == "official tax rule"
        assert max_results == 5
        return self.search_results

    async def fetch_page(self, url: str) -> ResearchSource:
        self.fetch_calls.append(url)
        result = self.fetched.get(url)
        if result is None:
            raise ResearchProviderError("missing source")
        return result


class FakeAIProvider(AIProvider):
    def __init__(self, response: dict[str, object]) -> None:
        self.response = response

    async def generate(self, prompt: str, context: dict[str, object]) -> str:
        assert "Do not set verified or verified_by" in prompt
        assert context["rule_key"] == "turnover_tax"
        return json.dumps(self.response)

    async def stream(
        self, prompt: str, context: dict[str, object]
    ) -> AsyncIterator[str]:
        yield await self.generate(prompt, context)


def source(url: str) -> ResearchSource:
    return ResearchSource(
        url=url,
        title="Official source",
        content="The official rate is 4% from 2026-01-01.",
        retrieved_at=datetime(2026, 12, 19, tzinfo=UTC),
    )


@pytest.mark.anyio
async def test_review_creates_pending_proposal_from_official_evidence() -> None:
    official_url = "https://lex.uz/docs/4674893"
    research_provider = FakeResearchProvider(
        search_results=[
            source("https://example.test/not-official"),
            source(official_url),
        ],
        fetched={official_url: source(official_url)},
    )
    ai_provider = FakeAIProvider(
        {
            "proposed_fields": {
                "rate": "0.04",
                "source_url": official_url,
                "effective_date": "2026-01-01",
            },
            "uncertainties": ["Confirm eligibility restrictions."],
        }
    )

    proposal = await review_regulatory_rule(
        rule_key="turnover_tax",
        rule_path="regimes.turnover_tax",
        query="official tax rule",
        current_fields={"rate": "0.04", "verified": False},
        official_domains=("lex.uz",),
        research_provider=research_provider,
        ai_provider=ai_provider,
    )

    assert research_provider.fetch_calls == [official_url]
    assert proposal.review_required is True
    assert proposal.verification_state == "pending"
    assert proposal.proposed_fields["source_url"] == official_url
    assert proposal.proposed_fields["effective_date"] == "2026-01-01"
    assert proposal.uncertainties == ("Confirm eligibility restrictions.",)


@pytest.mark.anyio
async def test_review_rejects_model_attempt_to_set_verification_fields() -> None:
    official_url = "https://lex.uz/docs/4674893"
    research_provider = FakeResearchProvider(
        search_results=[source(official_url)],
        fetched={official_url: source(official_url)},
    )
    ai_provider = FakeAIProvider(
        {
            "proposed_fields": {
                "verified": True,
                "verified_by": "AI",
            },
            "uncertainties": [],
        }
    )

    with pytest.raises(ValueError, match="cannot set verification fields"):
        await review_regulatory_rule(
            rule_key="turnover_tax",
            rule_path="regimes.turnover_tax",
            query="official tax rule",
            current_fields={"verified": False},
            official_domains=("lex.uz",),
            research_provider=research_provider,
            ai_provider=ai_provider,
        )


@pytest.mark.anyio
async def test_review_rejects_unretrieved_source_url() -> None:
    official_url = "https://lex.uz/docs/4674893"
    research_provider = FakeResearchProvider(
        search_results=[source(official_url)],
        fetched={official_url: source(official_url)},
    )
    ai_provider = FakeAIProvider(
        {
            "proposed_fields": {
                "source_url": "https://lex.uz/docs/invented",
            },
            "uncertainties": [],
        }
    )

    with pytest.raises(ValueError, match="not one of the retrieved evidence URLs"):
        await review_regulatory_rule(
            rule_key="turnover_tax",
            rule_path="regimes.turnover_tax",
            query="official tax rule",
            current_fields={"verified": False},
            official_domains=("lex.uz",),
            research_provider=research_provider,
            ai_provider=ai_provider,
        )


def test_load_rule_uses_dot_path_and_list_index(tmp_path: Path) -> None:
    rules_path = tmp_path / "rules.yaml"
    rules_path.write_text(
        """
regimes:
  turnover_tax:
    key: turnover_tax
    rate: "0.04"
payroll:
  employer_contributions:
    - key: employer_social_contribution
      rate: null
""",
        encoding="utf-8",
    )

    key, rule = load_rule(file_path=rules_path, rule_path="regimes.turnover_tax")
    payroll_key, payroll_rule = load_rule(
        file_path=rules_path,
        rule_path="payroll.employer_contributions.0",
    )

    assert key == "turnover_tax"
    assert rule["rate"] == "0.04"
    assert payroll_key == "employer_social_contribution"
    assert payroll_rule["rate"] is None
